"""
Agente de Monitoreo y Alertas de Caducidad de Lotes
Matrícula: 181653
"""

import json
import sys
from datetime import datetime, date
from pathlib import Path


def cargar_mensajes(ruta):
    """Carga todos los mensajes del archivo eventos.json."""
    with open(ruta, encoding="utf-8") as archivo:
        datos = json.load(archivo)

    mensajes = []
    for linea in datos["isa_95_hierarchy"]["manufacturing_lines"]:
        for maquina in linea["machines"]:
            for paso in maquina["sequence_activities"]:
                for mensaje in paso.get("messages", []):
                    mensajes.append({
                        **mensaje,
                        "line_id": linea["line_id"],
                        "step_code": paso["step_code"]
                    })
    return mensajes


def tipo_evento(mensaje):
    return mensaje["payload"].get("operation") or mensaje["step_code"]


def evaluar_caducidad(expiry_date_str, fecha_referencia=None):
    """
    Evalúa el estado de caducidad de un lote.
    Retorna decision, motivo y accion_sugerida.
    """
    if not expiry_date_str:
        return {
            "decision": "REVISAR",
            "motivo": "No se proporcionó fecha de caducidad",
            "accion_sugerida": "Completar la trazabilidad del lote"
        }

    try:
        fecha_caducidad = date.fromisoformat(expiry_date_str)
    except ValueError:
        return {
            "decision": "REVISAR",
            "motivo": "Formato de fecha de caducidad inválido",
            "accion_sugerida": "Corregir el formato de la fecha (YYYY-MM-DD)"
        }

    hoy = fecha_referencia or date.today()
    dias_restantes = (fecha_caducidad - hoy).days

    if dias_restantes < 0:
        return {
            "decision": "BLOQUEAR",
            "motivo": f"Lote vencido hace {abs(dias_restantes)} días",
            "accion_sugerida": "Marcar como no disponible y escalar a Calidad",
            "dias_restantes": dias_restantes
        }
    elif dias_restantes <= 7:
        return {
            "decision": "ALERTA_ROJA",
            "motivo": f"El lote vence en {dias_restantes} días",
            "accion_sugerida": "Revisar urgentemente o bloquear preventivamente",
            "dias_restantes": dias_restantes
        }
    elif dias_restantes <= 30:
        return {
            "decision": "ALERTA_AMARILLA",
            "motivo": f"El lote vence en {dias_restantes} días",
            "accion_sugerida": "Priorizar salida aplicando FEFO",
            "dias_restantes": dias_restantes
        }
    else:
        return {
            "decision": "OK",
            "motivo": f"Caducidad lejana ({dias_restantes} días restantes)",
            "accion_sugerida": "Sin acción requerida",
            "dias_restantes": dias_restantes
        }


def respuesta(mensaje, evaluacion, **extra):
    """Construye la retroalimentación estructurada."""
    resultado = {
        "msg_id": mensaje["msg_id"],
        "step_code": mensaje["step_code"],
        "evento": tipo_evento(mensaje),
        "decision": evaluacion["decision"],
        "motivo": evaluacion["motivo"],
        "accion_sugerida": evaluacion["accion_sugerida"]
    }
    if "dias_restantes" in evaluacion:
        resultado["dias_restantes"] = evaluacion["dias_restantes"]
    resultado.update(extra)
    return resultado


class AgenteCaducidades:
    def __init__(self):
        self.lotes_procesados = []

    def atender(self, mensaje):
        """Atiende un mensaje. Solo procesa CAPTURE_TRACEABILITY."""
        if tipo_evento(mensaje) != "CAPTURE_TRACEABILITY":
            return None

        payload = mensaje["payload"]
        batch_id = payload.get("batch_id")
        expiry_date = payload.get("expiry_date")

        evaluacion = evaluar_caducidad(expiry_date)

        resultado = respuesta(
            mensaje,
            evaluacion,
            batch_id=batch_id,
            expiry_date=expiry_date
        )

        self.lotes_procesados.append(resultado)
        return resultado


def main():
    ruta = sys.argv[1] if len(sys.argv) > 1 else "eventos.json"

    if not Path(ruta).exists():
        print(f"Error: No se encontró el archivo {ruta}")
        sys.exit(1)

    mensajes = cargar_mensajes(ruta)
    agente = AgenteCaducidades()

    print("=== Agente de Monitoreo de Caducidades ===\n")

    for mensaje in mensajes:
        resultado = agente.atender(mensaje)
        if resultado:
            print(json.dumps(resultado, ensure_ascii=False, indent=2))
            print()

    if not agente.lotes_procesados:
        print("No se encontraron eventos de trazabilidad (CAPTURE_TRACEABILITY).")


if __name__ == "__main__":
    main()
