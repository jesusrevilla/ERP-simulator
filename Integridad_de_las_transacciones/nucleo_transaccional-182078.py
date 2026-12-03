"""Núcleo transaccional ACID del Simulador ERP.

Implementa:
    - UnitOfWork (RF-01, TU-01, TU-02, TF-01): transacciones atómicas multi-tabla.
    - BitacoraInmutable (RF-03): registro de auditoría append-only con hash encadenado.
    - StockService (RF-02, RN-02, TU-04, TF-02): bloqueo optimista/pesimista y existencias.
    - CancelacionInversaService (RF-05): cancelación por documento inverso (sin borrado físico).
    - TipoCambioService (RN-04): tipo de cambio FIX Banxico y utilidad/pérdida cambiaria.
    - CreditoService (RN-05): control de límite de crédito y escalamiento a Crédito y Cobranza.

Autoría: 182078
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import time
from contextlib import closing
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable

from importlib.util import spec_from_file_location, module_from_spec

# Carga del módulo hermano con sufijo -182078 sin depender de nombres con guion en import
_MOD_MODELOS_PATH = Path(__file__).resolve().parent / "modelos_excepciones-182078.py"
_SPEC = spec_from_file_location("erp_integridad_modelos_excepciones_182078", _MOD_MODELOS_PATH)
assert _SPEC is not None and _SPEC.loader is not None
import sys
if "erp_integridad_modelos_excepciones_182078" in sys.modules:
    _modelos = sys.modules["erp_integridad_modelos_excepciones_182078"]
else:
    _modelos = module_from_spec(_SPEC)
    sys.modules["erp_integridad_modelos_excepciones_182078"] = _modelos
    _SPEC.loader.exec_module(_modelos)

SCHEMA_SQLITE_PATH: Path = _modelos.SCHEMA_SQLITE_PATH
NivelAislamiento = _modelos.NivelAislamiento
PartidaPoliza = _modelos.PartidaPoliza
PolizaContable = _modelos.PolizaContable
RecepcionCompra = _modelos.RecepcionCompra
ResultadoReservaStock = _modelos.ResultadoReservaStock
ErrorTransaccionAtomica = _modelos.ErrorTransaccionAtomica
ErrorConcurrencia = _modelos.ErrorConcurrencia
ErrorBitacoraInmutable = _modelos.ErrorBitacoraInmutable
ErrorDocumentoInmutable = _modelos.ErrorDocumentoInmutable
ErrorExistenciaInsuficiente = _modelos.ErrorExistenciaInsuficiente
ErrorTipoCambioNoDisponible = _modelos.ErrorTipoCambioNoDisponible
ErrorLimiteCreditoExcedido = _modelos.ErrorLimiteCreditoExcedido
ErrorAutorizacionRequerida = _modelos.ErrorAutorizacionRequerida
ErrorValidacionDominio = _modelos.ErrorValidacionDominio
a_decimal = _modelos.a_decimal
configurar_logger = _modelos.configurar_logger
utc_now_iso = _modelos.utc_now_iso
validar_cantidad_positiva = _modelos.validar_cantidad_positiva
validar_monto_positivo = _modelos.validar_monto_positivo
validar_rfc = _modelos.validar_rfc

LOGGER = configurar_logger("erp.integridad.nucleo.182078")


# ----------------------------------------------------------------------------
# Gestión de Base de Datos SQLite (compatible con pruebas concurrentes e in-memory)
# ----------------------------------------------------------------------------
def abrir_conexion_sqlite(
    base_datos: str | Path = ":memory:",
    timeout: float = 15.0,
    solo_lectura: bool = False,
) -> sqlite3.Connection:
    """Abre conexión SQLite con foreign keys activos, WAL y transacciones explícitas."""
    if solo_lectura and str(base_datos) != ":memory:":
        uri = Path(base_datos).expanduser().resolve().as_uri() + "?mode=ro"
        conn = sqlite3.connect(uri, uri=True, timeout=timeout, isolation_level=None, check_same_thread=False)
        conn.execute("PRAGMA query_only = ON;")
    else:
        conn = sqlite3.connect(str(base_datos), timeout=timeout, isolation_level=None, check_same_thread=False)

    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute(f"PRAGMA busy_timeout = {int(timeout * 1000)};")
    if not solo_lectura and str(base_datos) != ":memory:":
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA synchronous = FULL;")
    return conn


def inicializar_esquema_integridad(conn: sqlite3.Connection) -> None:
    """Aplica el DDL completo de integridad transaccional (RF-01..RF-05, RN-01..RN-05)."""
    ddl = SCHEMA_SQLITE_PATH.read_text(encoding="utf-8")
    conn.executescript(ddl)
    conn.execute("PRAGMA foreign_keys = ON;")


def cargar_catalogo_base(conn: sqlite3.Connection) -> None:
    """Siembra cuentas contables base y consecutivos necesarios para operar el ERP."""
    cuentas = [
        ("1010-BANCOS", "Bancos Moneda Nacional / Extranjera", "DEUDORA", 1),
        ("1120-CLIENTES", "Clientes Nacionales y Extranjeros", "DEUDORA", 1),
        ("1150-INVENTARIO", "Inventario de Mercancías", "DEUDORA", 1),
        ("2100-PROVEEDORES", "Cuentas por Pagar Proveedores", "ACREEDORA", 1),
        ("2160-IVA-TRASLADADO", "IVA Trasladado", "ACREEDORA", 1),
        ("4100-VENTAS", "Ingresos por Ventas", "ACREEDORA", 1),
        ("5100-COSTO-VENTAS", "Costo de Ventas", "DEUDORA", 1),
        ("7010-UTILIDAD-CAMBIARIA", "Utilidad Cambiaria Realizada", "ACREEDORA", 1),
        ("7020-PERDIDA-CAMBIARIA", "Pérdida Cambiaria Realizada", "DEUDORA", 1),
        ("9999-CUENTA-INACTIVA", "Cuenta Deprecada Inactiva", "DEUDORA", 0),
    ]
    conn.executemany(
        """
        INSERT OR IGNORE INTO catalogo_cuentas (codigo, nombre, naturaleza, activa)
        VALUES (?, ?, ?, ?);
        """,
        cuentas,
    )
    consecutivos = [
        ("RECEPCION", "REC", 0, 1),
        ("CXP", "CXP", 0, 1),
        ("CXC", "CXC", 0, 1),
        ("PEDIDO", "PED", 0, 1),
        ("FACTURA", "FAC", 0, 1),
        ("PAGO", "PAG", 0, 1),
        ("POLIZA", "POL", 0, 1),
        ("INVERSO", "INV", 0, 1),
    ]
    conn.executemany(
        """
        INSERT OR IGNORE INTO consecutivos_folios (tipo_documento, prefijo, ultimo_consecutivo, version)
        VALUES (?, ?, ?, ?);
        """,
        consecutivos,
    )


# ----------------------------------------------------------------------------
# RF-03: Bitácora Inmutable de Auditoría
# ----------------------------------------------------------------------------
class BitacoraInmutable:
    """Bitácora append-only con encadenamiento criptográfico SHA-256 (RF-03)."""

    GENESIS_HASH = "0" * 64

    def registrar(
        self,
        conn: sqlite3.Connection,
        usuario: str,
        direccion_ip: str,
        modulo: str,
        accion: str,
        entidad: str,
        entidad_id: str | int,
        valores_antes: dict[str, Any] | None = None,
        valores_despues: dict[str, Any] | None = None,
        monto: Decimal | float | int = Decimal("0.00"),
        fecha_hora: str | None = None,
    ) -> dict[str, Any]:
        """Inserta un evento inmutable en `bitacora_auditoria` dentro de la conexión activa."""
        ts = fecha_hora or utc_now_iso()
        antes_json = json.dumps(valores_antes, sort_keys=True, ensure_ascii=False, default=str) if valores_antes is not None else None
        despues_json = json.dumps(valores_despues, sort_keys=True, ensure_ascii=False, default=str) if valores_despues is not None else None
        monto_dec = a_decimal(monto)

        fila_prev = conn.execute(
            "SELECT hash_registro FROM bitacora_auditoria ORDER BY id DESC LIMIT 1;"
        ).fetchone()
        hash_previo = str(fila_prev["hash_registro"]) if fila_prev else self.GENESIS_HASH

        canonico = json.dumps(
            {
                "usuario": usuario,
                "fecha_hora": ts,
                "direccion_ip": direccion_ip,
                "modulo": modulo,
                "accion": accion,
                "entidad": entidad,
                "entidad_id": str(entidad_id),
                "monto": f"{monto_dec:.2f}",
                "valores_antes": antes_json,
                "valores_despues": despues_json,
                "hash_previo": hash_previo,
            },
            sort_keys=True,
            ensure_ascii=False,
        )
        hash_registro = hashlib.sha256(canonico.encode("utf-8")).hexdigest()

        cur = conn.execute(
            """
            INSERT INTO bitacora_auditoria (
                usuario, fecha_hora, direccion_ip, modulo, accion,
                entidad, entidad_id, monto, valores_antes, valores_despues,
                hash_previo, hash_registro
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                usuario,
                ts,
                direccion_ip,
                modulo,
                accion,
                entidad,
                str(entidad_id),
                float(monto_dec),
                antes_json,
                despues_json,
                hash_previo,
                hash_registro,
            ),
        )
        return {
            "id": cur.lastrowid,
            "usuario": usuario,
            "fecha_hora": ts,
            "direccion_ip": direccion_ip,
            "modulo": modulo,
            "accion": accion,
            "entidad": entidad,
            "entidad_id": str(entidad_id),
            "hash_registro": hash_registro,
        }

    def editar(self, *_args: Any, **_kwargs: Any) -> None:
        """RF-03: Bloquea explícitamente cualquier edición desde la aplicación."""
        raise ErrorBitacoraInmutable("RF-03: La bitácora no se puede editar desde la aplicación")

    def borrar(self, *_args: Any, **_kwargs: Any) -> None:
        """RF-03: Bloquea explícitamente cualquier borrado desde la aplicación."""
        raise ErrorBitacoraInmutable("RF-03: La bitácora no se puede borrar desde la aplicación")

    def consultar(
        self,
        conn: sqlite3.Connection,
        modulo: str | None = None,
        usuario: str | None = None,
        entidad_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """Consulta en modo lectura los registros de auditoría."""
        condiciones: list[str] = []
        params: list[Any] = []
        if modulo:
            condiciones.append("modulo = ?")
            params.append(modulo)
        if usuario:
            condiciones.append("usuario = ?")
            params.append(usuario)
        if entidad_id is not None:
            condiciones.append("entidad_id = ?")
            params.append(str(entidad_id))

        where = f"WHERE {' AND '.join(condiciones)}" if condiciones else ""
        filas = conn.execute(
            f"SELECT * FROM bitacora_auditoria {where} ORDER BY id ASC;",
            params,
        ).fetchall()
        return [dict(f) for f in filas]

    def verificar_cadena_integridad(self, conn: sqlite3.Connection) -> bool:
        """Valida que la cadena de hashes SHA-256 de la bitácora no haya sido alterada."""
        filas = conn.execute("SELECT * FROM bitacora_auditoria ORDER BY id ASC;").fetchall()
        hash_esperado_prev = self.GENESIS_HASH
        for fila in filas:
            if fila["hash_previo"] != hash_esperado_prev:
                return False
            monto_dec = a_decimal(fila["monto"] or 0)
            canonico = json.dumps(
                {
                    "usuario": fila["usuario"],
                    "fecha_hora": fila["fecha_hora"],
                    "direccion_ip": fila["direccion_ip"],
                    "modulo": fila["modulo"],
                    "accion": fila["accion"],
                    "entidad": fila["entidad"],
                    "entidad_id": str(fila["entidad_id"]),
                    "monto": f"{monto_dec:.2f}",
                    "valores_antes": fila["valores_antes"],
                    "valores_despues": fila["valores_despues"],
                    "hash_previo": fila["hash_previo"],
                },
                sort_keys=True,
                ensure_ascii=False,
            )
            recalculado = hashlib.sha256(canonico.encode("utf-8")).hexdigest()
            if recalculado != fila["hash_registro"]:
                return False
            hash_esperado_prev = fila["hash_registro"]
        return True


# ----------------------------------------------------------------------------
# RF-01 / TU-01 / TU-02 / TF-01: UnitOfWork (Atomicidad Total)
# ----------------------------------------------------------------------------
class UnitOfWork:
    """Patrón Unit of Work que garantiza ejecución atómica BEGIN / COMMIT / ROLLBACK.

    Trazabilidad: RF-01, TU-01 (`UnitOfWork.Commit()`), TU-02 (`UnitOfWork.Rollback()`),
    TF-01 (recuperación ante caída de BD a mitad de recepción), Integridad de Datos
    (aislamiento `SERIALIZABLE` / `REPEATABLE READ` para finanzas y `READ COMMITTED` para consultas).
    """

    def __init__(
        self,
        connection: sqlite3.Connection,
        nivel_aislamiento: NivelAislamiento = NivelAislamiento.SERIALIZABLE,
        bitacora: BitacoraInmutable | None = None,
    ) -> None:
        self.connection = connection
        self.nivel_aislamiento = nivel_aislamiento
        self.bitacora = bitacora or BitacoraInmutable()
        self.activa: bool = False
        self.confirmada: bool = False
        self.revertida: bool = False
        self.operaciones_ejecutadas: int = 0

    def begin(self) -> "UnitOfWork":
        """Inicia una transacción explícita acorde al nivel de aislamiento solicitado."""
        if self.activa:
            return self
        self.connection.execute("PRAGMA foreign_keys = ON;")
        if self.nivel_aislamiento in (NivelAislamiento.SERIALIZABLE, NivelAislamiento.REPEATABLE_READ):
            # En SQLite, BEGIN IMMEDIATE serializa escritores (equivalente práctico a bloqueo de escritura)
            self.connection.execute("BEGIN IMMEDIATE;")
        else:
            self.connection.execute("BEGIN DEFERRED;")
        self.activa = True
        self.confirmada = False
        self.revertida = False
        self.operaciones_ejecutadas = 0
        return self

    def execute(self, sql: str, params: tuple[Any, ...] | list[Any] = ()) -> sqlite3.Cursor:
        """Ejecuta una sentencia SQL dentro de la unidad de trabajo activa."""
        if not self.activa:
            self.begin()
        cur = self.connection.execute(sql, params)
        self.operaciones_ejecutadas += 1
        return cur

    def Commit(self) -> None:
        """TU-01 / RF-01: Confirma atómicamente todas las operaciones pendientes."""
        if not self.activa:
            raise ErrorTransaccionAtomica("No existe una transacción activa para confirmar (COMMIT)")
        try:
            self.connection.execute("COMMIT;")
            self.activa = False
            self.confirmada = True
            LOGGER.info(
                "Transacción confirmada (COMMIT)",
                extra={"datos": {"aislamiento": self.nivel_aislamiento.value, "ops": self.operaciones_ejecutadas}},
            )
        except BaseException:
            self.Rollback()
            raise

    def commit(self) -> None:
        """Alias snake_case de Commit()."""
        self.Commit()

    def Rollback(self) -> None:
        """TU-02 / RF-01: Revierte íntegramente todos los cambios de la transacción."""
        if self.connection.in_transaction:
            self.connection.execute("ROLLBACK;")
        self.activa = False
        self.revertida = True
        LOGGER.warning(
            "Transacción revertida (ROLLBACK)",
            extra={"datos": {"aislamiento": self.nivel_aislamiento.value, "ops_descartadas": self.operaciones_ejecutadas}},
        )

    def rollback(self) -> None:
        """Alias snake_case de Rollback()."""
        self.Rollback()

    def __enter__(self) -> "UnitOfWork":
        return self.begin()

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> bool:
        if exc_type is not None:
            self.Rollback()
            return False
        if self.activa:
            self.Commit()
        return False

    def registrar_recepcion_compra(
        self,
        recepcion: RecepcionCompra,
        poliza_validator: Any | None = None,
        generar_poliza: bool = True,
        direccion_ip: str = "127.0.0.1",
        simular_fallo_en_paso: str | None = None,
        hook_post_existencias: Callable[[sqlite3.Connection], None] | None = None,
    ) -> dict[str, Any]:
        """Ejecuta una recepción de compra multi-tabla en una sola transacción atómica.

        Inserciones cubiertas (RF-01, TU-01, TU-02, TF-01):
            1) Encabezado en `recepciones_compra`.
            2) Partidas en `recepcion_partidas`.
            3) Actualización de `productos` + alta en `movimientos_inventario` (existencias).
            4) Alta en `cuentas_por_pagar` (+ póliza contable cuadrada RN-01 + bitácora RF-03).
        """
        if not recepcion.partidas:
            raise ErrorValidacionDominio("La recepción de compra requiere al menos una partida")

        self.begin()
        try:
            total_origen = recepcion.total
            tipo_cambio = a_decimal(recepcion.tipo_cambio, "0.000001")
            total_mxn = a_decimal(total_origen * tipo_cambio)

            # Paso 1: Encabezado de recepción
            cur_rec = self.execute(
                """
                INSERT INTO recepciones_compra (
                    folio, orden_compra_id, proveedor_id, fecha, moneda, tipo_cambio, total, estatus, usuario
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'CONFIRMADA', ?);
                """,
                (
                    recepcion.folio,
                    recepcion.orden_compra_id,
                    recepcion.proveedor_id,
                    recepcion.fecha,
                    recepcion.moneda.upper(),
                    float(tipo_cambio),
                    float(total_origen),
                    recepcion.usuario,
                ),
            )
            recepcion_id = int(cur_rec.lastrowid)

            # Paso 2: Partidas de recepción
            partidas_ids: list[int] = []
            for partida in recepcion.partidas:
                cur_par = self.execute(
                    """
                    INSERT INTO recepcion_partidas (
                        recepcion_id, producto_id, cantidad, costo_unitario, subtotal
                    ) VALUES (?, ?, ?, ?, ?);
                    """,
                    (
                        recepcion_id,
                        partida.producto_id,
                        partida.cantidad,
                        float(partida.costo_unitario),
                        float(partida.subtotal),
                    ),
                )
                partidas_ids.append(int(cur_par.lastrowid))

            # Paso 3: Actualización de existencias y movimientos de inventario
            movimientos_ids: list[int] = []
            if simular_fallo_en_paso == "fk_tercera_insercion":
                # TU-02: Fuerza violación real de FOREIGN KEY en la 3.ª inserción
                self.execute(
                    """
                    INSERT INTO movimientos_inventario (
                        producto_id, tipo_movimiento, cantidad_delta,
                        documento_tipo, documento_id, fecha, usuario
                    ) VALUES (?, 'RECEPCION', ?, 'RECEPCION', ?, ?, ?);
                    """,
                    (999999, recepcion.partidas[0].cantidad, recepcion_id, recepcion.fecha, recepcion.usuario),
                )

            stock_antes_despues: dict[str, dict[str, int]] = {}
            for partida in recepcion.partidas:
                fila_prod = self.connection.execute(
                    "SELECT id, existencia_fisica, version FROM productos WHERE id = ?;",
                    (partida.producto_id,),
                ).fetchone()
                if fila_prod is None:
                    raise sqlite3.IntegrityError(f"FOREIGN KEY constraint failed: producto {partida.producto_id}")

                antes = int(fila_prod["existencia_fisica"])
                despues = antes + partida.cantidad
                self.execute(
                    """
                    UPDATE productos
                    SET existencia_fisica = existencia_fisica + ?, version = version + 1
                    WHERE id = ?;
                    """,
                    (partida.cantidad, partida.producto_id),
                )
                cur_mov = self.execute(
                    """
                    INSERT INTO movimientos_inventario (
                        producto_id, tipo_movimiento, cantidad_delta,
                        documento_tipo, documento_id, fecha, usuario
                    ) VALUES (?, 'RECEPCION', ?, 'RECEPCION', ?, ?, ?);
                    """,
                    (partida.producto_id, partida.cantidad, recepcion_id, recepcion.fecha, recepcion.usuario),
                )
                movimientos_ids.append(int(cur_mov.lastrowid))
                stock_antes_despues[str(partida.producto_id)] = {"antes": antes, "despues": despues}

            # Hook / Simulación de caída de BD tras actualizar existencias y antes de CxP (TF-01)
            if hook_post_existencias is not None:
                hook_post_existencias(self.connection)
            if simular_fallo_en_paso == "caida_bd_post_existencias":
                raise sqlite3.OperationalError(
                    "TF-01: Pérdida súbita de conexión con el servidor de base de datos tras actualizar existencias"
                )

            # Paso 4: Cuenta por pagar (con flujo pendiente de factura si no llegó CFDI)
            estatus_cxp = "PENDIENTE" if recepcion.cfdi_recibido else "PENDIENTE_FACTURA"
            folio_cxp = f"CXP-{recepcion.folio}"
            cur_cxp = self.execute(
                """
                INSERT INTO cuentas_por_pagar (
                    folio, recepcion_id, proveedor_id, fecha_emision, moneda,
                    tipo_cambio_origen, monto_moneda_origen, monto_mxn,
                    saldo_pendiente_origen, estatus
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    folio_cxp,
                    recepcion_id,
                    recepcion.proveedor_id,
                    recepcion.fecha,
                    recepcion.moneda.upper(),
                    float(tipo_cambio),
                    float(total_origen),
                    float(total_mxn),
                    float(total_origen),
                    estatus_cxp,
                ),
            )
            cxp_id = int(cur_cxp.lastrowid)

            # Paso 4b (si aplica): Póliza contable balanceada validada por PolizaValidator (RN-01, RN-03)
            poliza_id: int | None = None
            if generar_poliza:
                poliza = PolizaContable(
                    folio=f"POL-{recepcion.folio}",
                    fecha=recepcion.fecha,
                    modulo_origen="COMPRAS",
                    documento_origen_tipo="RECEPCION",
                    documento_origen_id=recepcion_id,
                    concepto=f"Recepción de compra {recepcion.folio}",
                    usuario=recepcion.usuario,
                    partidas=[
                        PartidaPoliza(
                            cuenta_codigo=recepcion.cuenta_inventario,
                            cargo=total_mxn,
                            abono=Decimal("0.00"),
                            descripcion=f"Entrada almacén {recepcion.folio}",
                        ),
                        PartidaPoliza(
                            cuenta_codigo=recepcion.cuenta_proveedores,
                            cargo=Decimal("0.00"),
                            abono=total_mxn,
                            descripcion=f"Provisión CxP {folio_cxp}",
                        ),
                    ],
                )
                if poliza_validator is not None:
                    poliza_validator.Validar(poliza, conn=self.connection, raise_on_error=True)
                poliza_id = persistir_poliza_contable(self.connection, poliza)

            # Paso 4c: Bitácora inmutable (RF-03)
            self.bitacora.registrar(
                conn=self.connection,
                usuario=recepcion.usuario,
                direccion_ip=direccion_ip,
                modulo="COMPRAS",
                accion="RECEPCION_COMPRA",
                entidad="recepciones_compra",
                entidad_id=recepcion_id,
                valores_antes={"stock": {k: v["antes"] for k, v in stock_antes_despues.items()}},
                valores_despues={
                    "recepcion_id": recepcion_id,
                    "cxp_id": cxp_id,
                    "poliza_id": poliza_id,
                    "stock": {k: v["despues"] for k, v in stock_antes_despues.items()},
                },
                monto=total_mxn,
            )

            self.Commit()
            return {
                "status": "COMMIT",
                "recepcion_id": recepcion_id,
                "partidas_ids": partidas_ids,
                "movimientos_ids": movimientos_ids,
                "cxp_id": cxp_id,
                "poliza_id": poliza_id,
                "total_mxn": str(total_mxn),
            }
        except BaseException:
            self.Rollback()
            raise


def persistir_poliza_contable(conn: sqlite3.Connection, poliza: PolizaContable) -> int:
    """Persiste encabezado y partidas de una póliza previamente validada dentro de la TX activa."""
    cur = conn.execute(
        """
        INSERT INTO polizas_contables (
            folio, fecha, periodo, modulo_origen, documento_origen_tipo,
            documento_origen_id, concepto, es_ajuste, autorizado_por,
            total_cargos, total_abonos, estatus, usuario
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'APLICADA', ?);
        """,
        (
            poliza.folio,
            poliza.fecha,
            poliza.periodo,
            poliza.modulo_origen,
            poliza.documento_origen_tipo,
            poliza.documento_origen_id,
            poliza.concepto,
            1 if poliza.es_ajuste else 0,
            poliza.autorizado_por,
            float(poliza.total_cargos),
            float(poliza.total_abonos),
            poliza.usuario,
        ),
    )
    poliza_id = int(cur.lastrowid)
    for partida in poliza.partidas:
        conn.execute(
            """
            INSERT INTO poliza_partidas (poliza_id, cuenta_codigo, descripcion, cargo, abono)
            VALUES (?, ?, ?, ?, ?);
            """,
            (
                poliza_id,
                partida.cuenta_codigo,
                partida.descripcion,
                float(partida.cargo),
                float(partida.abono),
            ),
        )
    return poliza_id


# ----------------------------------------------------------------------------
# RF-02 / RN-02 / TU-04 / TF-02: StockService y Concurrencia sobre Recursos Críticos
# ----------------------------------------------------------------------------
class StockService:
    """Servicio de existencias con bloqueo optimista (versión) y pesimista (BEGIN IMMEDIATE).

    Trazabilidad:
        - RF-02: Control de concurrencia en existencias, saldos bancarios y folios.
        - RN-02: Bloqueo de pedido si `existencia_fisica - existencia_apartada < 0`,
          salvo configuración habilitada (`permitir_negativo=1`) y autorización gerencial.
        - TU-04: `StockService.Reservar()` con dos hilos compitiendo por versión 7 -> 8.
        - TF-02: Venta simultánea de últimas 3 unidades -> 1 confirma, 1 falla con `"Existencia insuficiente"`.
    """

    def __init__(
        self,
        base_datos: str | Path | sqlite3.Connection,
        bitacora: BitacoraInmutable | None = None,
        agente_concurrencia: Any | None = None,
    ) -> None:
        self.base_datos = base_datos
        self.bitacora = bitacora or BitacoraInmutable()
        self.agente_concurrencia = agente_concurrencia
        self._in_memory_lock = threading.RLock()

    def _ejecutar_en_conexion(self, fn: Callable[[sqlite3.Connection], Any]) -> Any:
        if isinstance(self.base_datos, sqlite3.Connection):
            with self._in_memory_lock:
                return fn(self.base_datos)

        with closing(abrir_conexion_sqlite(self.base_datos, timeout=15.0)) as conn:
            return fn(conn)

    def Reservar(
        self,
        producto_id: int,
        cantidad: int,
        version_esperada: int,
        usuario: str = "sistema",
        direccion_ip: str = "127.0.0.1",
        autorizado_por_gerente: bool = False,
        tx_id: str | None = None,
    ) -> ResultadoReservaStock:
        """TU-04 / RF-02 / RN-02: Aparta existencias usando bloqueo optimista por columna `version`."""
        validar_cantidad_positiva(cantidad, "cantidad")
        recurso = f"producto:{producto_id}"

        if self.agente_concurrencia is not None and tx_id is not None:
            self.agente_concurrencia.solicitar_recurso(tx_id, recurso)

        def _tx(conn: sqlite3.Connection) -> ResultadoReservaStock:
            uow = UnitOfWork(conn, NivelAislamiento.SERIALIZABLE, self.bitacora)
            uow.begin()
            try:
                fila = conn.execute(
                    """
                    SELECT id, existencia_fisica, existencia_apartada, permitir_negativo, version
                    FROM productos
                    WHERE id = ? AND activo = 1;
                    """,
                    (producto_id,),
                ).fetchone()
                if fila is None:
                    raise ErrorValidacionDominio(f"Producto {producto_id} inexistente o inactivo")

                version_actual = int(fila["version"])
                if version_actual != version_esperada:
                    raise ErrorConcurrencia(
                        f"Conflicto de concurrencia en producto {producto_id}: "
                        f"versión esperada {version_esperada}, actual {version_actual}. Reintente."
                    )

                fisica = int(fila["existencia_fisica"])
                apartada = int(fila["existencia_apartada"])
                permitir_neg = int(fila["permitir_negativo"]) == 1
                disponible_resultante = fisica - (apartada + cantidad)

                if disponible_resultante < 0 and not (permitir_neg and autorizado_por_gerente):
                    raise ErrorExistenciaInsuficiente("Existencia insuficiente")

                cur = uow.execute(
                    """
                    UPDATE productos
                    SET existencia_apartada = existencia_apartada + ?,
                        version = version + 1
                    WHERE id = ? AND version = ?;
                    """,
                    (cantidad, producto_id, version_esperada),
                )
                if cur.rowcount != 1:
                    raise ErrorConcurrencia(
                        f"Conflicto de concurrencia al actualizar versión {version_esperada} del producto {producto_id}"
                    )

                nueva_apartada = apartada + cantidad
                nueva_version = version_esperada + 1
                self.bitacora.registrar(
                    conn=conn,
                    usuario=usuario,
                    direccion_ip=direccion_ip,
                    modulo="INVENTARIO",
                    accion="RESERVAR_STOCK",
                    entidad="productos",
                    entidad_id=producto_id,
                    valores_antes={"existencia_apartada": apartada, "version": version_esperada},
                    valores_despues={"existencia_apartada": nueva_apartada, "version": nueva_version},
                )
                uow.Commit()
                return ResultadoReservaStock(
                    producto_id=producto_id,
                    cantidad_reservada=cantidad,
                    version_anterior=version_esperada,
                    version_nueva=nueva_version,
                    existencia_fisica=fisica,
                    existencia_apartada=nueva_apartada,
                    existencia_disponible=fisica - nueva_apartada,
                )
            except BaseException:
                uow.Rollback()
                raise

        try:
            return self._ejecutar_en_conexion(_tx)
        finally:
            if self.agente_concurrencia is not None and tx_id is not None:
                self.agente_concurrencia.liberar_recurso(tx_id, recurso)

    def reservar(self, *args: Any, **kwargs: Any) -> ResultadoReservaStock:
        """Alias snake_case de Reservar()."""
        return self.Reservar(*args, **kwargs)

    def confirmar_venta_existencias(
        self,
        producto_id: int,
        cantidad: int,
        pedido_id: int,
        fecha: str,
        usuario: str = "vendedor",
        direccion_ip: str = "127.0.0.1",
        autorizado_por_gerente: bool = False,
        max_reintentos_lock: int = 5,
    ) -> dict[str, Any]:
        """TF-02 / RF-02 / RN-02: Descuenta existencias bajo bloqueo transaccional estricto.

        Evita sobreventa simultánea garantizando que el segundo vendedor reciba
        exactamente `"Existencia insuficiente"` y el stock jamás sea negativo sin autorización.
        """
        validar_cantidad_positiva(cantidad, "cantidad")

        def _tx(conn: sqlite3.Connection) -> dict[str, Any]:
            uow = UnitOfWork(conn, NivelAislamiento.SERIALIZABLE, self.bitacora)
            uow.begin()
            try:
                fila = conn.execute(
                    """
                    SELECT id, sku, existencia_fisica, existencia_apartada, permitir_negativo, version
                    FROM productos
                    WHERE id = ? AND activo = 1;
                    """,
                    (producto_id,),
                ).fetchone()
                if fila is None:
                    raise ErrorValidacionDominio(f"Producto {producto_id} inexistente o inactivo")

                fisica = int(fila["existencia_fisica"])
                apartada = int(fila["existencia_apartada"])
                permitir_neg = int(fila["permitir_negativo"]) == 1
                version_actual = int(fila["version"])
                disponible = fisica - apartada

                if disponible - cantidad < 0 and not (permitir_neg and autorizado_por_gerente):
                    raise ErrorExistenciaInsuficiente("Existencia insuficiente")

                if permitir_neg and autorizado_por_gerente:
                    cur = uow.execute(
                        """
                        UPDATE productos
                        SET existencia_fisica = existencia_fisica - ?,
                            version = version + 1
                        WHERE id = ? AND version = ?;
                        """,
                        (cantidad, producto_id, version_actual),
                    )
                else:
                    cur = uow.execute(
                        """
                        UPDATE productos
                        SET existencia_fisica = existencia_fisica - ?,
                            version = version + 1
                        WHERE id = ? AND version = ? AND (existencia_fisica - existencia_apartada) >= ?;
                        """,
                        (cantidad, producto_id, version_actual, cantidad),
                    )

                if cur.rowcount != 1:
                    raise ErrorExistenciaInsuficiente("Existencia insuficiente")

                nueva_fisica = fisica - cantidad
                uow.execute(
                    """
                    INSERT INTO movimientos_inventario (
                        producto_id, tipo_movimiento, cantidad_delta,
                        documento_tipo, documento_id, fecha, usuario
                    ) VALUES (?, 'VENTA', ?, 'PEDIDO', ?, ?, ?);
                    """,
                    (producto_id, -cantidad, pedido_id, fecha, usuario),
                )
                self.bitacora.registrar(
                    conn=conn,
                    usuario=usuario,
                    direccion_ip=direccion_ip,
                    modulo="VENTAS",
                    accion="CONFIRMAR_SALIDA_VENTA",
                    entidad="productos",
                    entidad_id=producto_id,
                    valores_antes={"existencia_fisica": fisica, "version": version_actual},
                    valores_despues={"existencia_fisica": nueva_fisica, "version": version_actual + 1},
                )
                uow.Commit()
                return {
                    "status": "CONFIRMADO",
                    "producto_id": producto_id,
                    "pedido_id": pedido_id,
                    "existencia_final": nueva_fisica,
                    "version": version_actual + 1,
                }
            except BaseException:
                uow.Rollback()
                raise

        for intento in range(max_reintentos_lock + 1):
            try:
                return self._ejecutar_en_conexion(_tx)
            except sqlite3.OperationalError as exc:
                if "locked" in str(exc).lower() and intento < max_reintentos_lock:
                    time.sleep(0.02 * (2 ** intento))
                    continue
                raise

        raise ErrorConcurrencia("No fue posible adquirir el bloqueo de inventario tras reintentos")

    def actualizar_saldo_bancario_optimista(
        self,
        cuenta_id: int,
        delta: Decimal,
        version_esperada: int,
        usuario: str = "tesoreria",
        direccion_ip: str = "127.0.0.1",
    ) -> dict[str, Any]:
        """RF-02: Control de concurrencia optimista sobre saldos de cuentas bancarias."""
        delta_dec = a_decimal(delta)

        def _tx(conn: sqlite3.Connection) -> dict[str, Any]:
            uow = UnitOfWork(conn, NivelAislamiento.SERIALIZABLE, self.bitacora)
            uow.begin()
            try:
                fila = conn.execute(
                    "SELECT id, saldo, version FROM cuentas_bancarias WHERE id = ? AND activa = 1;",
                    (cuenta_id,),
                ).fetchone()
                if fila is None:
                    raise ErrorValidacionDominio(f"Cuenta bancaria {cuenta_id} inexistente o inactiva")
                if int(fila["version"]) != version_esperada:
                    raise ErrorConcurrencia(f"Conflicto de concurrencia en cuenta bancaria {cuenta_id}")
                saldo_antes = a_decimal(fila["saldo"])
                saldo_despues = a_decimal(saldo_antes + delta_dec)
                if saldo_despues < Decimal("0.00"):
                    raise ErrorValidacionDominio("Saldo bancario insuficiente")

                cur = uow.execute(
                    "UPDATE cuentas_bancarias SET saldo = ?, version = version + 1 WHERE id = ? AND version = ?;",
                    (float(saldo_despues), cuenta_id, version_esperada),
                )
                if cur.rowcount != 1:
                    raise ErrorConcurrencia(f"Conflicto de concurrencia en cuenta bancaria {cuenta_id}")

                self.bitacora.registrar(
                    conn=conn,
                    usuario=usuario,
                    direccion_ip=direccion_ip,
                    modulo="BANCOS",
                    accion="ACTUALIZAR_SALDO",
                    entidad="cuentas_bancarias",
                    entidad_id=cuenta_id,
                    valores_antes={"saldo": str(saldo_antes), "version": version_esperada},
                    valores_despues={"saldo": str(saldo_despues), "version": version_esperada + 1},
                    monto=abs(delta_dec),
                )
                uow.Commit()
                return {
                    "cuenta_id": cuenta_id,
                    "saldo": str(saldo_despues),
                    "version": version_esperada + 1,
                }
            except BaseException:
                uow.Rollback()
                raise

        return self._ejecutar_en_conexion(_tx)

    def obtener_siguiente_folio(self, tipo_documento: str, conn: sqlite3.Connection | None = None) -> str:
        """RF-02: Genera folio consecutivo único sin huecos ni duplicados bajo bloqueo."""

        def _generar(conexion: sqlite3.Connection) -> str:
            en_tx_externa = conexion.in_transaction
            if not en_tx_externa:
                conexion.execute("BEGIN IMMEDIATE;")
            try:
                fila = conexion.execute(
                    "SELECT prefijo, ultimo_consecutivo, version FROM consecutivos_folios WHERE tipo_documento = ?;",
                    (tipo_documento,),
                ).fetchone()
                if fila is None:
                    raise ErrorValidacionDominio(f"Tipo de consecutivo no registrado: {tipo_documento}")

                nuevo = int(fila["ultimo_consecutivo"]) + 1
                ver = int(fila["version"])
                cur = conexion.execute(
                    """
                    UPDATE consecutivos_folios
                    SET ultimo_consecutivo = ?, version = version + 1
                    WHERE tipo_documento = ? AND version = ?;
                    """,
                    (nuevo, tipo_documento, ver),
                )
                if cur.rowcount != 1:
                    raise ErrorConcurrencia(f"Conflicto de concurrencia al asignar folio {tipo_documento}")
                if not en_tx_externa:
                    conexion.execute("COMMIT;")
                return f"{fila['prefijo']}-{nuevo:06d}"
            except BaseException:
                if not en_tx_externa and conexion.in_transaction:
                    conexion.execute("ROLLBACK;")
                raise

        if conn is not None:
            return _generar(conn)
        return self._ejecutar_en_conexion(_generar)


# ----------------------------------------------------------------------------
# RF-05: Cancelación por Documento Inverso (Sin borrado físico)
# ----------------------------------------------------------------------------
class CancelacionInversaService:
    """Cancela documentos confirmados generando documentos inversos y contra-pólizas (RF-05)."""

    def __init__(self, conn: sqlite3.Connection, bitacora: BitacoraInmutable | None = None) -> None:
        self.conn = conn
        self.bitacora = bitacora or BitacoraInmutable()

    def eliminar_documento_fisicamente(self, tipo_documento: str, documento_id: int) -> None:
        """RF-05: Prohíbe el borrado físico de documentos confirmados."""
        raise ErrorDocumentoInmutable(
            f"RF-05: Prohibido eliminar físicamente el documento confirmado "
            f"{tipo_documento}#{documento_id}; utilice cancelación por documento inverso"
        )

    def cancelar_documento(
        self,
        tipo_documento: str,
        documento_id: int,
        motivo: str,
        fecha_cancelacion: str,
        usuario: str,
        direccion_ip: str = "127.0.0.1",
        poliza_validator: Any | None = None,
    ) -> dict[str, Any]:
        """Genera documento inverso que revierte inventario, CxP/CxC y contabilidad (RF-05)."""
        tipo = tipo_documento.strip().upper()
        if tipo not in ("FACTURA", "RECEPCION", "PAGO"):
            raise ErrorValidacionDominio(f"Tipo de documento no soportado para cancelación inversa: {tipo}")
        if not motivo.strip():
            raise ErrorValidacionDominio("El motivo de cancelación es obligatorio")

        uow = UnitOfWork(self.conn, NivelAislamiento.SERIALIZABLE, self.bitacora)
        uow.begin()
        try:
            tabla_map = {
                "FACTURA": ("facturas_venta", "CONFIRMADA", "CANCELADA"),
                "RECEPCION": ("recepciones_compra", "CONFIRMADA", "CANCELADA"),
                "PAGO": ("pagos", "CONFIRMADO", "CANCELADO"),
            }
            tabla, estado_activo, estado_cancelado = tabla_map[tipo]

            doc = self.conn.execute(f"SELECT * FROM {tabla} WHERE id = ?;", (documento_id,)).fetchone()
            if doc is None:
                raise ErrorValidacionDominio(f"Documento {tipo}#{documento_id} inexistente")
            if doc["estatus"] != estado_activo:
                raise ErrorDocumentoInmutable(
                    f"El documento {tipo}#{documento_id} no está en estado '{estado_activo}' (actual: {doc['estatus']})"
                )

            # 1. Revertir inventario y saldos auxiliares según el tipo de documento
            if tipo == "RECEPCION":
                partidas = self.conn.execute(
                    "SELECT producto_id, cantidad FROM recepcion_partidas WHERE recepcion_id = ?;",
                    (documento_id,),
                ).fetchall()
                for p in partidas:
                    self.conn.execute(
                        "UPDATE productos SET existencia_fisica = existencia_fisica - ?, version = version + 1 WHERE id = ?;",
                        (p["cantidad"], p["producto_id"]),
                    )
                    self.conn.execute(
                        """
                        INSERT INTO movimientos_inventario (
                            producto_id, tipo_movimiento, cantidad_delta,
                            documento_tipo, documento_id, fecha, usuario
                        ) VALUES (?, 'CANCELACION_RECEPCION', ?, 'RECEPCION', ?, ?, ?);
                        """,
                        (p["producto_id"], -int(p["cantidad"]), documento_id, fecha_cancelacion, usuario),
                    )
                self.conn.execute(
                    "UPDATE cuentas_por_pagar SET estatus = 'CANCELADA', saldo_pendiente_origen = 0 WHERE recepcion_id = ?;",
                    (documento_id,),
                )
            elif tipo == "FACTURA":
                partidas = self.conn.execute(
                    "SELECT producto_id, cantidad FROM pedido_partidas WHERE pedido_id = ?;",
                    (doc["pedido_id"],),
                ).fetchall()
                for p in partidas:
                    self.conn.execute(
                        "UPDATE productos SET existencia_fisica = existencia_fisica + ?, version = version + 1 WHERE id = ?;",
                        (p["cantidad"], p["producto_id"]),
                    )
                    self.conn.execute(
                        """
                        INSERT INTO movimientos_inventario (
                            producto_id, tipo_movimiento, cantidad_delta,
                            documento_tipo, documento_id, fecha, usuario
                        ) VALUES (?, 'CANCELACION_VENTA', ?, 'FACTURA', ?, ?, ?);
                        """,
                        (p["producto_id"], int(p["cantidad"]), documento_id, fecha_cancelacion, usuario),
                    )
                self.conn.execute(
                    "UPDATE cuentas_por_cobrar SET estatus = 'CANCELADA', saldo_pendiente_origen = 0 WHERE factura_id = ?;",
                    (documento_id,),
                )
                self.conn.execute(
                    "UPDATE pedidos_venta SET estatus = 'CANCELADO' WHERE id = ?;",
                    (doc["pedido_id"],),
                )
            elif tipo == "PAGO":
                if doc["cuenta_bancaria_id"] is not None:
                    delta_banco = -float(doc["monto_mxn"]) if doc["tipo"] == "COBRO_CLIENTE" else float(doc["monto_mxn"])
                    self.conn.execute(
                        "UPDATE cuentas_bancarias SET saldo = saldo + ?, version = version + 1 WHERE id = ?;",
                        (delta_banco, doc["cuenta_bancaria_id"]),
                    )

            # 2. Marcar documento origen como cancelado (sin eliminarlo)
            self.conn.execute(
                f"UPDATE {tabla} SET estatus = ? WHERE id = ?;",
                (estado_cancelado, documento_id),
            )

            # 3. Generar contra-póliza invirtiendo cargos y abonos de la póliza original
            poliza_orig = self.conn.execute(
                """
                SELECT * FROM polizas_contables
                WHERE documento_origen_tipo = ? AND documento_origen_id = ? AND estatus = 'APLICADA'
                ORDER BY id DESC LIMIT 1;
                """,
                (tipo, documento_id),
            ).fetchone()

            poliza_inversa_id: int | None = None
            if poliza_orig is not None:
                partidas_orig = self.conn.execute(
                    "SELECT * FROM poliza_partidas WHERE poliza_id = ?;",
                    (poliza_orig["id"],),
                ).fetchall()
                partidas_inversas = [
                    PartidaPoliza(
                        cuenta_codigo=str(po["cuenta_codigo"]),
                        cargo=a_decimal(po["abono"]),
                        abono=a_decimal(po["cargo"]),
                        descripcion=f"Reverso {poliza_orig['folio']}: {po['descripcion']}",
                    )
                    for po in partidas_orig
                ]
                poliza_inv = PolizaContable(
                    folio=f"REV-{poliza_orig['folio']}",
                    fecha=fecha_cancelacion,
                    modulo_origen=str(poliza_orig["modulo_origen"]),
                    documento_origen_tipo=f"INVERSO_{tipo}",
                    documento_origen_id=documento_id,
                    concepto=f"Cancelación inversa de {tipo}#{documento_id}: {motivo}",
                    usuario=usuario,
                    partidas=partidas_inversas,
                )
                if poliza_validator is not None:
                    poliza_validator.Validar(poliza_inv, conn=self.conn, raise_on_error=True)
                poliza_inversa_id = persistir_poliza_contable(self.conn, poliza_inv)
                self.conn.execute(
                    "UPDATE polizas_contables SET estatus = 'REVERTIDA' WHERE id = ?;",
                    (poliza_orig["id"],),
                )

            # 4. Registrar el documento inverso
            folio_inverso = f"INV-{tipo[:3]}-{documento_id}"
            cur_inv = self.conn.execute(
                """
                INSERT INTO documentos_inversos (
                    folio_inverso, documento_origen_tipo, documento_origen_id,
                    motivo, poliza_inversa_id, usuario
                ) VALUES (?, ?, ?, ?, ?, ?);
                """,
                (folio_inverso, tipo, documento_id, motivo.strip(), poliza_inversa_id, usuario),
            )
            doc_inverso_id = int(cur_inv.lastrowid)

            # 5. Bitácora inmutable (RF-03)
            self.bitacora.registrar(
                conn=self.conn,
                usuario=usuario,
                direccion_ip=direccion_ip,
                modulo="CANCELACIONES",
                accion=f"CANCELAR_{tipo}_INVERSO",
                entidad=tabla,
                entidad_id=documento_id,
                valores_antes={"estatus": estado_activo},
                valores_despues={
                    "estatus": estado_cancelado,
                    "folio_inverso": folio_inverso,
                    "poliza_inversa_id": poliza_inversa_id,
                },
                monto=a_decimal(doc["total"] if "total" in doc.keys() else doc["monto_mxn"]),
            )

            uow.Commit()
            return {
                "status": "CANCELADO_POR_INVERSO",
                "documento_inverso_id": doc_inverso_id,
                "folio_inverso": folio_inverso,
                "poliza_inversa_id": poliza_inversa_id,
                "documento_origen_estatus": estado_cancelado,
            }
        except BaseException:
            uow.Rollback()
            raise


# ----------------------------------------------------------------------------
# RN-04: Tipo de Cambio FIX Banxico y Utilidad / Pérdida Cambiaria
# ----------------------------------------------------------------------------
class TipoCambioService:
    """Gestiona tipos de cambio FIX de Banxico y contabiliza diferencia cambiaria (RN-04)."""

    def __init__(self, conn: sqlite3.Connection, bitacora: BitacoraInmutable | None = None) -> None:
        self.conn = conn
        self.bitacora = bitacora or BitacoraInmutable()

    def registrar_fix(
        self,
        fecha: str,
        moneda_origen: str,
        tipo_cambio: Decimal | float | str,
        moneda_destino: str = "MXN",
        fuente: str = "BANXICO_FIX",
    ) -> Decimal:
        """Registra el tipo de cambio oficial FIX publicado por Banxico para una fecha."""
        tc = a_decimal(tipo_cambio, "0.000001")
        if tc <= Decimal("0"):
            raise ErrorValidacionDominio("El tipo de cambio FIX debe ser mayor a cero")
        en_tx = self.conn.in_transaction
        if not en_tx:
            self.conn.execute("BEGIN IMMEDIATE;")
        try:
            self.conn.execute(
                """
                INSERT INTO tipos_cambio_fix (fecha, moneda_origen, moneda_destino, tipo_cambio, fuente)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(fecha, moneda_origen, moneda_destino)
                DO UPDATE SET tipo_cambio = excluded.tipo_cambio, fuente = excluded.fuente;
                """,
                (fecha, moneda_origen.upper(), moneda_destino.upper(), float(tc), fuente),
            )
            if not en_tx:
                self.conn.execute("COMMIT;")
        except BaseException:
            if not en_tx and self.conn.in_transaction:
                self.conn.execute("ROLLBACK;")
            raise
        return tc

    def obtener_fix(self, fecha: str, moneda_origen: str, moneda_destino: str = "MXN") -> Decimal:
        """Obtiene el tipo de cambio FIX Banxico para la fecha de operación (RN-04)."""
        origen = moneda_origen.upper()
        destino = moneda_destino.upper()
        if origen == destino:
            return Decimal("1.000000")
        fila = self.conn.execute(
            """
            SELECT tipo_cambio FROM tipos_cambio_fix
            WHERE fecha = ? AND moneda_origen = ? AND moneda_destino = ?;
            """,
            (fecha, origen, destino),
        ).fetchone()
        if fila is None:
            raise ErrorTipoCambioNoDisponible(
                f"RN-04: Tipo de cambio FIX Banxico no registrado para {origen}/{destino} en fecha {fecha}"
            )
        return a_decimal(fila["tipo_cambio"], "0.000001")

    def registrar_pago_proveedor_moneda_extranjera(
        self,
        cxp_id: int,
        cuenta_bancaria_id: int,
        fecha_pago: str,
        usuario: str,
        direccion_ip: str = "127.0.0.1",
        poliza_validator: Any | None = None,
    ) -> dict[str, Any]:
        """Liquida una CxP en moneda extranjera contabilizando utilidad/pérdida cambiaria (RN-04)."""
        uow = UnitOfWork(self.conn, NivelAislamiento.SERIALIZABLE, self.bitacora)
        uow.begin()
        try:
            cxp = self.conn.execute("SELECT * FROM cuentas_por_pagar WHERE id = ?;", (cxp_id,)).fetchone()
            if cxp is None or cxp["estatus"] not in ("PENDIENTE", "PENDIENTE_FACTURA"):
                raise ErrorValidacionDominio(f"Cuenta por pagar #{cxp_id} inexistente o ya liquidada")

            moneda = str(cxp["moneda"]).upper()
            monto_origen = a_decimal(cxp["saldo_pendiente_origen"])
            tc_origen = a_decimal(cxp["tipo_cambio_origen"], "0.000001")
            tc_pago = self.obtener_fix(fecha_pago, moneda, "MXN")

            monto_mxn_origen = a_decimal(monto_origen * tc_origen)
            monto_mxn_pago = a_decimal(monto_origen * tc_pago)
            # Para un pasivo (CxP): si pago MENOS pesos que al origen -> utilidad cambiaria (>0);
            # si pago MÁS pesos -> pérdida cambiaria (<0)
            diferencia = a_decimal(monto_mxn_origen - monto_mxn_pago)

            partidas = [
                PartidaPoliza("2100-PROVEEDORES", cargo=monto_mxn_origen, abono=Decimal("0.00"), descripcion=f"Liquidación {cxp['folio']}"),
                PartidaPoliza("1010-BANCOS", cargo=Decimal("0.00"), abono=monto_mxn_pago, descripcion=f"Pago {moneda} TC FIX {tc_pago}"),
            ]
            tipo_diferencia = "NEUTRA"
            if diferencia > Decimal("0.00"):
                tipo_diferencia = "UTILIDAD_CAMBIARIA"
                partidas.append(
                    PartidaPoliza("7010-UTILIDAD-CAMBIARIA", cargo=Decimal("0.00"), abono=diferencia, descripcion="Utilidad cambiaria realizada (RN-04)")
                )
            elif diferencia < Decimal("0.00"):
                tipo_diferencia = "PERDIDA_CAMBIARIA"
                partidas.append(
                    PartidaPoliza("7020-PERDIDA-CAMBIARIA", cargo=abs(diferencia), abono=Decimal("0.00"), descripcion="Pérdida cambiaria realizada (RN-04)")
                )

            folio_pago = f"PAG-FX-{cxp_id}-{fecha_pago}"
            cur_pago = self.conn.execute(
                """
                INSERT INTO pagos (
                    folio, tipo, referencia_id, cuenta_bancaria_id, fecha_pago,
                    moneda, tipo_cambio_pago, monto_moneda_origen, monto_mxn,
                    diferencia_cambiaria_mxn, estatus, usuario
                ) VALUES (?, 'PAGO_PROVEEDOR', ?, ?, ?, ?, ?, ?, ?, ?, 'CONFIRMADO', ?);
                """,
                (
                    folio_pago,
                    cxp_id,
                    cuenta_bancaria_id,
                    fecha_pago,
                    moneda,
                    float(tc_pago),
                    float(monto_origen),
                    float(monto_mxn_pago),
                    float(diferencia),
                    usuario,
                ),
            )
            pago_id = int(cur_pago.lastrowid)

            poliza = PolizaContable(
                folio=f"POL-{folio_pago}",
                fecha=fecha_pago,
                modulo_origen="BANCOS",
                documento_origen_tipo="PAGO",
                documento_origen_id=pago_id,
                concepto=f"Pago en {moneda} con TC FIX {tc_pago} ({tipo_diferencia})",
                usuario=usuario,
                partidas=partidas,
            )
            if poliza_validator is not None:
                poliza_validator.Validar(poliza, conn=self.conn, raise_on_error=True)
            poliza_id = persistir_poliza_contable(self.conn, poliza)

            self.conn.execute(
                "UPDATE cuentas_por_pagar SET estatus = 'PAGADA', saldo_pendiente_origen = 0 WHERE id = ?;",
                (cxp_id,),
            )
            self.conn.execute(
                "UPDATE cuentas_bancarias SET saldo = saldo - ?, version = version + 1 WHERE id = ?;",
                (float(monto_mxn_pago), cuenta_bancaria_id),
            )

            self.bitacora.registrar(
                conn=self.conn,
                usuario=usuario,
                direccion_ip=direccion_ip,
                modulo="BANCOS",
                accion="PAGO_MONEDA_EXTRANJERA",
                entidad="pagos",
                entidad_id=pago_id,
                valores_antes={"cxp_saldo_origen": str(monto_origen), "tc_origen": str(tc_origen)},
                valores_despues={
                    "cxp_estatus": "PAGADA",
                    "tc_pago": str(tc_pago),
                    "diferencia_cambiaria_mxn": str(diferencia),
                    "tipo_diferencia": tipo_diferencia,
                },
                monto=monto_mxn_pago,
            )

            uow.Commit()
            return {
                "pago_id": pago_id,
                "poliza_id": poliza_id,
                "monto_mxn_origen": str(monto_mxn_origen),
                "monto_mxn_pago": str(monto_mxn_pago),
                "diferencia_cambiaria_mxn": str(diferencia),
                "tipo_diferencia": tipo_diferencia,
            }
        except BaseException:
            uow.Rollback()
            raise


# ----------------------------------------------------------------------------
# RN-05: Servicio de Límite de Crédito (con integración a C4.5)
# ----------------------------------------------------------------------------
class CreditoService:
    """Valida límites de crédito y coordina escalamiento con Crédito y Cobranza (RN-05)."""

    ROL_AUTORIZADOR = "Crédito y Cobranza"

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def validar_venta_credito(
        self,
        cliente_id: int,
        monto_nuevo_pedido: Decimal | float | str,
        rol_autorizador: str | None = None,
        agente_riesgo: Any | None = None,
    ) -> dict[str, Any]:
        """RN-05: Bloquea ventas a crédito si saldo + nuevo pedido > límite, salvo autorización."""
        monto_dec = validar_monto_positivo(monto_nuevo_pedido, "monto_nuevo_pedido")
        cliente = self.conn.execute(
            "SELECT * FROM clientes WHERE id = ? AND activo = 1;",
            (cliente_id,),
        ).fetchone()
        if cliente is None:
            raise ErrorValidacionDominio(f"Cliente #{cliente_id} inexistente o inactivo")

        saldo_pendiente = a_decimal(cliente["saldo_pendiente"])
        limite_credito = a_decimal(cliente["limite_credito"])
        exposicion_total = a_decimal(saldo_pendiente + monto_dec)
        autorizado = rol_autorizador == self.ROL_AUTORIZADOR

        evaluacion_riesgo = None
        if agente_riesgo is not None:
            evaluacion_riesgo = agente_riesgo.evaluar_cliente(
                cliente_id=cliente_id,
                historial_pagos=float(cliente["historial_pagos"]),
                saldo_vencido=float(cliente["saldo_vencido"]),
                saldo_pendiente=float(saldo_pendiente),
                nuevo_pedido=float(monto_dec),
                limite_credito=float(limite_credito),
                dias_mora_max=int(cliente["dias_mora_max"]),
                autorizado_credito_cobranza=autorizado,
            )

        if exposicion_total > limite_credito and not autorizado:
            raise ErrorLimiteCreditoExcedido(
                f"RN-05: Venta bloqueada. Saldo pendiente (${saldo_pendiente:,.2f}) + nuevo pedido "
                f"(${monto_dec:,.2f}) = ${exposicion_total:,.2f} excede el límite de crédito "
                f"(${limite_credito:,.2f}); requiere autorización de '{self.ROL_AUTORIZADOR}'."
            )

        if evaluacion_riesgo is not None and evaluacion_riesgo.requiere_autorizacion and not autorizado:
            raise ErrorAutorizacionRequerida(
                f"RN-05: Cliente #{cliente_id} clasificado en riesgo {evaluacion_riesgo.nivel_riesgo.value}; "
                f"venta bloqueada hasta autorización de '{self.ROL_AUTORIZADOR}'.",
                regla_id="RN-05",
            )

        return {
            "aprobado": True,
            "cliente_id": cliente_id,
            "exposicion_total": str(exposicion_total),
            "limite_credito": str(limite_credito),
            "autorizado_por_excepcion": exposicion_total > limite_credito and autorizado,
            "evaluacion_riesgo": evaluacion_riesgo,
        }
