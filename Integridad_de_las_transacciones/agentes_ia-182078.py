"""Ecosistema de 8 Agentes Inteligentes para la Integridad Transaccional del Simulador ERP.

Algoritmos implementados estrictamente conforme al documento de requerimientos:
    1. PolizaValidator / AgenteValidadorPolizas:
       Sistema basado en reglas con encadenamiento hacia adelante (Forward Chaining)
       [RN-01, RN-03, TU-03].
    2. AgenteConcurrencia:
       Grafo de espera (Wait-For Graph) con detección de ciclos por DFS [RF-02, TU-04, TF-02].
    3. RetryQueue / AgenteReintentos:
       Retroceso exponencial con variación aleatoria (Exponential Backoff + Jitter)
       y claves de idempotencia [RF-04, TU-05].
    4. AgenteOrquestadorCompensaciones:
       Máquina de estados finitos (Patrón Saga) con compensaciones en orden inverso
       [RF-01, RF-05, TF-03].
    5. AgenteDetectorAnomalias:
       Isolation Forest (aprendizaje no supervisado, Liu-Ting-Zhou 2008) [RF-03].
    6. AgenteReabastecimiento:
       Suavizamiento exponencial triple de Holt-Winters [RN-02].
    7. AgenteRiesgoCredito:
       Árbol de decisión C4.5 (Quinlan: Gain Ratio + poda pesimista) [RN-05].
    8. AgenteConciliador:
       Comparación de sumas de verificación SHA-256 por lote + reglas de conciliación
       [Integridad de los datos / Conciliación nocturna].

Autoría: 182078
"""

from __future__ import annotations

import hashlib
import json
import math
import random
import sqlite3
import sys
import threading
import time
import uuid
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from typing import Any, Callable


def _cargar_hermano(nombre_archivo: str) -> Any:
    ruta = Path(__file__).resolve().parent / nombre_archivo
    nombre_mod = f"erp_integridad_{ruta.stem.replace('-', '_')}"
    if nombre_mod in sys.modules:
        return sys.modules[nombre_mod]
    spec = spec_from_file_location(nombre_mod, ruta)
    assert spec is not None and spec.loader is not None
    mod = module_from_spec(spec)
    sys.modules[nombre_mod] = mod
    spec.loader.exec_module(mod)
    return mod


_modelos = _cargar_hermano("modelos_excepciones-182078.py")
_nucleo = _cargar_hermano("nucleo_transaccional-182078.py")

PolizaContable = _modelos.PolizaContable
PartidaPoliza = _modelos.PartidaPoliza
ResultadoValidacionPoliza = _modelos.ResultadoValidacionPoliza
ResultadoReintento = _modelos.ResultadoReintento
ResultadoSaga = _modelos.ResultadoSaga
AlertaIntegridad = _modelos.AlertaIntegridad
SugerenciaOrdenCompra = _modelos.SugerenciaOrdenCompra
ResultadoRiesgoCredito = _modelos.ResultadoRiesgoCredito
ResultadoConciliacionLote = _modelos.ResultadoConciliacionLote
EstadoSaga = _modelos.EstadoSaga
NivelRiesgoCredito = _modelos.NivelRiesgoCredito
SeveridadAlerta = _modelos.SeveridadAlerta
NivelAislamiento = _modelos.NivelAislamiento
ErrorTransaccionAtomica = _modelos.ErrorTransaccionAtomica
ErrorDeadlockDetectado = _modelos.ErrorDeadlockDetectado
ErrorIdempotenciaReintento = _modelos.ErrorIdempotenciaReintento
ErrorPolizaDescuadrada = _modelos.ErrorPolizaDescuadrada
ErrorCuentaInactiva = _modelos.ErrorCuentaInactiva
ErrorPeriodoCerrado = _modelos.ErrorPeriodoCerrado
ErrorAutorizacionRequerida = _modelos.ErrorAutorizacionRequerida
ErrorValidacionDominio = _modelos.ErrorValidacionDominio
a_decimal = _modelos.a_decimal
configurar_logger = _modelos.configurar_logger
utc_now_iso = _modelos.utc_now_iso

BitacoraInmutable = _nucleo.BitacoraInmutable
UnitOfWork = _nucleo.UnitOfWork
persistir_poliza_contable = _nucleo.persistir_poliza_contable

LOGGER = configurar_logger("erp.integridad.agentes.182078")


def _guardar_alerta(conn: sqlite3.Connection | None, alerta: AlertaIntegridad) -> None:
    """Persiste una alerta generada por un agente si se dispone de conexión activa."""
    if conn is None:
        return
    en_tx = conn.in_transaction
    if not en_tx:
        conn.execute("BEGIN IMMEDIATE;")
    try:
        conn.execute(
            """
            INSERT INTO alertas_integridad (
                agente, severidad, destinatario, codigo, referencia, mensaje, metadata_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?);
            """,
            (
                alerta.agente,
                alerta.severidad.value,
                alerta.destinatario,
                alerta.codigo,
                alerta.referencia,
                alerta.mensaje,
                json.dumps(alerta.metadata, ensure_ascii=False, default=str),
            ),
        )
        if not en_tx:
            conn.execute("COMMIT;")
    except BaseException:
        if not en_tx and conn.in_transaction:
            conn.execute("ROLLBACK;")
        raise


# ============================================================================
# 1. AGENTE VALIDADOR DE PÓLIZAS
#    Algoritmo: Sistema basado en reglas con encadenamiento hacia adelante
#    Trazabilidad: RN-01, RN-03, TU-03
# ============================================================================
@dataclass(frozen=True)
class ReglaProduccion:
    """Regla SI <condiciones sobre memoria de trabajo> ENTONCES <acción>."""

    id_regla: str
    nombre: str
    prioridad: int
    condicion: Callable[[dict[str, Any]], bool]
    accion: Callable[[dict[str, Any]], None]


class PolizaValidator:
    """Agente validador de pólizas mediante motor de encadenamiento hacia adelante.

    Aplica reglas contables encadenadas antes de permitir persistir una póliza:
        - R1: Estructura y montos positivos en partidas.
        - R2: Todas las cuentas existen y están activas en el catálogo.
        - R3 / R3B: Periodo contable abierto (RN-03); solo se permiten pólizas de ajuste
          en periodo abierto autorizadas por el rol `Contador General`.
        - R4: Partida doble exacta sum(cargos) == sum(abonos) (RN-01 / TU-03).
        - R5: Emisión final de aprobación de guardado.
    """

    ROL_CONTADOR_GENERAL = "Contador General"

    def __init__(
        self,
        cuentas_activas: set[str] | None = None,
        periodos_estatus: dict[str, str] | None = None,
    ) -> None:
        self._cuentas_activas_default = cuentas_activas
        self._periodos_estatus_default = periodos_estatus or {}
        self._reglas: list[ReglaProduccion] = self._construir_base_reglas()

    def _construir_base_reglas(self) -> list[ReglaProduccion]:
        return sorted(
            [
                ReglaProduccion(
                    id_regla="R1_PARTIDAS_VALIDAS",
                    nombre="Validación estructural de partidas",
                    prioridad=10,
                    condicion=lambda m: "partidas_validas" not in m and not m.get("detener"),
                    accion=self._regla_partidas_validas,
                ),
                ReglaProduccion(
                    id_regla="R2_CUENTAS_ACTIVAS",
                    nombre="Validación de cuentas activas en catálogo",
                    prioridad=20,
                    condicion=lambda m: m.get("partidas_validas") is True
                    and "cuentas_activas_ok" not in m
                    and not m.get("detener"),
                    accion=self._regla_cuentas_activas,
                ),
                ReglaProduccion(
                    id_regla="R3_PERIODO_CONTABLE",
                    nombre="Validación de periodo contable abierto (RN-03)",
                    prioridad=30,
                    condicion=lambda m: m.get("cuentas_activas_ok") is True
                    and "periodo_evaluado" not in m
                    and not m.get("detener"),
                    accion=self._regla_periodo_contable,
                ),
                ReglaProduccion(
                    id_regla="R3B_AJUSTE_CONTADOR_GENERAL",
                    nombre="Validación de autorización de póliza de ajuste (RN-03)",
                    prioridad=35,
                    condicion=lambda m: m.get("requiere_revision_ajuste") is True
                    and "periodo_ok" not in m
                    and not m.get("detener"),
                    accion=self._regla_ajuste_contador,
                ),
                ReglaProduccion(
                    id_regla="R4_PARTIDA_DOBLE",
                    nombre="Validación de cuadre cargos = abonos (RN-01 / TU-03)",
                    prioridad=40,
                    condicion=lambda m: m.get("periodo_ok") is True
                    and "poliza_cuadrada" not in m
                    and not m.get("detener"),
                    accion=self._regla_partida_doble,
                ),
                ReglaProduccion(
                    id_regla="R5_APROBACION_GUARDADO",
                    nombre="Autorización final de persistencia de póliza",
                    prioridad=50,
                    condicion=lambda m: m.get("partidas_validas") is True
                    and m.get("cuentas_activas_ok") is True
                    and m.get("periodo_ok") is True
                    and m.get("poliza_cuadrada") is True
                    and "aprobada_para_guardar" not in m
                    and not m.get("detener"),
                    accion=self._regla_aprobacion_final,
                ),
            ],
            key=lambda r: r.prioridad,
        )

    @staticmethod
    def _regla_partidas_validas(m: dict[str, Any]) -> None:
        poliza: PolizaContable = m["poliza"]
        if len(poliza.partidas) < 2:
            m["detener"] = True
            m["regla_fallida"] = "R1_PARTIDAS_VALIDAS"
            m["excepcion"] = ErrorValidacionDominio("Una póliza contable debe contener al menos 2 partidas")
            return
        for p in poliza.partidas:
            if p.cargo < Decimal("0.00") or p.abono < Decimal("0.00"):
                m["detener"] = True
                m["regla_fallida"] = "R1_PARTIDAS_VALIDAS"
                m["excepcion"] = ErrorValidacionDominio("Los cargos y abonos no pueden ser negativos")
                return
            if (p.cargo == Decimal("0.00") and p.abono == Decimal("0.00")) or (
                p.cargo > Decimal("0.00") and p.abono > Decimal("0.00")
            ):
                m["detener"] = True
                m["regla_fallida"] = "R1_PARTIDAS_VALIDAS"
                m["excepcion"] = ErrorValidacionDominio(
                    f"Partida de cuenta {p.cuenta_codigo} debe tener exclusivamente cargo o abono mayor a cero"
                )
                return
        m["partidas_validas"] = True

    @staticmethod
    def _regla_cuentas_activas(m: dict[str, Any]) -> None:
        poliza: PolizaContable = m["poliza"]
        catalogo_activo: set[str] | None = m["cuentas_activas"]
        if catalogo_activo is not None:
            for p in poliza.partidas:
                if p.cuenta_codigo not in catalogo_activo:
                    m["detener"] = True
                    m["regla_fallida"] = "R2_CUENTAS_ACTIVAS"
                    m["excepcion"] = ErrorCuentaInactiva(p.cuenta_codigo)
                    return
        m["cuentas_activas_ok"] = True

    @staticmethod
    def _regla_periodo_contable(m: dict[str, Any]) -> None:
        poliza: PolizaContable = m["poliza"]
        periodos: dict[str, str] = m["periodos_estatus"]
        periodo_fecha = poliza.fecha[:7]
        estatus_fecha = periodos.get(periodo_fecha)

        m["periodo_evaluado"] = True
        if estatus_fecha == "CERRADO":
            # RN-03: No se permiten movimientos con fecha en periodo cerrado;
            # correcciones solo como póliza de ajuste en periodo ABIERTO autorizada por Contador General.
            if poliza.es_ajuste and poliza.periodo_objetivo and periodos.get(poliza.periodo_objetivo) == "ABIERTO":
                m["requiere_revision_ajuste"] = True
                return
            m["detener"] = True
            m["regla_fallida"] = "R3_PERIODO_CONTABLE"
            m["excepcion"] = ErrorPeriodoCerrado(
                f"RN-03: Periodo contable '{periodo_fecha}' cerrado; no se permiten altas, cambios ni bajas"
            )
            return

        if poliza.es_ajuste:
            m["requiere_revision_ajuste"] = True
            return

        if periodos and estatus_fecha is None:
            m["detener"] = True
            m["regla_fallida"] = "R3_PERIODO_CONTABLE"
            m["excepcion"] = ErrorPeriodoCerrado(
                f"RN-03: Periodo contable '{periodo_fecha}' no registrado o no habilitado"
            )
            return

        m["periodo_ok"] = True

    @classmethod
    def _regla_ajuste_contador(cls, m: dict[str, Any]) -> None:
        poliza: PolizaContable = m["poliza"]
        periodos: dict[str, str] = m["periodos_estatus"]
        periodo_destino = poliza.periodo
        if periodos and periodos.get(periodo_destino) != "ABIERTO":
            m["detener"] = True
            m["regla_fallida"] = "R3B_AJUSTE_CONTADOR_GENERAL"
            m["excepcion"] = ErrorPeriodoCerrado(
                f"RN-03: Las pólizas de ajuste solo se permiten en un periodo ABIERTO (recibido: {periodo_destino})"
            )
            return
        if poliza.rol_autorizador != cls.ROL_CONTADOR_GENERAL:
            m["detener"] = True
            m["regla_fallida"] = "R3B_AJUSTE_CONTADOR_GENERAL"
            m["excepcion"] = ErrorAutorizacionRequerida(
                f"RN-03: Toda póliza de ajuste requiere autorización del rol '{cls.ROL_CONTADOR_GENERAL}'",
                regla_id="RN-03",
            )
            return
        m["periodo_ok"] = True

    @staticmethod
    def _regla_partida_doble(m: dict[str, Any]) -> None:
        poliza: PolizaContable = m["poliza"]
        total_cargos = poliza.total_cargos
        total_abonos = poliza.total_abonos
        diferencia = a_decimal(abs(total_cargos - total_abonos))
        m["total_cargos"] = str(total_cargos)
        m["total_abonos"] = str(total_abonos)
        m["diferencia"] = diferencia
        if diferencia != Decimal("0.00"):
            m["detener"] = True
            m["regla_fallida"] = "R4_PARTIDA_DOBLE"
            m["excepcion"] = ErrorPolizaDescuadrada(diferencia)
            return
        m["poliza_cuadrada"] = True

    @staticmethod
    def _regla_aprobacion_final(m: dict[str, Any]) -> None:
        m["aprobada_para_guardar"] = True

    def _cargar_contexto_bd(
        self, conn: sqlite3.Connection | None
    ) -> tuple[set[str] | None, dict[str, str]]:
        if conn is None:
            return self._cuentas_activas_default, dict(self._periodos_estatus_default)

        cuentas = {
            str(r["codigo"])
            for r in conn.execute("SELECT codigo FROM catalogo_cuentas WHERE activa = 1;").fetchall()
        }
        periodos = {
            str(r["periodo"]): str(r["estatus"])
            for r in conn.execute("SELECT periodo, estatus FROM periodos_contables;").fetchall()
        }
        return cuentas, periodos

    def Validar(
        self,
        poliza: PolizaContable,
        conn: sqlite3.Connection | None = None,
        raise_on_error: bool = True,
    ) -> ResultadoValidacionPoliza:
        """TU-03 / RN-01 / RN-03: Ejecuta inferencia con encadenamiento hacia adelante."""
        cuentas_activas, periodos_estatus = self._cargar_contexto_bd(conn)
        memoria: dict[str, Any] = {
            "poliza": poliza,
            "cuentas_activas": cuentas_activas,
            "periodos_estatus": periodos_estatus,
            "detener": False,
        }
        reglas_disparadas: list[str] = []
        reglas_ya_ejecutadas: set[str] = set()

        # Ciclo clásico de Forward Chaining hasta punto fijo o violación de regla
        progreso = True
        while progreso and not memoria["detener"]:
            progreso = False
            for regla in self._reglas:
                if regla.id_regla in reglas_ya_ejecutadas:
                    continue
                if regla.condicion(memoria):
                    regla.accion(memoria)
                    reglas_ya_ejecutadas.add(regla.id_regla)
                    reglas_disparadas.append(regla.id_regla)
                    progreso = True
                    if memoria["detener"]:
                        break

        hechos_limpios = {
            k: v
            for k, v in memoria.items()
            if k not in ("poliza", "cuentas_activas", "periodos_estatus", "excepcion")
        }

        if memoria.get("detener"):
            exc: Exception = memoria["excepcion"]
            resultado = ResultadoValidacionPoliza(
                valida=False,
                error=str(exc),
                regla_fallida=memoria.get("regla_fallida"),
                diferencia=memoria.get("diferencia", Decimal("0.00")),
                reglas_disparadas=reglas_disparadas,
                hechos_inferidos=hechos_limpios,
            )
            LOGGER.warning(
                "Póliza rechazada por agente validador",
                extra={"datos": {"folio": poliza.folio, "regla": resultado.regla_fallida, "error": resultado.error}},
            )
            if raise_on_error:
                raise exc
            return resultado

        return ResultadoValidacionPoliza(
            valida=bool(memoria.get("aprobada_para_guardar")),
            error=None,
            regla_fallida=None,
            diferencia=Decimal("0.00"),
            reglas_disparadas=reglas_disparadas,
            hechos_inferidos=hechos_limpios,
        )

    def validar(
        self,
        poliza: PolizaContable,
        conn: sqlite3.Connection | None = None,
        raise_on_error: bool = True,
    ) -> ResultadoValidacionPoliza:
        """Alias snake_case de Validar()."""
        return self.Validar(poliza, conn=conn, raise_on_error=raise_on_error)

    def validar_y_guardar(
        self,
        poliza: PolizaContable,
        conn: sqlite3.Connection,
        bitacora: BitacoraInmutable | None = None,
        direccion_ip: str = "127.0.0.1",
    ) -> int:
        """Valida mediante encadenamiento hacia adelante y persiste atómicamente solo si es válida."""
        self.Validar(poliza, conn=conn, raise_on_error=True)
        uow = UnitOfWork(conn, NivelAislamiento.SERIALIZABLE, bitacora)
        uow.begin()
        try:
            poliza_id = persistir_poliza_contable(conn, poliza)
            if bitacora is not None:
                bitacora.registrar(
                    conn=conn,
                    usuario=poliza.usuario,
                    direccion_ip=direccion_ip,
                    modulo="CONTABILIDAD",
                    accion="CREAR_POLIZA",
                    entidad="polizas_contables",
                    entidad_id=poliza_id,
                    valores_antes=None,
                    valores_despues={
                        "folio": poliza.folio,
                        "periodo": poliza.periodo,
                        "total_cargos": str(poliza.total_cargos),
                        "total_abonos": str(poliza.total_abonos),
                    },
                    monto=poliza.total_cargos,
                )
            uow.Commit()
            return poliza_id
        except BaseException:
            uow.Rollback()
            raise


AgenteValidadorPolizas = PolizaValidator


# ============================================================================
# 2. AGENTE DE CONCURRENCIA
#    Algoritmo: Grafo de espera (Wait-For Graph) + detección de ciclos por DFS
#    Trazabilidad: RF-02, TU-04, TF-02
# ============================================================================
class AgenteConcurrencia:
    """Detecta interbloqueos (deadlocks) usando un Grafo de Espera y DFS.

    Si se encuentra un ciclo T_a -> T_b -> ... -> T_a, aborta la transacción más
    reciente del ciclo, libera sus bloqueos y la encola para reintento seguro.
    """

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._propietario_recurso: dict[str, str] = {}
        self._recursos_por_tx: dict[str, set[str]] = {}
        self._grafo_espera: dict[str, set[str]] = {}
        self._orden_creacion: dict[str, tuple[float, int]] = {}
        self._secuencia: int = 0
        self.cola_reintentos_deadlock: list[dict[str, Any]] = []

    def registrar_transaccion(self, tx_id: str) -> None:
        """Registra una transacción con su marca temporal monotónica de creación."""
        with self._lock:
            if tx_id not in self._orden_creacion:
                self._secuencia += 1
                self._orden_creacion[tx_id] = (time.monotonic(), self._secuencia)
                self._recursos_por_tx.setdefault(tx_id, set())
                self._grafo_espera.setdefault(tx_id, set())

    def solicitar_recurso(self, tx_id: str, recurso: str) -> dict[str, Any]:
        """Solicita bloqueo de un recurso; detecta ciclos en el Wait-For Graph por DFS."""
        with self._lock:
            self.registrar_transaccion(tx_id)
            propietario = self._propietario_recurso.get(recurso)

            if propietario is None or propietario == tx_id:
                self._propietario_recurso[recurso] = tx_id
                self._recursos_por_tx[tx_id].add(recurso)
                return {"estado": "ADQUIRIDO", "tx_id": tx_id, "recurso": recurso}

            # La transacción tx_id debe esperar a propietario -> arista en Wait-For Graph
            self._grafo_espera.setdefault(tx_id, set()).add(propietario)

            ciclo = self.detectar_ciclo_dfs()
            if ciclo is not None:
                nodos_ciclo = ciclo[:-1]  # el último repite al primero
                victima = max(nodos_ciclo, key=lambda t: self._orden_creacion[t])
                self._abortar_transaccion_interna(victima, ciclo, recurso)
                raise ErrorDeadlockDetectado(
                    f"RF-02: Interbloqueo detectado en ciclo {' -> '.join(ciclo)}; "
                    f"se aborta la transacción más reciente '{victima}' y se envía a reintento",
                    transaccion_abortada=victima,
                    ciclo=ciclo,
                )

            return {
                "estado": "ESPERANDO",
                "tx_id": tx_id,
                "recurso": recurso,
                "esperando_a": propietario,
            }

    def liberar_recurso(self, tx_id: str, recurso: str) -> None:
        """Libera un recurso retenido por la transacción y limpia aristas entrantes."""
        with self._lock:
            if self._propietario_recurso.get(recurso) == tx_id:
                del self._propietario_recurso[recurso]
            if tx_id in self._recursos_por_tx:
                self._recursos_por_tx[tx_id].discard(recurso)
            # Limpiar esperas hacia tx_id si ya no retiene recursos requeridos
            if not self._recursos_por_tx.get(tx_id):
                for origen in list(self._grafo_espera):
                    self._grafo_espera[origen].discard(tx_id)

    def finalizar_transaccion(self, tx_id: str) -> None:
        """Libera todos los recursos y elimina la transacción del grafo de espera."""
        with self._lock:
            for recurso in list(self._recursos_por_tx.get(tx_id, set())):
                if self._propietario_recurso.get(recurso) == tx_id:
                    del self._propietario_recurso[recurso]
            self._recursos_por_tx.pop(tx_id, None)
            self._grafo_espera.pop(tx_id, None)
            for origen in list(self._grafo_espera):
                self._grafo_espera[origen].discard(tx_id)
            self._orden_creacion.pop(tx_id, None)

    def _abortar_transaccion_interna(self, victima: str, ciclo: list[str], recurso_detonante: str) -> None:
        evento = {
            "tx_id": victima,
            "ciclo": list(ciclo),
            "recurso_detonante": recurso_detonante,
            "timestamp_utc": utc_now_iso(),
            "estado": "EN_COLA_REINTENTO",
        }
        self.cola_reintentos_deadlock.append(evento)
        self.finalizar_transaccion(victima)
        LOGGER.warning("Deadlock resuelto abortando transacción más reciente", extra={"datos": evento})

    def detectar_ciclo_dfs(self) -> list[str] | None:
        """Búsqueda en profundidad (DFS) de 3 colores para detectar ciclos dirigidos."""
        with self._lock:
            # 0 = BLANCO (no visitado), 1 = GRIS (en pila recursiva), 2 = NEGRO (completado)
            estado: dict[str, int] = {nodo: 0 for nodo in self._grafo_espera}
            pila: list[str] = []

            def _dfs(nodo: str) -> list[str] | None:
                estado[nodo] = 1
                pila.append(nodo)
                for vecino in sorted(self._grafo_espera.get(nodo, set())):
                    estado_vec = estado.get(vecino, 0)
                    if estado_vec == 1:
                        idx = pila.index(vecino)
                        return pila[idx:] + [vecino]
                    if estado_vec == 0:
                        encontrado = _dfs(vecino)
                        if encontrado is not None:
                            return encontrado
                pila.pop()
                estado[nodo] = 2
                return None

            for nodo in sorted(self._grafo_espera):
                if estado[nodo] == 0:
                    ciclo = _dfs(nodo)
                    if ciclo is not None:
                        return ciclo
            return None

    def snapshot_grafo(self) -> dict[str, list[str]]:
        """Devuelve representación inmutable del grafo de espera actual."""
        with self._lock:
            return {k: sorted(v) for k, v in self._grafo_espera.items() if v}


# ============================================================================
# 3. AGENTE DE REINTENTOS
#    Algoritmo: Retroceso exponencial con variación aleatoria (Exponential Backoff
#               with Jitter) + claves de idempotencia
#    Trazabilidad: RF-04, TU-05
# ============================================================================
class RetryQueue:
    """Cola de reintentos idempotentes con exponential backoff + jitter (RF-04, TU-05)."""

    def __init__(
        self,
        conn: sqlite3.Connection | None = None,
        base_delay: float = 1.0,
        jitter_max: float = 0.5,
        max_intentos: int = 4,
        sleep_fn: Callable[[float], None] = time.sleep,
        seed: int | None = None,
    ) -> None:
        self.conn = conn
        self.base_delay = float(base_delay)
        self.jitter_max = float(jitter_max)
        self.max_intentos = int(max_intentos)
        self.sleep_fn = sleep_fn
        self._rng = random.Random(seed)
        self._lock = threading.RLock()
        self._memoria_idempotencia: dict[str, dict[str, Any]] = {}

    def calcular_espera(self, intento_indice: int) -> float:
        """Calcula espera = base_delay * 2^intento + U(0, jitter_max) -> 1, 2, 4, 8... + jitter."""
        backoff = self.base_delay * (2 ** intento_indice)
        jitter = self._rng.uniform(0.0, self.jitter_max) if self.jitter_max > 0 else 0.0
        return round(backoff + jitter, 6)

    def _buscar_registro_completado(self, idempotency_key: str) -> dict[str, Any] | None:
        if idempotency_key in self._memoria_idempotencia:
            reg = self._memoria_idempotencia[idempotency_key]
            if reg["estado"] == "COMPLETADO":
                return reg
        if self.conn is not None:
            fila = self.conn.execute(
                "SELECT * FROM cola_reintentos WHERE idempotency_key = ? AND estado = 'COMPLETADO';",
                (idempotency_key,),
            ).fetchone()
            if fila is not None:
                reg = {
                    "estado": "COMPLETADO",
                    "servicio_externo": fila["servicio_externo"],
                    "intentos": int(fila["intentos"]),
                    "cfdi_uuid": fila["cfdi_uuid"],
                    "respuesta": json.loads(fila["respuesta_json"]) if fila["respuesta_json"] else {},
                }
                self._memoria_idempotencia[idempotency_key] = reg
                return reg
        return None

    def _persistir_estado(
        self,
        idempotency_key: str,
        servicio_externo: str,
        payload: dict[str, Any],
        estado: str,
        intentos: int,
        respuesta: dict[str, Any] | None = None,
        cfdi_uuid: str | None = None,
        ultimo_error: str | None = None,
    ) -> None:
        if estado == "COMPLETADO":
            self._memoria_idempotencia[idempotency_key] = {
                "estado": estado,
                "servicio_externo": servicio_externo,
                "intentos": intentos,
                "cfdi_uuid": cfdi_uuid,
                "respuesta": dict(respuesta or {}),
            }
        if self.conn is None:
            return
        en_tx = self.conn.in_transaction
        if not en_tx:
            self.conn.execute("BEGIN IMMEDIATE;")
        try:
            self.conn.execute(
                """
                INSERT INTO cola_reintentos (
                    idempotency_key, servicio_externo, payload_json, estado,
                    intentos, max_intentos, cfdi_uuid, respuesta_json, ultimo_error, actualizado_en
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(idempotency_key) DO UPDATE SET
                    estado = excluded.estado,
                    intentos = excluded.intentos,
                    cfdi_uuid = COALESCE(excluded.cfdi_uuid, cola_reintentos.cfdi_uuid),
                    respuesta_json = COALESCE(excluded.respuesta_json, cola_reintentos.respuesta_json),
                    ultimo_error = excluded.ultimo_error,
                    actualizado_en = excluded.actualizado_en;
                """,
                (
                    idempotency_key,
                    servicio_externo,
                    json.dumps(payload, ensure_ascii=False, default=str),
                    estado,
                    intentos,
                    self.max_intentos,
                    cfdi_uuid,
                    json.dumps(respuesta, ensure_ascii=False, default=str) if respuesta is not None else None,
                    ultimo_error,
                    utc_now_iso(),
                ),
            )
            if not en_tx:
                self.conn.execute("COMMIT;")
        except BaseException:
            if not en_tx and self.conn.in_transaction:
                self.conn.execute("ROLLBACK;")
            raise

    def Enviar(
        self,
        idempotency_key: str,
        servicio_externo: str,
        payload: dict[str, Any],
        operacion_fn: Callable[[dict[str, Any], str], dict[str, Any]],
        max_intentos: int | None = None,
    ) -> ResultadoReintento:
        """TU-05 / RF-04: Envía operación externa con idempotencia y backoff exponencial + jitter."""
        clave = str(idempotency_key).strip()
        if not clave:
            raise ErrorIdempotenciaReintento("RF-04: La clave de idempotencia es obligatoria")

        limite = max_intentos or self.max_intentos
        with self._lock:
            previo = self._buscar_registro_completado(clave)
            if previo is not None:
                LOGGER.info(
                    "Reintento idempotente detectado; se devuelve resultado previo sin duplicar",
                    extra={"datos": {"idempotency_key": clave, "cfdi_uuid": previo.get("cfdi_uuid")}},
                )
                return ResultadoReintento(
                    idempotency_key=clave,
                    servicio_externo=servicio_externo,
                    estado="COMPLETADO",
                    duplicado_evitado=True,
                    intentos_realizados=0,
                    esperas_segundos=[],
                    respuesta=dict(previo["respuesta"]),
                    cfdi_uuid=previo.get("cfdi_uuid"),
                )

            esperas: list[float] = []
            ultimo_error: Exception | None = None
            for intento in range(1, limite + 1):
                try:
                    self._persistir_estado(clave, servicio_externo, payload, "EN_PROCESO", intento)
                    respuesta = operacion_fn(payload, clave)
                    cfdi_uuid = respuesta.get("uuid") or respuesta.get("cfdi_uuid")
                    self._persistir_estado(
                        clave,
                        servicio_externo,
                        payload,
                        "COMPLETADO",
                        intento,
                        respuesta=respuesta,
                        cfdi_uuid=cfdi_uuid,
                    )
                    return ResultadoReintento(
                        idempotency_key=clave,
                        servicio_externo=servicio_externo,
                        estado="COMPLETADO",
                        duplicado_evitado=False,
                        intentos_realizados=intento,
                        esperas_segundos=esperas,
                        respuesta=dict(respuesta),
                        cfdi_uuid=cfdi_uuid,
                    )
                except Exception as exc:  # noqa: BLE001 - fallas transitorias externas
                    ultimo_error = exc
                    if intento < limite:
                        espera = self.calcular_espera(intento - 1)
                        esperas.append(espera)
                        self._persistir_estado(
                            clave, servicio_externo, payload, "PENDIENTE", intento, ultimo_error=str(exc)
                        )
                        LOGGER.warning(
                            "Falla transitoria en servicio externo; programando backoff exponencial",
                            extra={
                                "datos": {
                                    "idempotency_key": clave,
                                    "servicio": servicio_externo,
                                    "intento": intento,
                                    "espera_s": espera,
                                    "error": str(exc),
                                }
                            },
                        )
                        self.sleep_fn(espera)
                    else:
                        self._persistir_estado(
                            clave,
                            servicio_externo,
                            payload,
                            "FALLIDO_DEFINITIVO",
                            intento,
                            ultimo_error=str(exc),
                        )

            raise ErrorIdempotenciaReintento(
                f"RF-04: Agotados {limite} reintentos para {servicio_externo} (clave={clave}): {ultimo_error}"
            )

    def enviar(self, *args: Any, **kwargs: Any) -> ResultadoReintento:
        """Alias snake_case de Enviar()."""
        return self.Enviar(*args, **kwargs)


AgenteReintentos = RetryQueue


# ============================================================================
# 4. AGENTE ORQUESTADOR DE COMPENSACIONES
#    Algoritmo: Máquina de estados finitos (Patrón Saga)
#    Trazabilidad: RF-01, RF-05, TF-03
# ============================================================================
@dataclass(frozen=True)
class PasoSaga:
    """Define una acción local/externa y su acción compensatoria inversa."""

    nombre: str
    estado_al_completar: EstadoSaga
    ejecutar: Callable[[dict[str, Any]], dict[str, Any]]
    compensar: Callable[[dict[str, Any]], dict[str, Any]] | None = None


class AgenteOrquestadorCompensaciones:
    """Máquina de estados finitos (Patrón Saga) para transacciones distribuidas (RF-01, RF-05, TF-03)."""

    TRANSICIONES_VALIDAS: dict[EstadoSaga, set[EstadoSaga]] = {
        EstadoSaga.INICIADA: {
            EstadoSaga.COBRADA,
            EstadoSaga.REGISTRADA,
            EstadoSaga.COMPENSANDO,
            EstadoSaga.REVERTIDA,
            EstadoSaga.FALLIDA,
        },
        EstadoSaga.COBRADA: {EstadoSaga.REGISTRADA, EstadoSaga.COMPLETADA, EstadoSaga.COMPENSANDO},
        EstadoSaga.REGISTRADA: {EstadoSaga.COMPLETADA, EstadoSaga.COMPENSANDO},
        EstadoSaga.COMPENSANDO: {EstadoSaga.REVERTIDA, EstadoSaga.FALLIDA},
        EstadoSaga.COMPLETADA: set(),
        EstadoSaga.REVERTIDA: set(),
        EstadoSaga.FALLIDA: set(),
    }

    def __init__(
        self,
        conn: sqlite3.Connection | None = None,
        bitacora: BitacoraInmutable | None = None,
        umbral_compensacion_seg: float = 300.0,
    ) -> None:
        self.conn = conn
        self.bitacora = bitacora or BitacoraInmutable()
        self.umbral_compensacion_seg = umbral_compensacion_seg

    def _transicionar(
        self,
        saga_id: str,
        estado_actual: EstadoSaga,
        estado_nuevo: EstadoSaga,
        historial: list[str],
        duracion_comp: float | None = None,
        detalle: str = "",
    ) -> EstadoSaga:
        if estado_nuevo not in self.TRANSICIONES_VALIDAS[estado_actual]:
            raise ErrorTransaccionAtomica(
                f"Transición FSM Saga ilegal: {estado_actual.value} -> {estado_nuevo.value}"
            )
        historial.append(estado_nuevo.value)
        if self.conn is not None:
            en_tx = self.conn.in_transaction
            if not en_tx:
                self.conn.execute("BEGIN IMMEDIATE;")
            try:
                self.conn.execute(
                    """
                    UPDATE saga_ejecuciones
                    SET estado = ?, actualizada_en = ?, duracion_compensacion_seg = COALESCE(?, duracion_compensacion_seg),
                        detalle = ?
                    WHERE saga_id = ?;
                    """,
                    (estado_nuevo.value, utc_now_iso(), duracion_comp, detalle, saga_id),
                )
                if not en_tx:
                    self.conn.execute("COMMIT;")
            except BaseException:
                if not en_tx and self.conn.in_transaction:
                    self.conn.execute("ROLLBACK;")
                raise
        return estado_nuevo

    def _registrar_paso_db(
        self, saga_id: str, orden: int, nombre: str, estado_paso: str, resultado: dict[str, Any]
    ) -> None:
        if self.conn is None:
            return
        en_tx = self.conn.in_transaction
        if not en_tx:
            self.conn.execute("BEGIN IMMEDIATE;")
        try:
            self.conn.execute(
                """
                INSERT INTO saga_pasos (saga_id, orden, nombre_paso, estado, resultado_json, ejecutado_en)
                VALUES (?, ?, ?, ?, ?, ?);
                """,
                (
                    saga_id,
                    orden,
                    nombre,
                    estado_paso,
                    json.dumps(resultado, ensure_ascii=False, default=str),
                    utc_now_iso(),
                ),
            )
            if not en_tx:
                self.conn.execute("COMMIT;")
        except BaseException:
            if not en_tx and self.conn.in_transaction:
                self.conn.execute("ROLLBACK;")
            raise

    def ejecutar_saga(
        self,
        tipo_operacion: str,
        referencia_entidad: str,
        pasos: list[PasoSaga],
        contexto_inicial: dict[str, Any] | None = None,
        usuario: str = "sistema",
        direccion_ip: str = "127.0.0.1",
        saga_id: str | None = None,
    ) -> ResultadoSaga:
        """Ejecuta una Saga paso a paso y compensa en orden estrictamente inverso ante fallo."""
        sid = saga_id or f"SAGA-{uuid.uuid4().hex[:12].upper()}"
        estado_actual = EstadoSaga.INICIADA
        historial: list[str] = [estado_actual.value]
        contexto: dict[str, Any] = dict(contexto_inicial or {})
        completados: list[tuple[int, PasoSaga]] = []
        pasos_ejecutados: list[str] = []
        pasos_compensados: list[str] = []
        ahora = utc_now_iso()

        if self.conn is not None:
            en_tx = self.conn.in_transaction
            if not en_tx:
                self.conn.execute("BEGIN IMMEDIATE;")
            try:
                self.conn.execute(
                    """
                    INSERT INTO saga_ejecuciones (
                        saga_id, tipo_operacion, referencia_entidad, estado, iniciada_en, actualizada_en, detalle
                    ) VALUES (?, ?, ?, ?, ?, ?, ?);
                    """,
                    (sid, tipo_operacion, referencia_entidad, estado_actual.value, ahora, ahora, "Iniciada"),
                )
                if not en_tx:
                    self.conn.execute("COMMIT;")
            except BaseException:
                if not en_tx and self.conn.in_transaction:
                    self.conn.execute("ROLLBACK;")
                raise

        error_original: str | None = None
        for idx, paso in enumerate(pasos, start=1):
            try:
                salida = paso.ejecutar(contexto) or {}
                contexto.update(salida)
                pasos_ejecutados.append(paso.nombre)
                completados.append((idx, paso))
                self._registrar_paso_db(sid, idx, paso.nombre, "EJECUTADO", salida)
                estado_actual = self._transicionar(
                    sid, estado_actual, paso.estado_al_completar, historial, detalle=f"Paso {paso.nombre} OK"
                )
            except Exception as exc:  # noqa: BLE001 - cualquier fallo dispara compensación Saga
                error_original = str(exc)
                self._registrar_paso_db(sid, idx, paso.nombre, "FALLIDO", {"error": error_original})
                inicio_comp = time.monotonic()
                estado_actual = self._transicionar(
                    sid, estado_actual, EstadoSaga.COMPENSANDO, historial, detalle=f"Fallo en {paso.nombre}: {exc}"
                )

                # Compensación en orden inverso (LIFO)
                fallo_compensacion = False
                for orden_prev, paso_prev in reversed(completados):
                    if paso_prev.compensar is None:
                        continue
                    try:
                        res_comp = paso_prev.compensar(contexto) or {}
                        contexto.update(res_comp)
                        pasos_compensados.append(paso_prev.nombre)
                        self._registrar_paso_db(sid, orden_prev, paso_prev.nombre, "COMPENSADO", res_comp)
                    except Exception as comp_exc:  # noqa: BLE001
                        fallo_compensacion = True
                        error_original = f"{error_original} | Fallo compensación {paso_prev.nombre}: {comp_exc}"

                duracion_comp = round(time.monotonic() - inicio_comp, 6)
                estado_destino = EstadoSaga.FALLIDA if fallo_compensacion else EstadoSaga.REVERTIDA
                estado_actual = self._transicionar(
                    sid,
                    estado_actual,
                    estado_destino,
                    historial,
                    duracion_comp=duracion_comp,
                    detalle=f"Compensación finalizada en {duracion_comp:.4f}s",
                )
                return ResultadoSaga(
                    saga_id=sid,
                    estado_final=estado_actual,
                    historial_estados=historial,
                    pasos_ejecutados=pasos_ejecutados,
                    pasos_compensados=pasos_compensados,
                    duracion_compensacion_seg=duracion_comp,
                    error=error_original,
                    datos_salida=contexto,
                )

        if estado_actual != EstadoSaga.COMPLETADA and EstadoSaga.COMPLETADA in self.TRANSICIONES_VALIDAS[estado_actual]:
            estado_actual = self._transicionar(
                sid, estado_actual, EstadoSaga.COMPLETADA, historial, detalle="Saga completada"
            )

        return ResultadoSaga(
            saga_id=sid,
            estado_final=estado_actual,
            historial_estados=historial,
            pasos_ejecutados=pasos_ejecutados,
            pasos_compensados=[],
            duracion_compensacion_seg=0.0,
            error=None,
            datos_salida=contexto,
        )

    def procesar_pago_en_linea_con_compensacion(
        self,
        pedido_id: int,
        monto: Decimal | float | str,
        pasarela_cobro_fn: Callable[[int, Decimal], dict[str, Any]],
        pasarela_reembolso_fn: Callable[[str, Decimal], dict[str, Any]],
        registro_erp_fn: Callable[[sqlite3.Connection, int, Decimal, str], dict[str, Any]],
        usuario: str = "ecommerce",
        direccion_ip: str = "127.0.0.1",
    ) -> ResultadoSaga:
        """TF-03: Orquesta cobro en pasarela + registro en ERP con reembolso automático < 5 min."""
        monto_dec = a_decimal(monto)

        def _cobrar(ctx: dict[str, Any]) -> dict[str, Any]:
            res = pasarela_cobro_fn(pedido_id, monto_dec)
            if not res.get("aprobado"):
                raise ErrorTransaccionAtomica(f"Pasarela rechazó cobro para pedido #{pedido_id}")
            ref_pago = str(res["referencia_pasarela"])
            if self.conn is not None:
                en_tx = self.conn.in_transaction
                if not en_tx:
                    self.conn.execute("BEGIN IMMEDIATE;")
                try:
                    self.bitacora.registrar(
                        conn=self.conn,
                        usuario=usuario,
                        direccion_ip=direccion_ip,
                        modulo="PASARELA_PAGOS",
                        accion="COBRO_APROBADO",
                        entidad="pedidos_venta",
                        entidad_id=pedido_id,
                        valores_antes={"estatus": "BORRADOR"},
                        valores_despues={"referencia_pasarela": ref_pago, "estado_saga": "cobrada"},
                        monto=monto_dec,
                    )
                    if not en_tx:
                        self.conn.execute("COMMIT;")
                except BaseException:
                    if not en_tx and self.conn.in_transaction:
                        self.conn.execute("ROLLBACK;")
                    raise
            return {"referencia_pasarela": ref_pago, "cobro_pasarela": res}

        def _compensar_reembolso(ctx: dict[str, Any]) -> dict[str, Any]:
            ref_pago = str(ctx["referencia_pasarela"])
            res_reemb = pasarela_reembolso_fn(ref_pago, monto_dec)
            if self.conn is not None:
                uow = UnitOfWork(self.conn, NivelAislamiento.SERIALIZABLE, self.bitacora)
                uow.begin()
                try:
                    self.conn.execute(
                        "UPDATE pedidos_venta SET estatus = 'Pago revertido' WHERE id = ?;",
                        (pedido_id,),
                    )
                    self.bitacora.registrar(
                        conn=self.conn,
                        usuario=usuario,
                        direccion_ip=direccion_ip,
                        modulo="ORQUESTADOR_SAGA",
                        accion="REEMBOLSO_COMPENSATORIO",
                        entidad="pedidos_venta",
                        entidad_id=pedido_id,
                        valores_antes={"referencia_pasarela": ref_pago, "estado_saga": "cobrada"},
                        valores_despues={
                            "estatus": "Pago revertido",
                            "referencia_reembolso": res_reemb.get("referencia_reembolso"),
                            "estado_saga": "revertida",
                        },
                        monto=monto_dec,
                    )
                    uow.Commit()
                except BaseException:
                    uow.Rollback()
                    raise
            return {"reembolso": res_reemb, "estatus_pedido": "Pago revertido"}

        def _registrar_erp(ctx: dict[str, Any]) -> dict[str, Any]:
            assert self.conn is not None
            return registro_erp_fn(self.conn, pedido_id, monto_dec, str(ctx["referencia_pasarela"]))

        pasos = [
            PasoSaga(
                nombre="cobro_pasarela_externa",
                estado_al_completar=EstadoSaga.COBRADA,
                ejecutar=_cobrar,
                compensar=_compensar_reembolso,
            ),
            PasoSaga(
                nombre="registro_pago_erp",
                estado_al_completar=EstadoSaga.REGISTRADA,
                ejecutar=_registrar_erp,
                compensar=None,
            ),
        ]
        return self.ejecutar_saga(
            tipo_operacion="PAGO_PEDIDO_EN_LINEA",
            referencia_entidad=f"PEDIDO-{pedido_id}",
            pasos=pasos,
            contexto_inicial={"pedido_id": pedido_id, "monto": str(monto_dec)},
            usuario=usuario,
            direccion_ip=direccion_ip,
        )


# ============================================================================
# 5. AGENTE DETECTOR DE ANOMALÍAS
#    Algoritmo: Isolation Forest (aprendizaje no supervisado, Liu-Ting-Zhou 2008)
#    Trazabilidad: RF-03
# ============================================================================
class _NodoIsolationTree:
    """Nodo interno o externo de un árbol de aislamiento (iTree)."""

    __slots__ = ("es_hoja", "tamano", "atributo", "punto_corte", "izquierdo", "derecho")

    def __init__(
        self,
        es_hoja: bool,
        tamano: int,
        atributo: int = -1,
        punto_corte: float = 0.0,
        izquierdo: "_NodoIsolationTree | None" = None,
        derecho: "_NodoIsolationTree | None" = None,
    ) -> None:
        self.es_hoja = es_hoja
        self.tamano = tamano
        self.atributo = atributo
        self.punto_corte = punto_corte
        self.izquierdo = izquierdo
        self.derecho = derecho


def _longitud_esperada_bst(n: int) -> float:
    """Factor de normalización c(n) de búsqueda fallida en BST (Liu et al., 2008)."""
    if n <= 1:
        return 0.0
    if n == 2:
        return 1.0
    euler_gamma = 0.5772156649015329
    armonico = math.log(n - 1) + euler_gamma
    return 2.0 * armonico - (2.0 * (n - 1) / n)


class IsolationForestPuro:
    """Implementación fiel de Isolation Forest en Python puro sin dependencias externas."""

    def __init__(
        self,
        n_estimators: int = 100,
        max_samples: int = 256,
        seed: int = 42,
    ) -> None:
        self.n_estimators = n_estimators
        self.max_samples = max_samples
        self.seed = seed
        self._arboles: list[_NodoIsolationTree] = []
        self._psi: int = 0

    def _construir_arbol(
        self, datos: list[list[float]], altura_actual: int, limite_altura: int, rng: random.Random
    ) -> _NodoIsolationTree:
        n = len(datos)
        if altura_actual >= limite_altura or n <= 1:
            return _NodoIsolationTree(es_hoja=True, tamano=n)

        n_cols = len(datos[0])
        columnas_candidatas = list(range(n_cols))
        rng.shuffle(columnas_candidatas)

        for col in columnas_candidatas:
            valores = [fila[col] for fila in datos]
            v_min, v_max = min(valores), max(valores)
            if v_max > v_min:
                corte = rng.uniform(v_min, v_max)
                izq = [fila for fila in datos if fila[col] < corte]
                der = [fila for fila in datos if fila[col] >= corte]
                if izq and der:
                    return _NodoIsolationTree(
                        es_hoja=False,
                        tamano=n,
                        atributo=col,
                        punto_corte=corte,
                        izquierdo=self._construir_arbol(izq, altura_actual + 1, limite_altura, rng),
                        derecho=self._construir_arbol(der, altura_actual + 1, limite_altura, rng),
                    )
        return _NodoIsolationTree(es_hoja=True, tamano=n)

    def fit(self, datos: list[list[float]]) -> "IsolationForestPuro":
        """Entrena el bosque de árboles de aislamiento sobre submuestras aleatorias."""
        if not datos:
            self._arboles = []
            self._psi = 0
            return self
        rng = random.Random(self.seed)
        self._psi = min(self.max_samples, len(datos))
        limite_altura = max(1, math.ceil(math.log2(max(self._psi, 2))))
        self._arboles = []
        for _ in range(self.n_estimators):
            muestra = rng.sample(datos, self._psi) if len(datos) > self._psi else list(datos)
            self._arboles.append(self._construir_arbol(muestra, 0, limite_altura, rng))
        return self

    @staticmethod
    def _longitud_camino(punto: list[float], nodo: _NodoIsolationTree, profundidad: int) -> float:
        if nodo.es_hoja or nodo.izquierdo is None or nodo.derecho is None:
            return float(profundidad) + _longitud_esperada_bst(nodo.tamano)
        if punto[nodo.atributo] < nodo.punto_corte:
            return IsolationForestPuro._longitud_camino(punto, nodo.izquierdo, profundidad + 1)
        return IsolationForestPuro._longitud_camino(punto, nodo.derecho, profundidad + 1)

    def anomaly_score(self, punto: list[float]) -> float:
        """Devuelve puntaje de anomalía s(x, psi) = 2^(-E[h(x)] / c(psi)) en [0, 1]."""
        if not self._arboles or self._psi <= 1:
            return 0.0
        c_psi = _longitud_esperada_bst(self._psi)
        if c_psi <= 0.0:
            return 0.0
        promedio_h = sum(self._longitud_camino(punto, a, 0) for a in self._arboles) / len(self._arboles)
        return float(2.0 ** (-promedio_h / c_psi))


class AgenteDetectorAnomalias:
    """Analiza la bitácora inmutable con Isolation Forest y alerta al Auditor (RF-03)."""

    def __init__(
        self,
        n_estimators: int = 120,
        umbral_anomalia: float = 0.60,
        hora_inicio_laboral: int = 8,
        hora_fin_laboral: int = 19,
        seed: int = 42,
    ) -> None:
        self.n_estimators = n_estimators
        self.umbral_anomalia = umbral_anomalia
        self.hora_inicio_laboral = hora_inicio_laboral
        self.hora_fin_laboral = hora_fin_laboral
        self.seed = seed

    def _distancia_fuera_horario(self, fecha_hora_iso: str) -> float:
        try:
            limpia = fecha_hora_iso.replace("Z", "+00:00")
            dt = datetime.fromisoformat(limpia)
            hora = dt.hour + dt.minute / 60.0
        except ValueError:
            return 0.0
        if self.hora_inicio_laboral <= hora <= self.hora_fin_laboral:
            return 0.0
        dist_inicio = min(abs(hora - self.hora_inicio_laboral), 24.0 - abs(hora - self.hora_inicio_laboral))
        dist_fin = min(abs(hora - self.hora_fin_laboral), 24.0 - abs(hora - self.hora_fin_laboral))
        return min(dist_inicio, dist_fin)

    @staticmethod
    def _normalizar_matriz(matriz: list[list[float]]) -> list[list[float]]:
        if not matriz:
            return []
        n_cols = len(matriz[0])
        n_filas = len(matriz)
        medias = [sum(f[c] for f in matriz) / n_filas for c in range(n_cols)]
        desvs = [
            math.sqrt(sum((f[c] - medias[c]) ** 2 for f in matriz) / max(n_filas, 1))
            for c in range(n_cols)
        ]
        return [
            [(f[c] - medias[c]) / desvs[c] if desvs[c] > 1e-9 else 0.0 for c in range(n_cols)]
            for f in matriz
        ]

    def analizar_bitacora(
        self,
        conn: sqlite3.Connection | None = None,
        registros: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Ejecuta Isolation Forest sobre la bitácora y genera alertas para el Auditor."""
        filas = registros
        if filas is None:
            if conn is None:
                raise ErrorValidacionDominio("Proporcione una conexión o una lista de registros de bitácora")
            filas = [dict(r) for r in conn.execute("SELECT * FROM bitacora_auditoria ORDER BY id ASC;").fetchall()]

        if len(filas) < 4:
            return {"total_analizados": len(filas), "anomalias_detectadas": 0, "alertas": [], "scores": []}

        cancelaciones_por_usuario: Counter[str] = Counter(
            str(r.get("usuario", ""))
            for r in filas
            if "CANCEL" in str(r.get("accion", "")).upper()
        )

        features_crudos: list[list[float]] = []
        detalles_feat: list[dict[str, float]] = []
        for r in filas:
            fuera_hor = self._distancia_fuera_horario(str(r.get("fecha_hora", "")))
            accion_u = str(r.get("accion", "")).upper()
            es_ajuste = 1.0 if "AJUST" in accion_u else 0.0
            es_cancel = 1.0 if "CANCEL" in accion_u else 0.0
            cancels_usr = float(cancelaciones_por_usuario.get(str(r.get("usuario", "")), 0)) if es_cancel else 0.0
            monto = abs(float(r.get("monto") or 0.0))
            monto_log = math.log1p(monto)
            vec = [fuera_hor, es_ajuste, cancels_usr, monto_log, es_cancel]
            features_crudos.append(vec)
            detalles_feat.append(
                {
                    "fuera_horario_horas": round(fuera_hor, 2),
                    "es_ajuste": es_ajuste,
                    "cancelaciones_usuario": cancels_usr,
                    "monto": monto,
                }
            )

        features_norm = self._normalizar_matriz(features_crudos)
        bosque = IsolationForestPuro(
            n_estimators=self.n_estimators,
            max_samples=min(256, len(features_norm)),
            seed=self.seed,
        ).fit(features_norm)

        scores = [round(bosque.anomaly_score(vec), 4) for vec in features_norm]
        montos = [d["monto"] for d in detalles_feat]
        media_monto = sum(montos) / len(montos)
        std_monto = math.sqrt(sum((x - media_monto) ** 2 for x in montos) / max(len(montos), 1))

        alertas: list[AlertaIntegridad] = []
        for idx, (reg, score, feat) in enumerate(zip(filas, scores, detalles_feat)):
            if score >= self.umbral_anomalia:
                motivos: list[str] = []
                codigo = "ANOMALIA_BITACORA"
                if feat["fuera_horario_horas"] > 0 and feat["es_ajuste"] > 0:
                    motivos.append(f"Ajuste de inventario fuera de horario ({reg.get('fecha_hora')})")
                    codigo = "AJUSTE_FUERA_DE_HORARIO"
                elif feat["fuera_horario_horas"] > 0:
                    motivos.append(f"Operación fuera de horario laboral ({reg.get('fecha_hora')})")
                    codigo = "OPERACION_FUERA_DE_HORARIO"
                if feat["cancelaciones_usuario"] >= 3:
                    motivos.append(
                        f"Cancelaciones repetidas del usuario '{reg.get('usuario')}' ({int(feat['cancelaciones_usuario'])})"
                    )
                    codigo = "CANCELACIONES_REPETIDAS"
                if std_monto > 0 and feat["monto"] > media_monto + 2.5 * std_monto:
                    motivos.append(f"Monto atípico ${feat['monto']:,.2f} (media=${media_monto:,.2f})")
                    codigo = "MONTO_ATIPICO"
                if not motivos:
                    motivos.append(f"Patrón aislado detectado por Isolation Forest (score={score:.4f})")

                alerta = AlertaIntegridad(
                    agente="AgenteDetectorAnomalias",
                    severidad=SeveridadAlerta.ALTA if score >= 0.68 else SeveridadAlerta.MEDIA,
                    destinatario="Auditor",
                    codigo=codigo,
                    referencia=f"BITACORA-{reg.get('id', idx + 1)}",
                    mensaje="; ".join(motivos),
                    metadata={
                        "anomaly_score": score,
                        "usuario": reg.get("usuario"),
                        "accion": reg.get("accion"),
                        "modulo": reg.get("modulo"),
                        "fecha_hora": reg.get("fecha_hora"),
                        "monto": feat["monto"],
                    },
                )
                alertas.append(alerta)
                _guardar_alerta(conn, alerta)

        return {
            "total_analizados": len(filas),
            "anomalias_detectadas": len(alertas),
            "umbral_score": self.umbral_anomalia,
            "scores": scores,
            "alertas": alertas,
        }


# ============================================================================
# 6. AGENTE DE REABASTECIMIENTO
#    Algoritmo: Suavizamiento exponencial de Holt-Winters para pronóstico de demanda
#    Trazabilidad: RN-02
# ============================================================================
class ModeloHoltWinters:
    """Suavizamiento exponencial triple de Holt-Winters (aditivo y multiplicativo)."""

    def __init__(
        self,
        periodo_estacional: int = 4,
        alpha: float = 0.3,
        beta: float = 0.1,
        gamma: float = 0.2,
        tipo: str = "aditivo",
    ) -> None:
        if periodo_estacional < 2:
            raise ErrorValidacionDominio("El periodo estacional m debe ser >= 2")
        if tipo not in ("aditivo", "multiplicativo"):
            raise ErrorValidacionDominio("El tipo Holt-Winters debe ser 'aditivo' o 'multiplicativo'")
        self.m = periodo_estacional
        self.alpha = alpha
        self.beta = beta
        self.gamma = gamma
        self.tipo = tipo
        self.nivel: float = 0.0
        self.tendencia: float = 0.0
        self.estacionalidad: list[float] = []
        self.ajustados: list[float] = []
        self.rmse: float = 0.0
        self._usa_estacionalidad: bool = False

    def fit(self, serie: list[float]) -> "ModeloHoltWinters":
        """Ajusta componentes de nivel, tendencia y estacionalidad sobre la serie histórica."""
        if len(serie) < 2:
            raise ErrorValidacionDominio("Holt-Winters requiere al menos 2 observaciones históricas")

        y = [float(v) for v in serie]
        m = self.m
        self.ajustados = []

        if len(y) < 2 * m:
            # Fallback a Holt doble exponencial (nivel + tendencia) cuando no hay 2 ciclos completos
            self._usa_estacionalidad = False
            nivel = y[0]
            tendencia = y[1] - y[0]
            errores_sq: list[float] = []
            for t in range(len(y)):
                pred = nivel + tendencia if t > 0 else y[0]
                self.ajustados.append(max(0.0, pred))
                if t > 0:
                    errores_sq.append((y[t] - pred) ** 2)
                    nivel_ant = nivel
                    nivel = self.alpha * y[t] + (1.0 - self.alpha) * (nivel + tendencia)
                    tendencia = self.beta * (nivel - nivel_ant) + (1.0 - self.beta) * tendencia
            self.nivel = nivel
            self.tendencia = tendencia
            self.estacionalidad = [0.0] * m
            self.rmse = math.sqrt(sum(errores_sq) / max(len(errores_sq), 1))
            return self

        self._usa_estacionalidad = True
        media_ciclo_1 = sum(y[:m]) / m
        media_ciclo_2 = sum(y[m : 2 * m]) / m
        nivel = media_ciclo_1
        tendencia = (media_ciclo_2 - media_ciclo_1) / m

        if self.tipo == "multiplicativo" and media_ciclo_1 > 0:
            estac = [max(y[i] / media_ciclo_1, 1e-6) for i in range(m)]
        else:
            estac = [y[i] - media_ciclo_1 for i in range(m)]

        errores_sq = []
        for t in range(len(y)):
            s_prev = estac[t % m]
            if self.tipo == "multiplicativo":
                pred = (nivel + tendencia) * s_prev
            else:
                pred = nivel + tendencia + s_prev
            self.ajustados.append(max(0.0, pred))
            errores_sq.append((y[t] - pred) ** 2)

            nivel_ant = nivel
            if self.tipo == "multiplicativo":
                denom_s = s_prev if abs(s_prev) > 1e-9 else 1.0
                nivel = self.alpha * (y[t] / denom_s) + (1.0 - self.alpha) * (nivel + tendencia)
                tendencia = self.beta * (nivel - nivel_ant) + (1.0 - self.beta) * tendencia
                denom_n = nivel if abs(nivel) > 1e-9 else 1.0
                estac[t % m] = self.gamma * (y[t] / denom_n) + (1.0 - self.gamma) * s_prev
            else:
                nivel = self.alpha * (y[t] - s_prev) + (1.0 - self.alpha) * (nivel + tendencia)
                tendencia = self.beta * (nivel - nivel_ant) + (1.0 - self.beta) * tendencia
                estac[t % m] = self.gamma * (y[t] - nivel) + (1.0 - self.gamma) * s_prev

        self.nivel = nivel
        self.tendencia = tendencia
        # Reordenar índices estacionales alineados al próximo paso t = len(y)
        offset = len(y) % m
        self.estacionalidad = [estac[(offset + i) % m] for i in range(m)]
        self.rmse = math.sqrt(sum(errores_sq) / max(len(errores_sq), 1))
        return self

    def pronosticar(self, horizonte: int) -> list[float]:
        """Pronostica los siguientes `horizonte` periodos futuros."""
        validar_h = int(horizonte)
        if validar_h <= 0:
            raise ErrorValidacionDominio("El horizonte de pronóstico debe ser mayor a cero")
        resultados: list[float] = []
        for h in range(1, validar_h + 1):
            if self._usa_estacionalidad:
                s_h = self.estacionalidad[(h - 1) % self.m]
                val = (self.nivel + h * self.tendencia) * s_h if self.tipo == "multiplicativo" else (
                    self.nivel + h * self.tendencia + s_h
                )
            else:
                val = self.nivel + h * self.tendencia
            resultados.append(round(max(0.0, val), 2))
        return resultados


class AgenteReabastecimiento:
    """Pronostica demanda con Holt-Winters y sugiere órdenes de compra preventivas (RN-02)."""

    def __init__(self, factor_seguridad_z: float = 1.65) -> None:
        self.factor_seguridad_z = factor_seguridad_z

    @staticmethod
    def ajustar_mejor_holt_winters(
        serie: list[float], periodo_estacional: int = 4, tipo: str = "aditivo"
    ) -> ModeloHoltWinters:
        """Selecciona parámetros (alpha, beta, gamma) que minimizan el RMSE histórico."""
        mejor_modelo: ModeloHoltWinters | None = None
        mejor_rmse = float("inf")
        for alpha in (0.2, 0.4, 0.6):
            for beta in (0.05, 0.2, 0.4):
                for gamma in (0.1, 0.3, 0.5):
                    modelo = ModeloHoltWinters(
                        periodo_estacional=periodo_estacional,
                        alpha=alpha,
                        beta=beta,
                        gamma=gamma,
                        tipo=tipo,
                    ).fit(serie)
                    if modelo.rmse < mejor_rmse:
                        mejor_rmse = modelo.rmse
                        mejor_modelo = modelo
        assert mejor_modelo is not None
        return mejor_modelo

    def evaluar_producto(
        self,
        producto_id: int,
        sku: str,
        existencia_fisica: int,
        existencia_apartada: int,
        serie_demanda: list[float],
        horizonte_periodos: int = 3,
        periodo_estacional: int = 4,
        stock_minimo: int = 0,
        tipo_estacionalidad: str = "aditivo",
        conn: sqlite3.Connection | None = None,
    ) -> SugerenciaOrdenCompra | None:
        """Pronostica demanda futura y genera orden de compra sugerida si el stock disponible es insuficiente."""
        disponible = existencia_fisica - existencia_apartada
        modelo = self.ajustar_mejor_holt_winters(serie_demanda, periodo_estacional, tipo=tipo_estacionalidad)
        pronostico = modelo.pronosticar(horizonte_periodos)
        demanda_esperada = round(sum(pronostico), 2)
        stock_seguridad = max(
            stock_minimo,
            math.ceil(self.factor_seguridad_z * modelo.rmse * math.sqrt(horizonte_periodos)),
        )
        punto_reorden = demanda_esperada + stock_seguridad

        if disponible <= punto_reorden:
            cantidad_sugerida = max(1, math.ceil(punto_reorden - disponible))
            sugerencia = SugerenciaOrdenCompra(
                producto_id=producto_id,
                sku=sku,
                existencia_disponible=disponible,
                demanda_pronosticada=demanda_esperada,
                stock_seguridad=stock_seguridad,
                cantidad_sugerida=cantidad_sugerida,
                pronostico_por_periodo=pronostico,
                motivo=(
                    f"RN-02 Reabastecimiento preventivo: existencia disponible ({disponible}) <= "
                    f"punto de reorden Holt-Winters ({punto_reorden:.2f}; demanda={demanda_esperada:.2f} + "
                    f"seguridad={stock_seguridad})."
                ),
            )
            _guardar_alerta(
                conn,
                AlertaIntegridad(
                    agente="AgenteReabastecimiento",
                    severidad=SeveridadAlerta.MEDIA,
                    destinatario="Compras",
                    codigo="SUGERENCIA_ORDEN_COMPRA",
                    referencia=sku,
                    mensaje=sugerencia.motivo,
                    metadata={
                        "producto_id": producto_id,
                        "cantidad_sugerida": cantidad_sugerida,
                        "pronostico": pronostico,
                        "rmse": round(modelo.rmse, 4),
                    },
                ),
            )
            return sugerencia
        return None


# ============================================================================
# 7. AGENTE DE RIESGO DE CRÉDITO
#    Algoritmo: Árbol de decisión C4.5 (Quinlan: Gain Ratio + poda pesimista)
#    Trazabilidad: RN-05
# ============================================================================
@dataclass
class _NodoC45:
    es_hoja: bool
    clase: str | None = None
    atributo: str | None = None
    es_continuo: bool = True
    umbral: float | None = None
    hijo_izq: "_NodoC45 | None" = None
    hijo_der: "_NodoC45 | None" = None
    hijos_cat: dict[Any, "_NodoC45"] | None = None
    n_muestras: int = 0
    errores_entrenamiento: int = 0
    gain_ratio: float = 0.0


class ArbolDecisionC45:
    """Implementación fiel del algoritmo C4.5 de Quinlan (Entropía, Gain Ratio y poda pesimista)."""

    def __init__(
        self,
        max_profundidad: int = 6,
        min_muestras_division: int = 2,
        factor_confianza_poda: float = 0.25,
    ) -> None:
        self.max_profundidad = max_profundidad
        self.min_muestras_division = min_muestras_division
        self.factor_confianza_poda = factor_confianza_poda
        self.raiz: _NodoC45 | None = None

    @staticmethod
    def entropia(etiquetas: list[str]) -> float:
        """Entropía de Shannon H(S) = -sum(p_i * log2(p_i))."""
        total = len(etiquetas)
        if total == 0:
            return 0.0
        conteos = Counter(etiquetas)
        return -sum((c / total) * math.log2(c / total) for c in conteos.values() if c > 0)

    @staticmethod
    def _split_info(tamanos: list[int], total: int) -> float:
        if total == 0:
            return 0.0
        return -sum((t / total) * math.log2(t / total) for t in tamanos if t > 0)

    @staticmethod
    def _error_pesimista_c45(errores: int, n: int, z: float = 0.6925) -> float:
        """Cota superior de confianza binomial usada en la poda pesimista de C4.5 (CF=0.25 -> z~0.6925)."""
        if n <= 0:
            return 0.0
        f = errores / n
        z2 = z * z
        numerador = f + z2 / (2.0 * n) + z * math.sqrt(f / n - (f * f) / n + z2 / (4.0 * n * n))
        denominador = 1.0 + z2 / n
        return (numerador / denominador) * n

    def _mejor_division(
        self, datos: list[dict[str, Any]], etiquetas: list[str], atributos: list[str]
    ) -> tuple[str | None, float | None, float, bool]:
        h_total = self.entropia(etiquetas)
        n = len(etiquetas)
        candidatos: list[tuple[str, float | None, float, float, bool]] = []

        for attr in atributos:
            valores = [d[attr] for d in datos]
            es_num = all(isinstance(v, (int, float)) for v in valores)
            if es_num:
                pares = sorted(zip(valores, etiquetas), key=lambda x: x[0])
                mejor_attr_gain = -1.0
                mejor_attr_gr = -1.0
                mejor_umbral: float | None = None
                for i in range(n - 1):
                    if pares[i][0] == pares[i + 1][0]:
                        continue
                    if pares[i][1] == pares[i + 1][1]:
                        continue
                    umbral = (float(pares[i][0]) + float(pares[i + 1][0])) / 2.0
                    izq_y = [y for v, y in pares if v <= umbral]
                    der_y = [y for v, y in pares if v > umbral]
                    if not izq_y or not der_y:
                        continue
                    h_cond = (len(izq_y) / n) * self.entropia(izq_y) + (len(der_y) / n) * self.entropia(der_y)
                    gain = h_total - h_cond
                    si = self._split_info([len(izq_y), len(der_y)], n)
                    if si > 1e-12 and gain > mejor_attr_gain:
                        mejor_attr_gain = gain
                        mejor_attr_gr = gain / si
                        mejor_umbral = umbral
                if mejor_umbral is not None:
                    candidatos.append((attr, mejor_umbral, mejor_attr_gain, mejor_attr_gr, True))
            else:
                grupos: dict[Any, list[str]] = {}
                for v, y in zip(valores, etiquetas):
                    grupos.setdefault(v, []).append(y)
                if len(grupos) <= 1:
                    continue
                h_cond = sum((len(ys) / n) * self.entropia(ys) for ys in grupos.values())
                gain = h_total - h_cond
                si = self._split_info([len(ys) for ys in grupos.values()], n)
                if si > 1e-12:
                    candidatos.append((attr, None, gain, gain / si, False))

        if not candidatos:
            return None, None, 0.0, True

        # Filtro clásico de Quinlan: solo compiten en Gain Ratio los atributos con ganancia >= media
        ganancia_media = sum(c[2] for c in candidatos) / len(candidatos)
        filtrados = [c for c in candidatos if c[2] >= ganancia_media - 1e-12] or candidatos
        mejor = max(filtrados, key=lambda c: (c[3], c[2]))
        if mejor[2] <= 1e-12:
            return None, None, 0.0, True
        return mejor[0], mejor[1], mejor[3], mejor[4]

    def _construir(
        self, datos: list[dict[str, Any]], etiquetas: list[str], atributos: list[str], profundidad: int
    ) -> _NodoC45:
        conteos = Counter(etiquetas)
        clase_mayoritaria, freq_max = conteos.most_common(1)[0]
        n = len(etiquetas)
        errores = n - freq_max

        if len(conteos) == 1 or profundidad >= self.max_profundidad or n < self.min_muestras_division:
            return _NodoC45(es_hoja=True, clase=clase_mayoritaria, n_muestras=n, errores_entrenamiento=errores)

        attr, umbral, gain_ratio, es_continuo = self._mejor_division(datos, etiquetas, atributos)
        if attr is None:
            return _NodoC45(es_hoja=True, clase=clase_mayoritaria, n_muestras=n, errores_entrenamiento=errores)

        if es_continuo and umbral is not None:
            izq_d, izq_y, der_d, der_y = [], [], [], []
            for d, y in zip(datos, etiquetas):
                if float(d[attr]) <= umbral:
                    izq_d.append(d)
                    izq_y.append(y)
                else:
                    der_d.append(d)
                    der_y.append(y)
            if not izq_d or not der_d:
                return _NodoC45(es_hoja=True, clase=clase_mayoritaria, n_muestras=n, errores_entrenamiento=errores)

            nodo = _NodoC45(
                es_hoja=False,
                clase=clase_mayoritaria,
                atributo=attr,
                es_continuo=True,
                umbral=umbral,
                hijo_izq=self._construir(izq_d, izq_y, atributos, profundidad + 1),
                hijo_der=self._construir(der_d, der_y, atributos, profundidad + 1),
                n_muestras=n,
                errores_entrenamiento=errores,
                gain_ratio=gain_ratio,
            )
            return self._podar(nodo)

        # Atributo categórico
        atributos_rest = [a for a in atributos if a != attr]
        hijos: dict[Any, _NodoC45] = {}
        grupos: dict[Any, tuple[list[dict[str, Any]], list[str]]] = {}
        for d, y in zip(datos, etiquetas):
            grupos.setdefault(d[attr], ([], []))
            grupos[d[attr]][0].append(d)
            grupos[d[attr]][1].append(y)
        for val, (gd, gy) in grupos.items():
            hijos[val] = self._construir(gd, gy, atributos_rest, profundidad + 1)

        nodo = _NodoC45(
            es_hoja=False,
            clase=clase_mayoritaria,
            atributo=attr,
            es_continuo=False,
            hijos_cat=hijos,
            n_muestras=n,
            errores_entrenamiento=errores,
            gain_ratio=gain_ratio,
        )
        return self._podar(nodo)

    def _error_esperado_subarbol(self, nodo: _NodoC45) -> float:
        if nodo.es_hoja:
            return self._error_pesimista_c45(nodo.errores_entrenamiento, nodo.n_muestras)
        if nodo.es_continuo and nodo.hijo_izq is not None and nodo.hijo_der is not None:
            return self._error_esperado_subarbol(nodo.hijo_izq) + self._error_esperado_subarbol(nodo.hijo_der)
        if nodo.hijos_cat:
            return sum(self._error_esperado_subarbol(h) for h in nodo.hijos_cat.values())
        return self._error_pesimista_c45(nodo.errores_entrenamiento, nodo.n_muestras)

    def _podar(self, nodo: _NodoC45) -> _NodoC45:
        error_hoja = self._error_pesimista_c45(nodo.errores_entrenamiento, nodo.n_muestras)
        error_subarbol = self._error_esperado_subarbol(nodo)
        if error_hoja <= error_subarbol:
            return _NodoC45(
                es_hoja=True,
                clase=nodo.clase,
                n_muestras=nodo.n_muestras,
                errores_entrenamiento=nodo.errores_entrenamiento,
            )
        return nodo

    def fit(self, datos: list[dict[str, Any]], etiquetas: list[str]) -> "ArbolDecisionC45":
        """Entrena y poda el árbol C4.5."""
        if not datos or len(datos) != len(etiquetas):
            raise ErrorValidacionDominio("Conjunto de entrenamiento C4.5 inválido")
        atributos = list(datos[0].keys())
        self.raiz = self._construir(datos, etiquetas, atributos, 0)
        return self

    def predecir_con_ruta(self, muestra: dict[str, Any]) -> tuple[str, list[str]]:
        """Clasifica una muestra devolviendo la clase predicha y la ruta de reglas aplicadas."""
        if self.raiz is None:
            raise ErrorValidacionDominio("El árbol C4.5 no ha sido entrenado")
        nodo = self.raiz
        ruta: list[str] = []
        while not nodo.es_hoja:
            assert nodo.atributo is not None
            val = muestra[nodo.atributo]
            if nodo.es_continuo and nodo.umbral is not None:
                if float(val) <= nodo.umbral:
                    ruta.append(f"{nodo.atributo} ({val:.3f}) <= {nodo.umbral:.3f} [GR={nodo.gain_ratio:.3f}]")
                    assert nodo.hijo_izq is not None
                    nodo = nodo.hijo_izq
                else:
                    ruta.append(f"{nodo.atributo} ({val:.3f}) > {nodo.umbral:.3f} [GR={nodo.gain_ratio:.3f}]")
                    assert nodo.hijo_der is not None
                    nodo = nodo.hijo_der
            elif nodo.hijos_cat and val in nodo.hijos_cat:
                ruta.append(f"{nodo.atributo} == {val!r}")
                nodo = nodo.hijos_cat[val]
            else:
                break
        assert nodo.clase is not None
        return nodo.clase, ruta


class AgenteRiesgoCredito:
    """Clasifica riesgo crediticio (BAJO/MEDIO/ALTO) mediante Árbol C4.5 (RN-05)."""

    def __init__(self, datos_entrenamiento: list[tuple[dict[str, float], str]] | None = None) -> None:
        self.arbol = ArbolDecisionC45(max_profundidad=5, min_muestras_division=2)
        dataset = datos_entrenamiento or self._dataset_base_credito()
        self.entrenar(dataset)

    @staticmethod
    def _dataset_base_credito() -> list[tuple[dict[str, float], str]]:
        """Dataset histórico representativo de cartera de clientes ERP para entrenar C4.5."""
        return [
            # Riesgo BAJO: buen historial, sin saldo vencido, uso moderado de línea
            ({"historial_pagos": 0.98, "ratio_saldo_vencido": 0.00, "uso_linea_credito": 0.30, "dias_mora_max": 0}, "BAJO"),
            ({"historial_pagos": 0.95, "ratio_saldo_vencido": 0.00, "uso_linea_credito": 0.45, "dias_mora_max": 2}, "BAJO"),
            ({"historial_pagos": 0.92, "ratio_saldo_vencido": 0.01, "uso_linea_credito": 0.55, "dias_mora_max": 5}, "BAJO"),
            ({"historial_pagos": 0.96, "ratio_saldo_vencido": 0.00, "uso_linea_credito": 0.65, "dias_mora_max": 3}, "BAJO"),
            ({"historial_pagos": 0.90, "ratio_saldo_vencido": 0.02, "uso_linea_credito": 0.50, "dias_mora_max": 4}, "BAJO"),
            ({"historial_pagos": 0.94, "ratio_saldo_vencido": 0.00, "uso_linea_credito": 0.20, "dias_mora_max": 0}, "BAJO"),
            ({"historial_pagos": 0.88, "ratio_saldo_vencido": 0.03, "uso_linea_credito": 0.60, "dias_mora_max": 7}, "BAJO"),
            # Riesgo MEDIO: uso alto de línea o atrasos moderados
            ({"historial_pagos": 0.82, "ratio_saldo_vencido": 0.08, "uso_linea_credito": 0.80, "dias_mora_max": 18}, "MEDIO"),
            ({"historial_pagos": 0.78, "ratio_saldo_vencido": 0.10, "uso_linea_credito": 0.85, "dias_mora_max": 22}, "MEDIO"),
            ({"historial_pagos": 0.85, "ratio_saldo_vencido": 0.06, "uso_linea_credito": 0.90, "dias_mora_max": 15}, "MEDIO"),
            ({"historial_pagos": 0.75, "ratio_saldo_vencido": 0.12, "uso_linea_credito": 0.78, "dias_mora_max": 25}, "MEDIO"),
            ({"historial_pagos": 0.80, "ratio_saldo_vencido": 0.09, "uso_linea_credito": 0.88, "dias_mora_max": 20}, "MEDIO"),
            ({"historial_pagos": 0.83, "ratio_saldo_vencido": 0.07, "uso_linea_credito": 0.82, "dias_mora_max": 16}, "MEDIO"),
            ({"historial_pagos": 0.76, "ratio_saldo_vencido": 0.14, "uso_linea_credito": 0.75, "dias_mora_max": 28}, "MEDIO"),
            # Riesgo ALTO: mal historial, cartera vencida elevada o sobregiro de línea
            ({"historial_pagos": 0.50, "ratio_saldo_vencido": 0.35, "uso_linea_credito": 1.15, "dias_mora_max": 60}, "ALTO"),
            ({"historial_pagos": 0.60, "ratio_saldo_vencido": 0.25, "uso_linea_credito": 1.05, "dias_mora_max": 45}, "ALTO"),
            ({"historial_pagos": 0.45, "ratio_saldo_vencido": 0.40, "uso_linea_credito": 0.95, "dias_mora_max": 75}, "ALTO"),
            ({"historial_pagos": 0.55, "ratio_saldo_vencido": 0.30, "uso_linea_credito": 1.20, "dias_mora_max": 50}, "ALTO"),
            ({"historial_pagos": 0.65, "ratio_saldo_vencido": 0.22, "uso_linea_credito": 1.08, "dias_mora_max": 40}, "ALTO"),
            ({"historial_pagos": 0.40, "ratio_saldo_vencido": 0.50, "uso_linea_credito": 1.30, "dias_mora_max": 90}, "ALTO"),
            ({"historial_pagos": 0.58, "ratio_saldo_vencido": 0.28, "uso_linea_credito": 0.98, "dias_mora_max": 55}, "ALTO"),
        ]

    def entrenar(self, dataset: list[tuple[dict[str, float], str]]) -> None:
        datos = [x[0] for x in dataset]
        etiquetas = [x[1] for x in dataset]
        self.arbol.fit(datos, etiquetas)

    def evaluar_cliente(
        self,
        cliente_id: int,
        historial_pagos: float,
        saldo_vencido: float,
        saldo_pendiente: float,
        nuevo_pedido: float,
        limite_credito: float,
        dias_mora_max: int = 0,
        autorizado_credito_cobranza: bool = False,
        conn: sqlite3.Connection | None = None,
    ) -> ResultadoRiesgoCredito:
        """Clasifica al cliente en BAJO/MEDIO/ALTO y determina si bloquea o escala (RN-05)."""
        denom = max(float(limite_credito), 1.0)
        exposicion = float(saldo_pendiente) + float(nuevo_pedido)
        muestra = {
            "historial_pagos": float(historial_pagos),
            "ratio_saldo_vencido": float(saldo_vencido) / denom,
            "uso_linea_credito": exposicion / denom,
            "dias_mora_max": float(dias_mora_max),
        }
        clase_pred, ruta = self.arbol.predecir_con_ruta(muestra)
        excede_limite = exposicion > float(limite_credito)
        if excede_limite:
            nivel = NivelRiesgoCredito.ALTO
            ruta.append(f"RN-05_LIMITE: exposicion ({exposicion:.2f}) > limite ({limite_credito:.2f})")
        else:
            nivel = NivelRiesgoCredito(clase_pred)

        if nivel == NivelRiesgoCredito.ALTO:
            if autorizado_credito_cobranza:
                decision = "APROBAR"
                requiere_auth = False
                motivo = "Riesgo ALTO aprobado explícitamente por Crédito y Cobranza (RN-05)."
            else:
                decision = "BLOQUEAR" if excede_limite else "ESCALAR_AUTORIZACION"
                requiere_auth = True
                motivo = (
                    f"Cliente #{cliente_id} clasificado en riesgo ALTO por C4.5; "
                    f"requiere autorización de Crédito y Cobranza."
                )
                _guardar_alerta(
                    conn,
                    AlertaIntegridad(
                        agente="AgenteRiesgoCredito",
                        severidad=SeveridadAlerta.ALTA,
                        destinatario="Crédito y Cobranza",
                        codigo="RIESGO_CREDITO_ALTO",
                        referencia=f"CLIENTE-{cliente_id}",
                        mensaje=motivo,
                        metadata={"muestra": muestra, "ruta_c45": ruta},
                    ),
                )
        elif nivel == NivelRiesgoCredito.MEDIO:
            decision = "APROBAR"
            requiere_auth = False
            motivo = f"Cliente #{cliente_id} en riesgo MEDIO dentro de límite; monitoreo preventivo activo."
        else:
            decision = "APROBAR"
            requiere_auth = False
            motivo = f"Cliente #{cliente_id} en riesgo BAJO; venta autorizada."

        return ResultadoRiesgoCredito(
            cliente_id=cliente_id,
            nivel_riesgo=nivel,
            decision=decision,
            requiere_autorizacion=requiere_auth,
            ruta_decision=ruta,
            motivo=motivo,
        )


# ============================================================================
# 8. AGENTE CONCILIADOR
#    Algoritmo: Comparación de sumas de verificación (SHA-256) por lote +
#               reglas de conciliación nocturna
#    Trazabilidad: Integridad de los datos (conciliación nocturna)
# ============================================================================
class AgenteConciliador:
    """Ejecuta conciliación nocturna entre movimientos y saldos acumulados con SHA-256."""

    @staticmethod
    def calcular_hash_lote_sha256(registros: list[dict[str, Any]]) -> str:
        """Calcula hash SHA-256 determinista sobre un lote canonizado de registros."""
        canonico = json.dumps(registros, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)
        return hashlib.sha256(canonico.encode("utf-8")).hexdigest()

    def conciliar_nocturno(
        self,
        conn: sqlite3.Connection,
        fecha_corte: str,
        hashes_esperados: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Compara sumas de movimientos y hashes SHA-256 contra saldos acumulados en los 4 dominios."""
        esperados = hashes_esperados or {}
        resultados: list[ResultadoConciliacionLote] = []
        alertas: list[AlertaIntegridad] = []

        # 1. Lote INVENTARIO: existencias acumuladas vs suma de movimientos del kárdex
        filas_inv = conn.execute(
            """
            SELECT p.id, p.sku, p.existencia_fisica,
                   COALESCE((SELECT SUM(m.cantidad_delta) FROM movimientos_inventario m
                             WHERE m.producto_id = p.id AND m.fecha <= ?), 0) AS suma_movimientos
            FROM productos p
            ORDER BY p.id ASC;
            """,
            (fecha_corte,),
        ).fetchall()
        mov_inv_payload = [{"id": r["id"], "sku": r["sku"], "valor": int(r["suma_movimientos"])} for r in filas_inv]
        sal_inv_payload = [{"id": r["id"], "sku": r["sku"], "valor": int(r["existencia_fisica"])} for r in filas_inv]
        resultados.append(
            self._evaluar_lote(
                conn,
                lote_id=f"LOTE-{fecha_corte}-INVENTARIO",
                fecha_corte=fecha_corte,
                dominio="INVENTARIO",
                payload_mov=mov_inv_payload,
                payload_sal=sal_inv_payload,
                total_mov=Decimal(sum(x["valor"] for x in mov_inv_payload)),
                total_sal=Decimal(sum(x["valor"] for x in sal_inv_payload)),
                hash_esperado_externo=esperados.get("INVENTARIO"),
                alertas=alertas,
            )
        )

        # 2. Lote CLIENTES: saldo pendiente acumulado vs suma de CxC pendientes
        filas_cli = conn.execute(
            """
            SELECT c.id, c.codigo, c.saldo_pendiente,
                   COALESCE((SELECT SUM(cxc.saldo_pendiente_origen * cxc.tipo_cambio_origen)
                             FROM cuentas_por_cobrar cxc
                             WHERE cxc.cliente_id = c.id AND cxc.estatus = 'PENDIENTE'
                               AND cxc.fecha_emision <= ?), 0.0) AS suma_cxc
            FROM clientes c
            ORDER BY c.id ASC;
            """,
            (fecha_corte,),
        ).fetchall()
        mov_cli_payload = [{"id": r["id"], "codigo": r["codigo"], "valor": f"{a_decimal(r['suma_cxc']):.2f}"} for r in filas_cli]
        sal_cli_payload = [{"id": r["id"], "codigo": r["codigo"], "valor": f"{a_decimal(r['saldo_pendiente']):.2f}"} for r in filas_cli]
        resultados.append(
            self._evaluar_lote(
                conn,
                lote_id=f"LOTE-{fecha_corte}-CLIENTES",
                fecha_corte=fecha_corte,
                dominio="CLIENTES",
                payload_mov=mov_cli_payload,
                payload_sal=sal_cli_payload,
                total_mov=sum((a_decimal(r["suma_cxc"]) for r in filas_cli), Decimal("0.00")),
                total_sal=sum((a_decimal(r["saldo_pendiente"]) for r in filas_cli), Decimal("0.00")),
                hash_esperado_externo=esperados.get("CLIENTES"),
                alertas=alertas,
            )
        )

        # 3. Lote PROVEEDORES: recepciones activas vs CxP vinculadas
        filas_prov = conn.execute(
            """
            SELECT pr.id, pr.codigo,
                   COALESCE((SELECT SUM(rc.total * rc.tipo_cambio)
                             FROM recepciones_compra rc
                             WHERE rc.proveedor_id = pr.id AND rc.estatus = 'CONFIRMADA'
                               AND rc.fecha <= ?), 0.0) AS total_recepciones,
                   COALESCE((SELECT SUM(cxp.monto_mxn)
                             FROM cuentas_por_pagar cxp
                             WHERE cxp.proveedor_id = pr.id AND cxp.estatus <> 'CANCELADA'
                               AND cxp.fecha_emision <= ?), 0.0) AS total_cxp
            FROM proveedores pr
            ORDER BY pr.id ASC;
            """,
            (fecha_corte, fecha_corte),
        ).fetchall()
        mov_prov_payload = [{"id": r["id"], "codigo": r["codigo"], "valor": f"{a_decimal(r['total_recepciones']):.2f}"} for r in filas_prov]
        sal_prov_payload = [{"id": r["id"], "codigo": r["codigo"], "valor": f"{a_decimal(r['total_cxp']):.2f}"} for r in filas_prov]
        resultados.append(
            self._evaluar_lote(
                conn,
                lote_id=f"LOTE-{fecha_corte}-PROVEEDORES",
                fecha_corte=fecha_corte,
                dominio="PROVEEDORES",
                payload_mov=mov_prov_payload,
                payload_sal=sal_prov_payload,
                total_mov=sum((a_decimal(r["total_recepciones"]) for r in filas_prov), Decimal("0.00")),
                total_sal=sum((a_decimal(r["total_cxp"]) for r in filas_prov), Decimal("0.00")),
                hash_esperado_externo=esperados.get("PROVEEDORES"),
                alertas=alertas,
            )
        )

        # 4. Lote CONTABILIDAD: partidas de cargos vs abonos y encabezados de póliza
        filas_cont = conn.execute(
            """
            SELECT pc.id, pc.folio,
                   COALESCE((SELECT SUM(pp.cargo) FROM poliza_partidas pp WHERE pp.poliza_id = pc.id), 0.0) AS sum_cargos,
                   COALESCE((SELECT SUM(pp.abono) FROM poliza_partidas pp WHERE pp.poliza_id = pc.id), 0.0) AS sum_abonos
            FROM polizas_contables pc
            WHERE pc.fecha <= ?
            ORDER BY pc.id ASC;
            """,
            (fecha_corte,),
        ).fetchall()
        mov_cont_payload = [{"id": r["id"], "folio": r["folio"], "valor": f"{a_decimal(r['sum_cargos']):.2f}"} for r in filas_cont]
        sal_cont_payload = [{"id": r["id"], "folio": r["folio"], "valor": f"{a_decimal(r['sum_abonos']):.2f}"} for r in filas_cont]
        resultados.append(
            self._evaluar_lote(
                conn,
                lote_id=f"LOTE-{fecha_corte}-CONTABILIDAD",
                fecha_corte=fecha_corte,
                dominio="CONTABILIDAD",
                payload_mov=mov_cont_payload,
                payload_sal=sal_cont_payload,
                total_mov=sum((a_decimal(r["sum_cargos"]) for r in filas_cont), Decimal("0.00")),
                total_sal=sum((a_decimal(r["sum_abonos"]) for r in filas_cont), Decimal("0.00")),
                hash_esperado_externo=esperados.get("CONTABILIDAD"),
                alertas=alertas,
            )
        )

        conciliado_global = all(r.conciliado for r in resultados)
        return {
            "fecha_corte": fecha_corte,
            "conciliado_global": conciliado_global,
            "lotes": resultados,
            "lotes_con_discrepancia": [r.lote_id for r in resultados if not r.conciliado],
            "alertas": alertas,
        }

    def _evaluar_lote(
        self,
        conn: sqlite3.Connection,
        lote_id: str,
        fecha_corte: str,
        dominio: str,
        payload_mov: list[dict[str, Any]],
        payload_sal: list[dict[str, Any]],
        total_mov: Decimal,
        total_sal: Decimal,
        hash_esperado_externo: str | None,
        alertas: list[AlertaIntegridad],
    ) -> ResultadoConciliacionLote:
        hash_mov = self.calcular_hash_lote_sha256(payload_mov)
        hash_sal = self.calcular_hash_lote_sha256(payload_sal)
        discrepancias: list[str] = []

        if hash_mov != hash_sal or total_mov != total_sal:
            for m_item, s_item in zip(payload_mov, payload_sal):
                if m_item != s_item:
                    discrepancias.append(
                        f"Registro id={m_item.get('id')}: movimientos={m_item.get('valor')} vs saldo={s_item.get('valor')}"
                    )
            if not discrepancias:
                discrepancias.append(
                    f"Hash SHA-256 distinto (mov={hash_mov[:12]}... vs saldos={hash_sal[:12]}...)"
                )

        if hash_esperado_externo is not None and hash_mov != hash_esperado_externo:
            discrepancias.append(
                f"Checksum externo no coincide: calculado={hash_mov[:16]}... esperado={hash_esperado_externo[:16]}..."
            )

        conciliado = len(discrepancias) == 0
        en_tx = conn.in_transaction
        if not en_tx:
            conn.execute("BEGIN IMMEDIATE;")
        try:
            conn.execute(
                """
                INSERT INTO lotes_conciliacion (
                    lote_id, fecha_corte, dominio, hash_movimientos_sha256,
                    hash_saldos_sha256, total_movimientos, total_saldos, conciliado
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(lote_id) DO UPDATE SET
                    hash_movimientos_sha256 = excluded.hash_movimientos_sha256,
                    hash_saldos_sha256 = excluded.hash_saldos_sha256,
                    total_movimientos = excluded.total_movimientos,
                    total_saldos = excluded.total_saldos,
                    conciliado = excluded.conciliado;
                """,
                (
                    lote_id,
                    fecha_corte,
                    dominio,
                    hash_mov,
                    hash_sal,
                    float(total_mov),
                    float(total_sal),
                    1 if conciliado else 0,
                ),
            )
            if not en_tx:
                conn.execute("COMMIT;")
        except BaseException:
            if not en_tx and conn.in_transaction:
                conn.execute("ROLLBACK;")
            raise

        if not conciliado:
            alerta = AlertaIntegridad(
                agente="AgenteConciliador",
                severidad=SeveridadAlerta.CRITICA,
                destinatario="Sistemas",
                codigo=f"DISCREPANCIA_CONCILIACION_{dominio}",
                referencia=lote_id,
                mensaje=f"Discrepancia detectada en lote {lote_id}: " + " | ".join(discrepancias),
                metadata={
                    "hash_movimientos_sha256": hash_mov,
                    "hash_saldos_sha256": hash_sal,
                    "total_movimientos": str(total_mov),
                    "total_saldos": str(total_sal),
                    "discrepancias": discrepancias,
                },
            )
            alertas.append(alerta)
            _guardar_alerta(conn, alerta)

        return ResultadoConciliacionLote(
            lote_id=lote_id,
            fecha_corte=fecha_corte,
            dominio=dominio,
            conciliado=conciliado,
            hash_movimientos_sha256=hash_mov,
            hash_saldos_sha256=hash_sal,
            total_movimientos=total_mov,
            total_saldos=total_sal,
            discrepancias=discrepancias,
        )

    def conciliar_esquema_comercial_sqlite(self, conn: sqlite3.Connection) -> dict[str, Any]:
        """Puente de compatibilidad solo-lectura con `sql/comercial_schema_sqlite.sql` (`commercial_*`)."""
        filas = conn.execute(
            """
            SELECT p.id, p.sku, p.stock,
                   COALESCE(SUM(m.quantity_delta), 0) AS calculado
            FROM commercial_products p
            LEFT JOIN commercial_movements m ON m.product_id = p.id
            GROUP BY p.id, p.sku, p.stock
            ORDER BY p.id ASC;
            """
        ).fetchall()
        lote_mov = [{"id": r[0], "sku": r[1], "valor": int(r[3])} for r in filas]
        lote_stock = [{"id": r[0], "sku": r[1], "valor": int(r[2])} for r in filas]
        hash_mov = self.calcular_hash_lote_sha256(lote_mov)
        hash_stock = self.calcular_hash_lote_sha256(lote_stock)
        discrepancias = [
            f"{r[1]}: stock={r[2]} vs movimientos={r[3]}"
            for r in filas
            if int(r[2]) != int(r[3])
        ]
        return {
            "integridad_ok": hash_mov == hash_stock and not discrepancias,
            "hash_movimientos_sha256": hash_mov,
            "hash_stock_sha256": hash_stock,
            "productos_revisados": len(filas),
            "discrepancias": discrepancias,
        }
