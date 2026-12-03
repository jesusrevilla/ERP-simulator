"""Modelos de dominio, excepciones transaccionales y utilidades del módulo de integridad.

Autoría: 182078
Trazabilidad:
    - RF-01..RF-05: Excepciones y estructuras para atomicidad, concurrencia, bitácora,
      idempotencia y cancelación inversa.
    - RN-01..RN-05: Validadores de dominio, tipos monetarios exactos (`Decimal`) y RFC 12/13.
    - RNF-01..RNF-03: Parámetros operativos de rendimiento, failover y RPO.
"""

from __future__ import annotations

import importlib.util
import json
import logging
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation as DecimalInvalidOperation, ROUND_HALF_UP
from enum import Enum
from pathlib import Path
from types import ModuleType
from typing import Any


BASE_DIR_INTEGRIDAD: Path = Path(__file__).resolve().parent
SCHEMA_SQLITE_PATH: Path = BASE_DIR_INTEGRIDAD / "schema_integridad_sqlite-182078.sql"
SCHEMA_POSTGRES_PATH: Path = BASE_DIR_INTEGRIDAD / "schema_integridad_postgres-182078.sql"

_RFC_MORAL_RE = re.compile(r"^[A-Z&Ñ]{3}\d{6}[A-Z0-9]{3}$")
_RFC_FISICA_RE = re.compile(r"^[A-Z&Ñ]{4}\d{6}[A-Z0-9]{3}$")


def cargar_modulo_182078(nombre_archivo: str, directorio: Path | None = None) -> ModuleType:
    """Carga un módulo Python con sufijo `-182078` usando importlib con caché en sys.modules."""
    carpeta = directorio or BASE_DIR_INTEGRIDAD
    ruta = (carpeta / nombre_archivo).resolve()
    if not ruta.exists():
        raise FileNotFoundError(f"Módulo requerido no encontrado: {ruta}")

    nombre_canonico = f"erp_integridad_{ruta.stem.replace('-', '_')}"
    if nombre_canonico in sys.modules:
        return sys.modules[nombre_canonico]

    spec = importlib.util.spec_from_file_location(nombre_canonico, ruta)
    if spec is None or spec.loader is None:
        raise ImportError(f"No fue posible construir spec de carga para {ruta}")

    modulo = importlib.util.module_from_spec(spec)
    sys.modules[nombre_canonico] = modulo
    spec.loader.exec_module(modulo)
    return modulo


class _FormateadorJSON(logging.Formatter):
    """Formateador estructurado en JSON para trazabilidad operativa y forense."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "nivel": record.levelname,
            "logger": record.name,
            "mensaje": record.getMessage(),
        }
        extra_datos = getattr(record, "datos", None)
        if isinstance(extra_datos, dict):
            payload["datos"] = extra_datos
        return json.dumps(payload, ensure_ascii=False, default=str)


def configurar_logger(nombre: str = "erp.integridad.182078") -> logging.Logger:
    """Devuelve un logger con salida estructurada JSON sin duplicar handlers."""
    logger = logging.getLogger(nombre)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(_FormateadorJSON())
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
    return logger


def utc_now_iso() -> str:
    """Marca de tiempo del servidor en formato ISO-8601 UTC."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def a_decimal(valor: Decimal | int | float | str, decimales: str = "0.01") -> Decimal:
    """Convierte cualquier valor numérico a Decimal exacto con redondeo financiero."""
    try:
        dec = valor if isinstance(valor, Decimal) else Decimal(str(valor))
    except (DecimalInvalidOperation, ValueError, TypeError) as exc:
        raise ErrorValidacionDominio(f"Importe numérico inválido: {valor!r}") from exc
    if not dec.is_finite():
        raise ErrorValidacionDominio(f"Importe no finito: {valor!r}")
    return dec.quantize(Decimal(decimales), rounding=ROUND_HALF_UP)


# ----------------------------------------------------------------------------
# Enumeraciones de dominio y niveles de aislamiento
# ----------------------------------------------------------------------------
class NivelAislamiento(str, Enum):
    """Niveles de aislamiento exigidos por Integridad de Datos."""

    SERIALIZABLE = "SERIALIZABLE"
    REPEATABLE_READ = "REPEATABLE READ"
    READ_COMMITTED = "READ COMMITTED"


class TipoPersona(str, Enum):
    """Clasificación fiscal para validación de RFC (12 Moral / 13 Física)."""

    MORAL = "MORAL"
    FISICA = "FISICA"


class EstadoSaga(str, Enum):
    """Estados finitos del Agente Orquestador de Compensaciones (Patrón Saga)."""

    INICIADA = "iniciada"
    COBRADA = "cobrada"
    REGISTRADA = "registrada"
    COMPLETADA = "completada"
    COMPENSANDO = "compensando"
    REVERTIDA = "revertida"
    FALLIDA = "fallida"


class NivelRiesgoCredito(str, Enum):
    """Categorías de riesgo del Agente de Riesgo de Crédito (Árbol C4.5)."""

    BAJO = "BAJO"
    MEDIO = "MEDIO"
    ALTO = "ALTO"


class SeveridadAlerta(str, Enum):
    """Severidad de alertas emitidas por los agentes de vigilancia."""

    BAJA = "BAJA"
    MEDIA = "MEDIA"
    ALTA = "ALTA"
    CRITICA = "CRITICA"


# ----------------------------------------------------------------------------
# Jerarquía de Excepciones Transaccionales (con IDs de trazabilidad)
# ----------------------------------------------------------------------------
class ErrorIntegridadERP(Exception):
    """Excepción base de integridad transaccional y reglas de negocio."""

    def __init__(self, mensaje: str, codigo: str = "ERR-INTEGRIDAD", regla_id: str = "") -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.codigo = codigo
        self.regla_id = regla_id


class ErrorTransaccionAtomica(ErrorIntegridadERP):
    """RF-01: Error de atomicidad que provoca ROLLBACK total."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje, codigo="ERR-RF01-ATOMICIDAD", regla_id="RF-01")


class ErrorConcurrencia(ErrorIntegridadERP):
    """RF-02 / TU-04: Conflicto de versión optimista o bloqueo simultáneo."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje, codigo="ERR-RF02-CONCURRENCIA", regla_id="RF-02")


class ErrorDeadlockDetectado(ErrorConcurrencia):
    """RF-02: Interbloqueo detectado en grafo de espera mediante DFS."""

    def __init__(self, mensaje: str, transaccion_abortada: str, ciclo: list[str]) -> None:
        super().__init__(mensaje)
        self.codigo = "ERR-RF02-DEADLOCK"
        self.transaccion_abortada = transaccion_abortada
        self.ciclo = ciclo


class ErrorBitacoraInmutable(ErrorIntegridadERP):
    """RF-03: Intento prohibido de modificar o borrar la bitácora."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje, codigo="ERR-RF03-BITACORA", regla_id="RF-03")


class ErrorIdempotenciaReintento(ErrorIntegridadERP):
    """RF-04: Error al gestionar cola de reintentos o clave de idempotencia."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje, codigo="ERR-RF04-REINTENTO", regla_id="RF-04")


class ErrorDocumentoInmutable(ErrorIntegridadERP):
    """RF-05: Intento prohibido de eliminar físicamente un documento confirmado."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje, codigo="ERR-RF05-DOCUMENTO-INMUTABLE", regla_id="RF-05")


class ErrorPolizaDescuadrada(ErrorIntegridadERP):
    """RN-01 / TU-03: Suma de cargos distinta a suma de abonos."""

    def __init__(self, diferencia: Decimal) -> None:
        dif_fmt = a_decimal(abs(diferencia))
        mensaje = f"Póliza descuadrada por ${dif_fmt:,.2f}"
        super().__init__(mensaje, codigo="ERR-RN01-POLIZA-DESCUADRADA", regla_id="RN-01")
        self.diferencia = dif_fmt


class ErrorCuentaInactiva(ErrorIntegridadERP):
    """RN-01 / Validador de pólizas: Cuenta contable inexistente o inactiva."""

    def __init__(self, cuenta: str) -> None:
        super().__init__(
            f"Cuenta contable inexistente o inactiva: {cuenta}",
            codigo="ERR-RN01-CUENTA-INACTIVA",
            regla_id="RN-01",
        )
        self.cuenta = cuenta


class ErrorExistenciaInsuficiente(ErrorIntegridadERP):
    """RN-02 / TF-02: Existencia disponible insuficiente para confirmar pedido."""

    def __init__(self, mensaje: str = "Existencia insuficiente") -> None:
        super().__init__(mensaje, codigo="ERR-RN02-EXISTENCIA", regla_id="RN-02")


class ErrorPeriodoCerrado(ErrorIntegridadERP):
    """RN-03: Movimiento rechazado por corresponder a un periodo contable cerrado."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje, codigo="ERR-RN03-PERIODO-CERRADO", regla_id="RN-03")


class ErrorTipoCambioNoDisponible(ErrorIntegridadERP):
    """RN-04: Tipo de cambio FIX de Banxico no registrado para la fecha."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje, codigo="ERR-RN04-FIX", regla_id="RN-04")


class ErrorLimiteCreditoExcedido(ErrorIntegridadERP):
    """RN-05: Saldo pendiente + nuevo pedido supera el límite de crédito."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje, codigo="ERR-RN05-CREDITO", regla_id="RN-05")


class ErrorAutorizacionRequerida(ErrorIntegridadERP):
    """RN-02 / RN-03 / RN-05: Operación sensible requiere autorización de rol superior."""

    def __init__(self, mensaje: str, regla_id: str = "RN-05") -> None:
        super().__init__(mensaje, codigo="ERR-AUTORIZACION", regla_id=regla_id)


class ErrorValidacionDominio(ErrorIntegridadERP):
    """Integridad de datos: Violación de restricciones de dominio (RFC, > 0, etc.)."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje, codigo="ERR-DOMINIO", regla_id="INT-DOMINIO")


# ----------------------------------------------------------------------------
# Validadores de Dominio (Integridad de Datos)
# ----------------------------------------------------------------------------
def validar_rfc(rfc: str, tipo_persona: str | TipoPersona) -> str:
    """Valida formato estricto de RFC: 12 caracteres persona moral, 13 persona física."""
    rfc_norm = str(rfc).strip().upper()
    tipo = tipo_persona.value if isinstance(tipo_persona, TipoPersona) else str(tipo_persona).strip().upper()

    if tipo == "MORAL":
        if len(rfc_norm) != 12 or not _RFC_MORAL_RE.match(rfc_norm):
            raise ErrorValidacionDominio(
                f"RFC inválido para persona moral (se requieren 12 caracteres válidos): {rfc_norm!r}"
            )
        fecha_str = rfc_norm[3:9]
    elif tipo == "FISICA":
        if len(rfc_norm) != 13 or not _RFC_FISICA_RE.match(rfc_norm):
            raise ErrorValidacionDominio(
                f"RFC inválido para persona física (se requieren 13 caracteres válidos): {rfc_norm!r}"
            )
        fecha_str = rfc_norm[4:10]
    else:
        raise ErrorValidacionDominio(f"Tipo de persona inválido (use MORAL o FISICA): {tipo!r}")

    mes = int(fecha_str[2:4])
    dia = int(fecha_str[4:6])
    if not (1 <= mes <= 12 and 1 <= dia <= 31):
        raise ErrorValidacionDominio(f"Fecha embebida inválida en RFC: {rfc_norm!r}")
    return rfc_norm


def validar_cantidad_positiva(cantidad: int, nombre: str = "cantidad") -> int:
    """Valida que una cantidad sea entero estrictamente mayor a cero."""
    if type(cantidad) is not int or cantidad <= 0:
        raise ErrorValidacionDominio(f"{nombre} debe ser entero mayor a cero; recibido: {cantidad!r}")
    return cantidad


def validar_monto_positivo(monto: Decimal | int | float | str, nombre: str = "monto") -> Decimal:
    """Valida que un precio/monto sea finito y estrictamente mayor a cero."""
    dec = a_decimal(monto)
    if dec <= Decimal("0.00"):
        raise ErrorValidacionDominio(f"{nombre} debe ser mayor a cero; recibido: {dec}")
    return dec


# ----------------------------------------------------------------------------
# Modelos de Datos (Dataclasses tipadas)
# ----------------------------------------------------------------------------
@dataclass(frozen=True)
class PartidaPoliza:
    """Línea individual de cargo o abono dentro de una póliza contable (RN-01)."""

    cuenta_codigo: str
    cargo: Decimal = Decimal("0.00")
    abono: Decimal = Decimal("0.00")
    descripcion: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "cargo", a_decimal(self.cargo))
        object.__setattr__(self, "abono", a_decimal(self.abono))


@dataclass
class PolizaContable:
    """Póliza contable completa sujeta a validación por encadenamiento hacia adelante."""

    folio: str
    fecha: str
    modulo_origen: str
    concepto: str
    partidas: list[PartidaPoliza]
    documento_origen_tipo: str = "OPERACION"
    documento_origen_id: int | None = None
    usuario: str = "sistema"
    es_ajuste: bool = False
    rol_autorizador: str | None = None
    autorizado_por: str | None = None
    periodo_objetivo: str | None = None

    @property
    def periodo(self) -> str:
        return self.periodo_objetivo or self.fecha[:7]

    @property
    def total_cargos(self) -> Decimal:
        return sum((p.cargo for p in self.partidas), Decimal("0.00"))

    @property
    def total_abonos(self) -> Decimal:
        return sum((p.abono for p in self.partidas), Decimal("0.00"))


@dataclass(frozen=True)
class PartidaRecepcion:
    """Partida de mercancía dentro de una recepción de compra (RF-01 / TU-01)."""

    producto_id: int
    cantidad: int
    costo_unitario: Decimal

    def __post_init__(self) -> None:
        validar_cantidad_positiva(self.cantidad, "cantidad")
        object.__setattr__(self, "costo_unitario", validar_monto_positivo(self.costo_unitario, "costo_unitario"))

    @property
    def subtotal(self) -> Decimal:
        return a_decimal(self.costo_unitario * self.cantidad)


@dataclass
class RecepcionCompra:
    """Documento de recepción de compra para ejecución atómica multi-tabla (RF-01)."""

    folio: str
    proveedor_id: int
    fecha: str
    partidas: list[PartidaRecepcion]
    usuario: str
    moneda: str = "MXN"
    tipo_cambio: Decimal = Decimal("1.00")
    orden_compra_id: int | None = None
    cfdi_recibido: bool = True
    cuenta_inventario: str = "1150-INVENTARIO"
    cuenta_proveedores: str = "2100-PROVEEDORES"

    @property
    def total(self) -> Decimal:
        return sum((p.subtotal for p in self.partidas), Decimal("0.00"))


@dataclass(frozen=True)
class ResultadoValidacionPoliza:
    """Resultado trazable del motor de inferencia con encadenamiento hacia adelante."""

    valida: bool
    error: str | None = None
    regla_fallida: str | None = None
    diferencia: Decimal = Decimal("0.00")
    reglas_disparadas: list[str] = field(default_factory=list)
    hechos_inferidos: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ResultadoReservaStock:
    """Resultado de una reserva de existencias con control de versión (RF-02 / TU-04)."""

    producto_id: int
    cantidad_reservada: int
    version_anterior: int
    version_nueva: int
    existencia_fisica: int
    existencia_apartada: int
    existencia_disponible: int


@dataclass(frozen=True)
class ResultadoReintento:
    """Resultado idempotente de ejecución en la cola de reintentos (RF-04 / TU-05)."""

    idempotency_key: str
    servicio_externo: str
    estado: str
    duplicado_evitado: bool
    intentos_realizados: int
    esperas_segundos: list[float]
    respuesta: dict[str, Any]
    cfdi_uuid: str | None = None


@dataclass
class ResultadoSaga:
    """Estado final y bitácora de transiciones del patrón Saga (RF-01 / TF-03)."""

    saga_id: str
    estado_final: EstadoSaga
    historial_estados: list[str]
    pasos_ejecutados: list[str]
    pasos_compensados: list[str]
    duracion_compensacion_seg: float
    error: str | None = None
    datos_salida: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AlertaIntegridad:
    """Alerta generada por los agentes inteligentes hacia Auditor o Sistemas."""

    agente: str
    severidad: SeveridadAlerta
    destinatario: str
    codigo: str
    referencia: str
    mensaje: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class SugerenciaOrdenCompra:
    """Recomendación de reabastecimiento producida por Holt-Winters (RN-02)."""

    producto_id: int
    sku: str
    existencia_disponible: int
    demanda_pronosticada: float
    stock_seguridad: int
    cantidad_sugerida: int
    pronostico_por_periodo: list[float]
    motivo: str


@dataclass(frozen=True)
class ResultadoRiesgoCredito:
    """Clasificación de riesgo crediticio mediante Árbol de Decisión C4.5 (RN-05)."""

    cliente_id: int
    nivel_riesgo: NivelRiesgoCredito
    decision: str  # APROBAR | ESCALAR_AUTORIZACION | BLOQUEAR
    requiere_autorizacion: bool
    ruta_decision: list[str]
    motivo: str


@dataclass(frozen=True)
class ResultadoConciliacionLote:
    """Resultado de conciliación nocturna por suma de verificación SHA-256."""

    lote_id: str
    fecha_corte: str
    dominio: str
    conciliado: bool
    hash_movimientos_sha256: str
    hash_saldos_sha256: str
    total_movimientos: Decimal
    total_saldos: Decimal
    discrepancias: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class PoliticasRNF:
    """Parámetros de cumplimiento para RNF-01, RNF-02 y RNF-03."""

    latencia_maxima_segundos: float = 2.0  # RNF-01: < 2s
    usuarios_simultaneos_objetivo: int = 300  # RNF-01: 300 usuarios
    failover_automatico_habilitado: bool = True  # RNF-02: replicación + failover
    modo_replicacion_bd: str = "streaming_sync_standby"  # RNF-02
    respaldo_completo_frecuencia_horas: int = 24  # RNF-03: respaldo completo diario
    respaldo_wal_intervalo_minutos: int = 15  # RNF-03: log de transacciones cada 15 min
    rpo_maximo_minutos: int = 15  # RNF-03: pérdida máxima 15 min
    umbral_compensacion_saga_segundos: float = 300.0  # TF-03: < 5 minutos
