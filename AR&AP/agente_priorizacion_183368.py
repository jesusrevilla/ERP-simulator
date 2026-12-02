from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
import json
from pathlib import Path
from typing import Any, Iterable, Protocol


class CarteraTipo(str, Enum):
    AR = "AR"  # Cuentas por Cobrar (prioridad principal)
    AP = "AP"  # Cuentas por Pagar


class NivelUrgencia(str, Enum):
    CRITICA = "CRITICA"
    ALTA = "ALTA"
    MEDIA = "MEDIA"
    BAJA = "BAJA"


@dataclass
class FacturaERP:
    factura_id: str
    contraparte_id: str
    contraparte_nombre: str
    saldo_pendiente: float
    dias_de_atraso: int
    cartera: CarteraTipo = CarteraTipo.AR
    estado: str = "ABIERTA"
    orden_ref: str | None = None
    fecha_vencimiento: str | None = None
    datos_incompletos: bool = False


@dataclass
class FacturaPriorizada:
    factura: FacturaERP
    puntaje_impacto: float
    urgencia: NivelUrgencia
    alertas: list[str] = field(default_factory=list)
    escalamientos: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "factura_id": self.factura.factura_id,
            "contraparte_id": self.factura.contraparte_id,
            "contraparte_nombre": self.factura.contraparte_nombre,
            "cartera": self.factura.cartera.value,
            "saldo_pendiente": round(self.factura.saldo_pendiente, 2),
            "dias_de_atraso": self.factura.dias_de_atraso,
            "puntaje_impacto": round(self.puntaje_impacto, 2),
            "urgencia": self.urgencia.value,
            "orden_ref": self.factura.orden_ref,
            "alertas": self.alertas,
            "escalamientos": self.escalamientos,
        }


class ProveedorFacturas(Protocol):
    def obtener_facturas_abiertas(self) -> Iterable[FacturaERP]: ...


class AgentePriorizacionCobranza:
    """
    Ordena facturas abiertas priorizando cobranza (A/R) mediante:
    impacto = saldo_pendiente * max(dias_de_atraso, 0)
    """

    def __init__(
        self,
        umbral_atraso_critico: int = 60,
        umbral_saldo_critico: float = 50000.0,
        umbral_impacto_critico: float = 1_500_000.0,
        umbral_impacto_alto: float = 300_000.0,
        umbral_impacto_medio: float = 50_000.0,
        priorizar_ar_primero: bool = True,
    ) -> None:
        self.umbral_atraso_critico = umbral_atraso_critico
        self.umbral_saldo_critico = umbral_saldo_critico
        self.umbral_impacto_critico = umbral_impacto_critico
        self.umbral_impacto_alto = umbral_impacto_alto
        self.umbral_impacto_medio = umbral_impacto_medio
        self.priorizar_ar_primero = priorizar_ar_primero

    def calcular_impacto(self, factura: FacturaERP) -> float:
        saldo = max(float(factura.saldo_pendiente), 0.0)
        dias = max(int(factura.dias_de_atraso), 0)
        return saldo * dias

    def _evaluar_reglas(self, factura: FacturaERP, impacto: float) -> tuple[NivelUrgencia, list[str], list[str]]:
        alertas: list[str] = []
        escalamientos: list[str] = []

        if factura.datos_incompletos or not factura.contraparte_nombre.strip():
            escalamientos.append("Datos incompletos o sin nombre de contraparte.")
        if factura.saldo_pendiente <= 0:
            escalamientos.append("Saldo pendiente menor o igual a cero en factura abierta.")
        if factura.dias_de_atraso < 0:
            escalamientos.append("Días de atraso negativos (fecha inconsistente).")
        if factura.dias_de_atraso >= 180:
            escalamientos.append(f"Atraso extremo ({factura.dias_de_atraso} días); revisar incobrabilidad/legal.")

        if factura.cartera == CarteraTipo.AR and (
            impacto >= self.umbral_impacto_critico
            or (factura.saldo_pendiente >= self.umbral_saldo_critico and factura.dias_de_atraso >= self.umbral_atraso_critico)
        ):
            alertas.append("Cobranza crítica: alto impacto financiero y antigüedad de atraso.")

        if impacto >= self.umbral_impacto_critico:
            urgencia = NivelUrgencia.CRITICA
        elif impacto >= self.umbral_impacto_alto:
            urgencia = NivelUrgencia.ALTA
        elif impacto >= self.umbral_impacto_medio:
            urgencia = NivelUrgencia.MEDIA
        else:
            urgencia = NivelUrgencia.BAJA

        return urgencia, alertas, escalamientos

    def priorizar(self, facturas: Iterable[FacturaERP]) -> list[FacturaPriorizada]:
        items: list[FacturaPriorizada] = []
        for f in facturas:
            if f.estado.upper() not in {"ABIERTA", "PENDIENTE", "VENCIDA"}:
                continue
            impacto = self.calcular_impacto(f)
            urgencia, alertas, escalamientos = self._evaluar_reglas(f, impacto)
            items.append(
                FacturaPriorizada(
                    factura=f,
                    puntaje_impacto=impacto,
                    urgencia=urgencia,
                    alertas=alertas,
                    escalamientos=escalamientos,
                )
            )

        def clave_orden(item: FacturaPriorizada) -> tuple[Any, ...]:
            rango_cartera = 0 if (not self.priorizar_ar_primero or item.factura.cartera == CarteraTipo.AR) else 1
            return (
                rango_cartera,
                -item.puntaje_impacto,
                -item.factura.saldo_pendiente,
                -item.factura.dias_de_atraso,
                item.factura.factura_id,
            )

        return sorted(items, key=clave_orden)

    def generar_propuesta(self, facturas: Iterable[FacturaERP]) -> dict[str, Any]:
        ranking = self.priorizar(facturas)
        return {
            "generado_en": datetime.now(timezone.utc).isoformat(),
            "formula": "saldo_pendiente * dias_de_atraso",
            "requiere_confirmacion_usuario": True,
            "total_facturas": len(ranking),
            "total_escalamientos": sum(1 for r in ranking if r.escalamientos),
            "ranking": [r.to_dict() for r in ranking],
        }

    def confirmar_y_registrar_bitacora(
        self,
        propuesta: dict[str, Any],
        confirmado_por_usuario: bool,
        ruta_bitacora: str | Path,
        usuario: str = "operador_erp",
    ) -> dict[str, Any]:
        if not confirmado_por_usuario:
            raise ValueError("La propuesta requiere confirmación explícita del usuario antes de aplicarse.")

        registro = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "usuario": usuario,
            "estado_confirmacion": "CONFIRMADO",
            "formula": propuesta["formula"],
            "total_facturas": propuesta["total_facturas"],
            "ranking": propuesta["ranking"],
        }

        destino = Path(ruta_bitacora)
        destino.parent.mkdir(parents=True, exist_ok=True)
        with destino.open("a", encoding="utf-8") as fp:
            fp.write(json.dumps(registro, ensure_ascii=False) + "\n")

        return registro