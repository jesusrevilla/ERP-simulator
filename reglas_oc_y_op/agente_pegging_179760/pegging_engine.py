from datetime import datetime
from typing import Dict, Any, List


def validarIntegridadInventario(material: Dict[str, Any], cantidadRequerida: float) -> None:
    """Garantiza las reglas de integridad del módulo: sin stock negativo ni sobre-reserva."""
    stockFisico = material["stock_fisico"]
    stockReservado = material["stock_reservado"]

    if stockFisico < 0 or stockReservado < 0:
        raise ValueError("El stock físico y reservado no pueden ser negativos.")
    if stockReservado > stockFisico:
        raise ValueError("El stock reservado no puede superar al stock físico.")
    if cantidadRequerida <= 0:
        raise ValueError("La cantidad requerida debe ser mayor a cero.")


def ejecutarPlanReasignacion(
    opCritica: Dict[str, Any],
    material: Dict[str, Any],
    reservasActivas: List[Dict[str, Any]],
    ocsEnTransito: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Motor de reglas y planeación para Order Pegging y reasignación por prioridad."""
    consumoPorUnidad = opCritica["consumoPorUnidad"]
    cantidadAFabricar = opCritica["cantidadAFabricar"]
    cantidadRequerida = round(consumoPorUnidad * cantidadAFabricar, 2)

    validarIntegridadInventario(material, cantidadRequerida)

    stockLibre = round(material["stock_fisico"] - material["stock_reservado"], 2)
    asignadoDesdeLibre = min(stockLibre, cantidadRequerida)
    faltante = round(cantidadRequerida - asignadoDesdeLibre, 2)

    reasignaciones: List[Dict[str, Any]] = []
    conflictoPrioridad = False

    if faltante > 0:
        for reserva in reservasActivas:
            if (
                reserva["id"] != opCritica["idOPCritica"]
                and reserva["estado"] == "Planeada"
                and reserva["prioridad"] <= opCritica["prioridad"]
                and reserva["cantidad_reservada"] > 0
            ):
                conflictoPrioridad = True

        candidatas = [
            r for r in reservasActivas
            if r["id"] != opCritica["idOPCritica"]
            and r["estado"] == "Planeada"
            and r["prioridad"] > opCritica["prioridad"]
            and r["cantidad_reservada"] > 0
        ]
        candidatas.sort(
            key=lambda x: (x["prioridad"], x["fecha_compromiso"]),
            reverse=True,
        )

        for donante in candidatas:
            if faltante <= 0:
                break
            transferencia = min(donante["cantidad_reservada"], faltante)
            reasignaciones.append({
                "opOrigen": donante["id"],
                "prioridadOrigen": donante["prioridad"],
                "cantidadTransferida": round(transferencia, 2),
                "reservaRestanteOrigen": round(donante["cantidad_reservada"] - transferencia, 2),
            })
            faltante = round(faltante - transferencia, 2)

    totalReasignado = round(sum(r["cantidadTransferida"] for r in reasignaciones), 2)
    totalCubierto = round(asignadoDesdeLibre + totalReasignado, 2)

    loteInmediato = int(totalCubierto // consumoPorUnidad)
    lotePendiente = round(cantidadAFabricar - loteInmediato, 2)
    requiereSplitting = faltante > 0 and loteInmediato > 0

    fechaCompromisoOP = datetime.strptime(opCritica["fechaCompromiso"], "%Y-%m-%d")
    ocVinculada = None
    accionAprovisionamiento = "NINGUNA"

    if faltante > 0:
        ocsValidas = [
            oc for oc in ocsEnTransito
            if oc["estado"] in ("Pendiente", "Parcialmente Recibida")
            and oc["cantidad_pendiente"] > 0
        ]
        ocsValidas.sort(key=lambda x: x["fecha_estimada_llegada"])

        if ocsValidas:
            ocSeleccionada = ocsValidas[0]
            fechaLlegadaOC = datetime.strptime(
                ocSeleccionada["fecha_estimada_llegada"], "%Y-%m-%d"
            )
            llegaTarde = fechaLlegadaOC > fechaCompromisoOP
            ocVinculada = {
                "idOC": ocSeleccionada["id"],
                "cantidadPendienteOC": ocSeleccionada["cantidad_pendiente"],
                "fechaEstimadaLlegada": ocSeleccionada["fecha_estimada_llegada"],
                "requiereExpediting": llegaTarde,
            }
            if ocSeleccionada["cantidad_pendiente"] < faltante:
                accionAprovisionamiento = "EXPEDITING_Y_COMPRA_EMERGENTE" if llegaTarde else "COMPRA_EMERGENTE"
            else:
                accionAprovisionamiento = "EXPEDITING_OC" if llegaTarde else "VINCULAR_OC_EN_TIEMPO"
        else:
            accionAprovisionamiento = "COMPRA_EMERGENTE"

    if faltante == 0:
        estadoPlan = "CUBIERTA_POR_REASIGNACION" if totalReasignado > 0 else "CUBIERTA_CON_STOCK_LIBRE"
    elif requiereSplitting:
        estadoPlan = "PROPUESTA_ORDER_SPLITTING"
    else:
        estadoPlan = "BLOQUEADA_REQUIERE_APROVISIONAMIENTO"

    return {
        "idOPCritica": opCritica["idOPCritica"],
        "idMaterial": material["id"],
        "cantidadRequerida": cantidadRequerida,
        "asignadoDesdeStockLibre": asignadoDesdeLibre,
        "totalReasignado": totalReasignado,
        "totalCubierto": totalCubierto,
        "faltanteRestante": faltante,
        "estadoPlan": estadoPlan,
        "reasignaciones": reasignaciones,
        "orderSplitting": {
            "requiereSplitting": requiereSplitting,
            "loteInmediatoUnidades": loteInmediato,
            "lotePendienteUnidades": lotePendiente,
        },
        "peggingOC": ocVinculada,
        "accionAprovisionamiento": accionAprovisionamiento,
        "alertaConflictoPrioridad": conflictoPrioridad,
    }
