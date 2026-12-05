"""Pruebas de integración del ItemMaster Guardian contra PostgreSQL (datos semilla)."""

import json

import pytest


def test_salida_valida_se_ejecuta_y_descuenta_stock(guardian):
    r = guardian.validar_movimiento("SALIDA", "GPU-RTX", 3, "ALM-PROD", ejecutar=True)
    assert r["decision"] == "PROCESADO" and r["fin"] == "Fin Procesado"
    assert r["stock_origen_antes"] == 8 and r["stock_origen_despues"] == 5


def test_salida_de_suspendido_rechazada(guardian):
    r = guardian.validar_movimiento("SALIDA", "PSU-650W", 1, "ALM-MP", ejecutar=True)
    assert r["decision"] == "RECHAZADO" and "no bloqueado" in r["motivos"]
    assert guardian.repo.stock_at("PSU-650W", "ALM-MP") == 6


def test_cero_inventario_negativo(guardian):
    r = guardian.validar_movimiento("SALIDA", "SSD-1TB-NVME", 50, "ALM-PROD", ejecutar=True)
    assert r["decision"] == "RECHAZADO" and r["regla_bpmn"] == "Cero Inventario Negativo"


def test_transferencia_a_almacen_inactivo(guardian):
    r = guardian.validar_movimiento("TRANSFERENCIA", "CPU-RYZEN-7", 10, "ALM-MP", "ALM-OLD", ejecutar=True)
    assert r["decision"] == "RECHAZADO" and r["motivos"] == ["almacén destino activo"]


def test_transferencia_valida_mueve_ambos_saldos(guardian):
    r = guardian.validar_movimiento("TRANSFERENCIA", "CPU-RYZEN-7", 10, "ALM-MP", "ALM-PROD", ejecutar=True)
    assert r["decision"] == "PROCESADO"
    assert r["stock_origen_despues"] == 20 and r["stock_destino_despues"] == 68


def test_compra_de_obsoleto_bloqueada(guardian):
    assert guardian.validar_orden("COMPRA", "GPU-RTX-3060", 5)["decision"] == "RECHAZADA"
    assert guardian.validar_orden("COMPRA", "SSD-2TB-NVME", 5)["motivos"] == ["proveedor aprobado"]
    assert guardian.validar_orden("COMPRA", "CPU-RYZEN-7", 5)["decision"] == "APROBADA"


def test_produccion_explota_bom_y_detecta_faltantes(guardian):
    r = guardian.validar_orden("PRODUCCION", "PC-GAMING-01", 20)
    assert r["decision"] == "APROBADA_CON_FALTANTES"
    assert r["explosion_dfs"]["RAM-16GB-DDR5"] == 40 and r["explosion_dfs"]["PASTA-TERM"] == 80
    assert {f["sku"] for f in r["faltantes"]} == {"GPU-RTX", "RAM-16GB-DDR5", "SSD-1TB-NVME"}


def test_no_obsoletar_componente_con_dependencias(guardian):
    r = guardian.cambiar_estado("MB-B650", "Obsoleto", "prueba")
    assert r["decision"] == "RECHAZADO"
    assert {d["sku"] for d in r["dependencias_dfs"]} == {"SUB-MB-PREP", "PC-GAMING-01", "PC-GAMING-PRO"}
    assert guardian.repo.items()["MB-B650"]["status"] == "Activo"
    alerts = guardian.repo.rows("SELECT AlertType FROM Guardian_Alert WHERE Status = 'ABIERTA'")
    assert {"alerttype": "DEPENDENCIA_BOM"} in alerts


def test_obsoletar_con_sustituto_reemplaza_en_bom_y_permite_activar(guardian):
    assert guardian.cambiar_estado("PC-GAMING-PRO", "Activo", "liberar")["decision"] == "RECHAZADO"
    r = guardian.cambiar_estado("PSU-650W", "Obsoleto", "falla", sustituto="PSU-750W", aplicar_sustituto=True)
    assert r["decision"] == "APROBADO" and r["boms_reemplazo"] == ["PC-GAMING-PRO"]
    assert ("PC-GAMING-PRO", "PSU-750W", 1.0) in guardian.repo.bom_edges()
    # la BOM obsoleta no se toca
    assert ("PC-GAMING-LITE", "PSU-650W", 1.0) in guardian.repo.bom_edges()
    assert guardian.cambiar_estado("PC-GAMING-PRO", "Activo", "liberar")["decision"] == "APROBADO"
    log = guardian.repo.rows("SELECT ToStatus FROM Item_Lifecycle_Log ORDER BY LogID")
    assert [r["tostatus"] for r in log] == ["Obsoleto", "Activo"]


def test_transicion_invalida(guardian):
    r = guardian.cambiar_estado("GPU-RTX-3060", "Activo", "reactivar")
    assert r["decision"] == "RECHAZADO" and "no permitida" in r["motivos"][0]


def test_bom_rechaza_ciclo_y_componente_obsoleto(guardian):
    r = guardian.vincular_bom("SUB-MB-PREP", "PC-GAMING-01", 1)
    assert r["decision"] == "RECHAZADO" and r["ciclo"] == ["SUB-MB-PREP", "PC-GAMING-01", "SUB-MB-PREP"]
    assert guardian.vincular_bom("PC-GAMING-01", "GPU-RTX-3060", 1)["decision"] == "RECHAZADO"
    assert guardian.vincular_bom("PC-GAMING-PRO", "PASTA-TERM", 2)["decision"] == "APROBADO"


def test_trigger_de_bd_tambien_bloquea_ciclos(guardian):
    import psycopg2
    with pytest.raises(psycopg2.Error, match="BomCycle"):
        guardian.repo.insert_bom("SUB-MB-PREP", "PC-GAMING-01", 1)
    guardian.repo.conn.rollback()


def test_hill_climbing_persiste_umbrales(guardian):
    rows = {r["sku"]: r for r in guardian.optimizar_umbrales()}
    gpu = rows["GPU-RTX"]
    assert gpu["costo_nuevo"] <= gpu["costo_anterior"] and gpu["fill_rate_nuevo"] == 1.0
    item = guardian.repo.items()["GPU-RTX"]
    assert float(item["reorder_point"]) == gpu["rop_nuevo"] and float(item["early_warning"]) == gpu["ewt_nuevo"]
    assert guardian.repo.rows("SELECT COUNT(*) AS n FROM Item_Policy_History")[0]["n"] == len(
        [r for r in rows.values() if "rop_nuevo" in r])


def test_proveedor_con_mas_lead_time_sube_el_punto_de_reorden(guardian):
    guardian.optimizar_umbrales(["GPU-RTX"])
    before = float(guardian.repo.items()["GPU-RTX"]["reorder_point"])
    r = guardian.vincular_proveedor("GPU-RTX", "SUP-NVIDIA", 28, 5, True)
    assert r["reoptimizacion"]["rop_nuevo"] > before


def test_monitoreo_genera_alertas_por_nivel(guardian):
    alerts = {a["sku"]: a["tipo"] for a in guardian.monitorear_stock()}
    assert alerts == {"GPU-RTX": "PUNTO_REORDEN", "SSD-1TB-NVME": "PUNTO_REORDEN",
                      "RAM-16GB-DDR5": "ALERTA_TEMPRANA", "PASTA-TERM": "ALERTA_TEMPRANA"}
    guardian.validar_movimiento("SALIDA", "GPU-RTX", 8, "ALM-PROD", ejecutar=True)
    assert {a["sku"]: a["tipo"] for a in guardian.monitorear_stock()}["GPU-RTX"] == "CERO_CRITICO"


def test_auditoria_detecta_estructura_con_componente_suspendido(guardian):
    out = guardian.auditar_estructuras()
    assert out["ciclos"] == []
    bad = {e["sku"]: [c["sku"] for c in e["componentes"]] for e in out["estructuras_con_componentes_bloqueados"]}
    assert bad == {"PC-GAMING-PRO": ["PSU-650W"]}


def test_bitacora(guardian):
    guardian.validar_orden("COMPRA", "GPU-RTX-3060", 1)
    last = json.loads(guardian.audit.path.read_text(encoding="utf-8").splitlines()[-1])
    assert last["agent"] == "itemmaster-guardian-185348" and last["decision"] == "RECHAZADA"
