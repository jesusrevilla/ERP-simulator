from decimal import Decimal
from datetime import date
import xml.etree.ElementTree as ET
from difflib import SequenceMatcher


class LiquiGuardAgent:
    def __init__(self, saldo_caja: Decimal, umbral_similitud: float = 0.70):
        self.saldo_caja = Decimal(str(saldo_caja))
        self.umbral_similitud = umbral_similitud

    # --- FRENTE A/P: Validación XML/CFDI y Programación de Tesorería ---
    def validar_cfdi_xml(self, xml_string: str) -> dict:
        root = ET.fromstring(xml_string)
        uuid = root.attrib.get("UUID", "")
        estatus_sat = root.attrib.get("EstatusSAT", "Desconocido")
        subtotal = Decimal(root.attrib.get("SubTotal", "0.00"))
        iva = Decimal(root.attrib.get("IVA", "0.00"))
        total = Decimal(root.attrib.get("Total", "0.00"))

        if not uuid or estatus_sat != "Vigente":
            return {"aprobado": False, "motivo": f"CFDI inválido o no vigente (Estatus: {estatus_sat})"}
        if (subtotal + iva) != total:
            return {"aprobado": False, "motivo": f"Error matemático: {subtotal} + {iva} != {total}"}
        return {"aprobado": True, "uuid": uuid, "total": total}

    def programar_pagos_ap(self, facturas_ap: list[dict]) -> dict:
        ordenadas = sorted(
            facturas_ap,
            key=lambda x: (-x.get("descuento_pronto_pago", 0), x["fecha_vencimiento"])
        )
        aprobadas, diferidas = [], []
        caja_disponible = self.saldo_caja

        for f in ordenadas:
            monto = Decimal(str(f["monto"]))
            descuento = Decimal(str(f.get("descuento_pronto_pago", 0)))
            monto_neto = monto * (Decimal("1") - descuento)
            if caja_disponible >= monto_neto:
                caja_disponible -= monto_neto
                aprobadas.append({**f, "monto_pagar": monto_neto})
            else:
                diferidas.append({**f, "motivo": "Liquidez insuficiente en caja"})

        return {
            "pagos_programados": aprobadas,
            "pagos_diferidos": diferidas,
            "caja_remanente": caja_disponible
        }

    # --- FRENTE A/R: Cobranza Proactiva y Conciliación Bancaria Semántica ---
    def evaluar_cobranza_preventiva(self, facturas_ar: list[dict], fecha_actual: date) -> list[dict]:
        acciones = []
        for f in facturas_ar:
            dias_restantes = (f["vencimiento"] - fecha_actual).days
            if dias_restantes < 0:
                nivel = "ESCALAMIENTO_VENCIDA"
            elif dias_restantes <= 3:
                nivel = "ALERTA_URGENTE_3D"
            elif dias_restantes <= 7:
                nivel = "RECORDATORIO_7D"
            else:
                nivel = "EN_TIEMPO"
            acciones.append({"folio": f["folio"], "cliente": f["cliente"], "dias": dias_restantes, "accion": nivel})
        return acciones

    def conciliar_deposito_bancario(self, concepto_banco: str, monto_banco: Decimal, facturas_abiertas: list[dict]) -> dict:
        mejor_match = None
        mejor_score = 0.0

        for f in facturas_abiertas:
            if Decimal(str(f["saldo"])) != Decimal(str(monto_banco)):
                continue
            texto_factura = f"{f['cliente']} {f['folio']}".lower()
            score = SequenceMatcher(None, concepto_banco.lower(), texto_factura).ratio()
            if f["folio"].lower() in concepto_banco.lower():
                score = max(score, 0.95)
            if score > mejor_score:
                mejor_score = score
                mejor_match = f

        if mejor_match and mejor_score >= self.umbral_similitud:
            return {"conciliado": True, "folio": mejor_match["folio"], "confianza": round(mejor_score, 2)}
        return {"conciliado": False, "motivo": "Requiere revisión humana (ambigüedad o monto distinto)", "confianza": round(mejor_score, 2)}


if __name__ == "__main__":
    agente = LiquiGuardAgent(saldo_caja=Decimal("50000.00"))
    print("=== EJECUCIÓN DEMO LIQUIGUARD AI (184838) ===")
    xml_demo = '<Comprobante UUID="A1B2-C3D4-184838" EstatusSAT="Vigente" SubTotal="10000.00" IVA="1600.00" Total="11600.00" />'
    print("1. Validación CFDI:", agente.validar_cfdi_xml(xml_demo))

    pagos = agente.programar_pagos_ap([
        {"folio": "AP-01", "monto": "30000.00", "descuento_pronto_pago": 0.05, "fecha_vencimiento": date(2026, 12, 10)},
        {"folio": "AP-02", "monto": "25000.00", "descuento_pronto_pago": 0.00, "fecha_vencimiento": date(2026, 12, 5)},
    ])
    print("2. Tesorería A/P:", pagos)

    conciliacion = agente.conciliar_deposito_bancario(
        "SPEI Ensambles Bajio FAC-1848", Decimal("18500.00"),
        [{"folio": "FAC-1848", "cliente": "Ensambles Bajio", "saldo": "18500.00"}]
    )
    print("3. Conciliación A/R:", conciliacion)
