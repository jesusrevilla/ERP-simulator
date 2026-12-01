from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import closing
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any


class ErrorIntegridadISA95(Exception):
    pass


class ErrorSincronizacionReloj(ErrorIntegridadISA95):
    pass


class ViolacionTrazabilidadError(ErrorIntegridadISA95):
    pass


@dataclass
class TelemetriaISA95:
    eventos_procesados: int = 0
    duplicados_omitidos: int = 0
    alertas_desfase_reloj: int = 0
    rechazos_integridad: int = 0
    bitacora_decisiones: list[dict[str, Any]] = field(default_factory=list)


class AgenteIntegridadB2MML:
    TOLERANCIA_NIVEL_MS = {
        "L0": 1000,
        "L1": 10,
        "L2": 50,
        "L3": 500,
        "L4": 1000,
        "X": 500,
    }

    def __init__(self, base_datos: str | Path | sqlite3.Connection) -> None:
        self.base_datos = base_datos
        self.telemetria = TelemetriaISA95()

    @staticmethod
    def _parse_iso_utc(ts: str) -> datetime:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))

    def _evaluar_sincronizacion(self, nivel: str, sync: dict[str, Any]) -> tuple[int, str]:
        t_origen = self._parse_iso_utc(sync["timestamp_origen"])
        t_recepcion = self._parse_iso_utc(sync["timestamp_recepcion"])

        latencia_ms = int((t_recepcion - t_origen).total_seconds() * 1000)

        if latencia_ms < 0:
            raise ErrorSincronizacionReloj(
                f"Reloj adelantado en fuente '{sync.get('fuente_reloj')}': "
                f"origen ({sync['timestamp_origen']}) > recepcion ({sync['timestamp_recepcion']})."
            )

        tolerancia = self.TOLERANCIA_NIVEL_MS.get(nivel, 500)
        if latencia_ms > tolerancia:
            self.telemetria.alertas_desfase_reloj += 1
            return latencia_ms, "revisar_sincronizacion"

        return latencia_ms, "sincronizado"

    @staticmethod
    def _generar_hash_no_repudio(payload: dict[str, Any]) -> str:
        canonico = json.dumps(payload, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(canonico.encode("utf-8")).hexdigest()

    def procesar_evento(self, evento: dict[str, Any]) -> dict[str, Any]:
        if isinstance(self.base_datos, sqlite3.Connection):
            return self._ejecutar_tx(self.base_datos, evento)

        ruta = Path(self.base_datos).expanduser().resolve()
        with closing(sqlite3.connect(ruta, timeout=5.0, isolation_level=None)) as conn:
            conn.execute("PRAGMA foreign_keys = ON;")
            return self._ejecutar_tx(conn, evento)

    def _ejecutar_tx(self, conn: sqlite3.Connection, evento: dict[str, Any]) -> dict[str, Any]:
        id_evento = evento["id"]
        nivel = evento["nivel"]
        verbo_b2mml = evento["transaccion_B2MML"]
        sync = evento["sincronizacion"]

        conn.execute("BEGIN IMMEDIATE;")
        try:
            ya_existe = conn.execute(
                "SELECT hash_integridad FROM isa95_event_log WHERE event_id = ?;",
                (id_evento,),
            ).fetchone()
            if ya_existe:
                conn.execute("ROLLBACK;")
                self.telemetria.duplicados_omitidos += 1
                res = {
                    "status": "idempotente",
                    "event_id": id_evento,
                    "mensaje": f"Mensaje B2MML {id_evento} duplicado; omitido sin alterar estado.",
                }
                self.telemetria.bitacora_decisiones.append(res)
                return res

            latencia_ms, estado_sync = self._evaluar_sincronizacion(nivel, sync)

            ultima_sec = conn.execute(
                "SELECT COALESCE(MAX(secuencia), 0) FROM isa95_event_log;"
            ).fetchone()[0]
            secuencia_actual = int(sync["secuencia"])
            if secuencia_actual <= ultima_sec:
                raise ErrorIntegridadISA95(
                    f"Evento fuera de orden (EV-X-002): secuencia recibida {secuencia_actual} "
                    f"<= última procesada {ultima_sec}."
                )

            tipo_accion = evento["accion"]
            if tipo_accion == "CONSUMIR_COMPONENTE_SERIE":
                detalle = self._op_consumir_componente(conn, evento["datos"])
            elif tipo_accion == "BLOQUEAR_LOTE":
                detalle = self._op_bloquear_lote(conn, evento["datos"])
            elif tipo_accion == "REGISTRAR_TEST_BURNIN":
                detalle = self._op_registrar_test(conn, evento["datos"])
            elif tipo_accion == "LIBERAR_EMPAQUE":
                detalle = self._op_liberar_empaque(conn, evento["datos"])
            else:
                raise ErrorIntegridadISA95(f"Acción ISA-95 no soportada: {tipo_accion}")

            hash_firma = self._generar_hash_no_repudio(evento)
            conn.execute(
                """
                INSERT INTO isa95_event_log
                    (event_id, nivel, verbo_b2mml, secuencia, latencia_ms, estado_sync, hash_integridad)
                VALUES (?, ?, ?, ?, ?, ?, ?);
                """,
                (id_evento, nivel, verbo_b2mml, secuencia_actual, latencia_ms, estado_sync, hash_firma),
            )

            conn.execute("COMMIT;")
            self.telemetria.eventos_procesados += 1
            res = {
                "status": "exito",
                "event_id": id_evento,
                "estado_sincronizacion": estado_sync,
                "latencia_ms": latencia_ms,
                "hash_no_repudio": hash_firma[:16] + "...",
                "detalle": detalle,
            }
            self.telemetria.bitacora_decisiones.append(res)
            return res

        except Exception as err:
            if conn.in_transaction:
                conn.execute("ROLLBACK;")
            self.telemetria.rechazos_integridad += 1
            res = {
                "status": "rechazado_rollback",
                "event_id": id_evento,
                "mensaje": str(err),
            }
            self.telemetria.bitacora_decisiones.append(res)
            return res

    @staticmethod
    def _op_consumir_componente(conn: sqlite3.Connection, datos: dict[str, Any]) -> str:
        serial_pc = datos["serial_equipo"]
        serial_comp = datos["serial_componente"]
        lote = datos["lote_proveedor"]
        tipo_comp = datos["tipo_componente"]

        estado_lote = conn.execute(
            "SELECT estado FROM material_lots WHERE lot_id = ?;", (lote,)
        ).fetchone()
        if not estado_lote:
            raise ViolacionTrazabilidadError(f"Lote {lote} no registrado en recepción ERP.")
        if estado_lote[0] == "BLOQUEADO":
            raise ViolacionTrazabilidadError(
                f"Bloqueo activo (EV-L3-009): El lote {lote} es no conforme; consumo rechazado."
            )

        usado = conn.execute(
            "SELECT serial_equipo FROM genealogia_ensamble WHERE serial_componente = ?;",
            (serial_comp,),
        ).fetchone()
        if usado:
            raise ViolacionTrazabilidadError(
                f"Componente {serial_comp} ya está asignado al equipo {usado[0]}."
            )

        conn.execute(
            """
            INSERT INTO genealogia_ensamble (serial_equipo, serial_componente, tipo_componente, lot_id)
            VALUES (?, ?, ?, ?);
            """,
            (serial_pc, serial_comp, tipo_comp, lote),
        )
        return f"Componente {serial_comp} ({tipo_comp}, lote {lote}) ligado a {serial_pc}."

    @staticmethod
    def _op_bloquear_lote(conn: sqlite3.Connection, datos: dict[str, Any]) -> str:
        lote = datos["lote_proveedor"]
        motivo = datos["motivo"]

        cur = conn.execute(
            "UPDATE material_lots SET estado = 'BLOQUEADO', motivo_bloqueo = ? WHERE lot_id = ?;",
            (motivo, lote),
        )
        if cur.rowcount == 0:
            raise ViolacionTrazabilidadError(f"No existe el lote {lote} para bloquear.")

        afectados = [
            fila[0]
            for fila in conn.execute(
                "SELECT DISTINCT serial_equipo FROM genealogia_ensamble WHERE lot_id = ?;",
                (lote,),
            ).fetchall()
        ]
        for eq in afectados:
            conn.execute(
                "UPDATE equipos_mes SET estado_calidad = 'CUARENTENA_LOTE' WHERE serial_equipo = ?;",
                (eq,),
            )

        return f"Lote {lote} BLOQUEADO. Equipos puestos en cuarentena automática: {afectados}."

    @staticmethod
    def _op_registrar_test(conn: sqlite3.Connection, datos: dict[str, Any]) -> str:
        serial_pc = datos["serial_equipo"]
        aprobado = bool(datos["aprobado"])
        temp_max = float(datos["temp_max_c"])

        if temp_max >= 90.0:
            aprobado = False

        nuevo_estado = "APROBADO_BURNIN" if aprobado else "RECHAZADO_PRUEBA"
        cur = conn.execute(
            "UPDATE equipos_mes SET estado_calidad = ? WHERE serial_equipo = ?;",
            (nuevo_estado, serial_pc),
        )
        if cur.rowcount == 0:
            raise ViolacionTrazabilidadError(f"Equipo {serial_pc} no existe en línea MES.")

        return f"Prueba de {serial_pc} registrada como {nuevo_estado} (Temp máx: {temp_max}°C)."

    @staticmethod
    def _op_liberar_empaque(conn: sqlite3.Connection, datos: dict[str, Any]) -> str:
        serial_pc = datos["serial_equipo"]
        caja_id = datos["caja_id"]

        fila = conn.execute(
            "SELECT estado_calidad FROM equipos_mes WHERE serial_equipo = ?;",
            (serial_pc,),
        ).fetchone()
        if not fila:
            raise ViolacionTrazabilidadError(f"Equipo {serial_pc} inexistente.")

        if fila[0] != "APROBADO_BURNIN":
            raise ViolacionTrazabilidadError(
                f"Compuerta de calidad bloqueada: {serial_pc} tiene estado '{fila[0]}'; "
                f"requiere 'APROBADO_BURNIN' para empacar."
            )

        conn.execute(
            "UPDATE equipos_mes SET estado_calidad = 'EMPACADO', caja_id = ? WHERE serial_equipo = ?;",
            (caja_id, serial_pc),
        )
        return f"Equipo {serial_pc} liberado y vinculado a caja {caja_id}."


if __name__ == "__main__":
    conn = sqlite3.connect(":memory:", isolation_level=None)
    conn.executescript(
        """
        CREATE TABLE isa95_event_log (
            event_id TEXT PRIMARY KEY,
            nivel TEXT NOT NULL,
            verbo_b2mml TEXT NOT NULL,
            secuencia INTEGER NOT NULL,
            latencia_ms INTEGER NOT NULL,
            estado_sync TEXT NOT NULL,
            hash_integridad TEXT NOT NULL
        );

        CREATE TABLE material_lots (
            lot_id TEXT PRIMARY KEY,
            estado TEXT NOT NULL,
            motivo_bloqueo TEXT
        );

        CREATE TABLE equipos_mes (
            serial_equipo TEXT PRIMARY KEY,
            estado_calidad TEXT NOT NULL,
            caja_id TEXT
        );

        CREATE TABLE genealogia_ensamble (
            serial_componente TEXT PRIMARY KEY,
            serial_equipo TEXT NOT NULL,
            tipo_componente TEXT NOT NULL,
            lot_id TEXT NOT NULL
        );

        INSERT INTO material_lots VALUES ('LOT-CPU-2026A', 'LIBERADO', NULL);
        INSERT INTO material_lots VALUES ('LOT-PSU-2026X', 'LIBERADO', NULL);
        INSERT INTO equipos_mes VALUES ('PC-2026-001', 'EN_ENSAMBLE', NULL);
        INSERT INTO equipos_mes VALUES ('PC-2026-002', 'EN_ENSAMBLE', NULL);
        """
    )

    agente = AgenteIntegridadB2MML(conn)

    eventos_prueba = [
        {
            "id": "EV-1001",
            "nivel": "L3",
            "transaccion_B2MML": "ProcessProductionPerformance",
            "accion": "CONSUMIR_COMPONENTE_SERIE",
            "sincronizacion": {
                "fuente_reloj": "PTP-L3-01",
                "secuencia": 1,
                "timestamp_origen": "2026-11-29T10:00:00.000Z",
                "timestamp_recepcion": "2026-11-29T10:00:00.015Z",
            },
            "datos": {
                "serial_equipo": "PC-2026-001",
                "serial_componente": "SN-CPU-9001",
                "lote_proveedor": "LOT-CPU-2026A",
                "tipo_componente": "CPU",
            },
        },
        {
            "id": "EV-1001",
            "nivel": "L3",
            "transaccion_B2MML": "ProcessProductionPerformance",
            "accion": "CONSUMIR_COMPONENTE_SERIE",
            "sincronizacion": {
                "fuente_reloj": "PTP-L3-01",
                "secuencia": 1,
                "timestamp_origen": "2026-11-29T10:00:00.000Z",
                "timestamp_recepcion": "2026-11-29T10:00:00.020Z",
            },
            "datos": {
                "serial_equipo": "PC-2026-001",
                "serial_componente": "SN-CPU-9001",
                "lote_proveedor": "LOT-CPU-2026A",
                "tipo_componente": "CPU",
            },
        },
        {
            "id": "EV-1002",
            "nivel": "L3",
            "transaccion_B2MML": "ConfirmBOD",
            "accion": "REGISTRAR_TEST_BURNIN",
            "sincronizacion": {
                "fuente_reloj": "PTP-L3-01",
                "secuencia": 2,
                "timestamp_origen": "2026-11-29T10:05:00.000Z",
                "timestamp_recepcion": "2026-11-29T10:05:00.040Z",
            },
            "datos": {"serial_equipo": "PC-2026-001", "aprobado": True, "temp_max_c": 74.2},
        },
        {
            "id": "EV-1003",
            "nivel": "L3",
            "transaccion_B2MML": "SyncShipment",
            "accion": "LIBERAR_EMPAQUE",
            "sincronizacion": {
                "fuente_reloj": "PTP-L3-01",
                "secuencia": 3,
                "timestamp_origen": "2026-11-29T10:10:00.000Z",
                "timestamp_recepcion": "2026-11-29T10:10:00.030Z",
            },
            "datos": {"serial_equipo": "PC-2026-001", "caja_id": "BOX-SLP-001"},
        },
        {
            "id": "EV-1004",
            "nivel": "L1",
            "transaccion_B2MML": "ProcessProductionPerformance",
            "accion": "REGISTRAR_TEST_BURNIN",
            "sincronizacion": {
                "fuente_reloj": "PLC-DESFASADO-02",
                "secuencia": 4,
                "timestamp_origen": "2026-11-29T10:15:05.000Z",
                "timestamp_recepcion": "2026-11-29T10:15:00.000Z",
            },
            "datos": {"serial_equipo": "PC-2026-002", "aprobado": True, "temp_max_c": 68.0},
        },
        {
            "id": "EV-1005",
            "nivel": "L3",
            "transaccion_B2MML": "ProcessProductionPerformance",
            "accion": "CONSUMIR_COMPONENTE_SERIE",
            "sincronizacion": {
                "fuente_reloj": "PTP-L3-01",
                "secuencia": 4,
                "timestamp_origen": "2026-11-29T10:16:00.000Z",
                "timestamp_recepcion": "2026-11-29T10:16:00.025Z",
            },
            "datos": {
                "serial_equipo": "PC-2026-002",
                "serial_componente": "SN-PSU-7701",
                "lote_proveedor": "LOT-PSU-2026X",
                "tipo_componente": "PSU",
            },
        },
        {
            "id": "EV-1006",
            "nivel": "L4",
            "transaccion_B2MML": "ChangeMaterialLot",
            "accion": "BLOQUEAR_LOTE",
            "sincronizacion": {
                "fuente_reloj": "NTP-ERP-01",
                "secuencia": 5,
                "timestamp_origen": "2026-11-29T10:20:00.000Z",
                "timestamp_recepcion": "2026-11-29T10:20:00.110Z",
            },
            "datos": {
                "lote_proveedor": "LOT-PSU-2026X",
                "motivo": "Falla de capacitor detectada en QA",
            },
        },
        {
            "id": "EV-1007",
            "nivel": "L3",
            "transaccion_B2MML": "SyncShipment",
            "accion": "LIBERAR_EMPAQUE",
            "sincronizacion": {
                "fuente_reloj": "PTP-L3-01",
                "secuencia": 6,
                "timestamp_origen": "2026-11-29T10:25:00.000Z",
                "timestamp_recepcion": "2026-11-29T10:25:00.018Z",
            },
            "datos": {"serial_equipo": "PC-2026-002", "caja_id": "BOX-SLP-002"},
        },
    ]

    print("=" * 78)
    print("  ISA95-TxGuard B2MML - EJECUCIÓN DE PRUEBAS DE INTEGRIDAD TRANSACCIONAL")
    print("  Alumno: Matrícula 182068 | Issue: #341")
    print("=" * 78)
    for ev in eventos_prueba:
        resultado = agente.procesar_evento(ev)
        print(f"\n[{resultado['event_id']}] -> {resultado['status'].upper()}")
        for k, v in resultado.items():
            if k not in ("event_id", "status"):
                print(f"    {k}: {v}")

    print("\n" + "-" * 78)
    print("RESUMEN DE TELEMETRÍA:")
    print(f"  Eventos procesados (COMMIT) : {agente.telemetria.eventos_procesados}")
    print(f"  Duplicados omitidos         : {agente.telemetria.duplicados_omitidos}")
    print(f"  Rechazos integridad/ROLLBACK: {agente.telemetria.rechazos_integridad}")
    print("=" * 78)
  
