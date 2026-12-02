from itemmaster_guardian_185003 import ItemMasterGuardian


def test_transaccion_valida_sku_activo():
    agente = ItemMasterGuardian()
    valido, msg = agente.validar_transaccion_model_checking("MB-B650", 2)
    assert valido is True
    assert "[OK]" in msg


def test_transaccion_dispara_alerta_temprana():
    agente = ItemMasterGuardian()
    valido, msg = agente.validar_transaccion_model_checking("CPU-RYZEN-7", 2)
    assert valido is True
    assert "ALERTA TEMPRANA" in msg


def test_bloqueo_sku_obsoleto():
    agente = ItemMasterGuardian()
    valido, msg = agente.validar_transaccion_model_checking("PSU-750W", 1)
    assert valido is False
    assert "Obsoleto" in msg


def test_bloqueo_inventario_negativo():
    agente = ItemMasterGuardian()
    valido, msg = agente.validar_transaccion_model_checking("SSD-1TB-NVME", 50)
    assert valido is False
    assert "inventario negativo" in msg

def test_dfs_rastrea_dependencias_padre_y_abuelo():
    agente = ItemMasterGuardian()
    deps = agente.rastrear_dependencias_dfs("CPU-RYZEN-7")
    assert "MB-B650" in deps
    assert "GAMING-PC-01" in deps


def test_dfs_baja_segura_sin_padres():
    agente = ItemMasterGuardian()
    deps = agente.rastrear_dependencias_dfs("GAMING-PC-01")
    assert deps == []


def test_dfs_detecta_ciclo_infinito():
    agente = ItemMasterGuardian()
    # Inyectamos un ciclo artificial: CPU-RYZEN-7 -> GAMING-PC-01
    agente.grafo_bom["CPU-RYZEN-7"].append("GAMING-PC-01")
    hay_ciclo, ruta = agente.detectar_ciclos_dfs()
    assert hay_ciclo is True
    assert len(ruta) > 0


def test_hill_climbing_calibra_umbral_con_lead_time():
    agente = ItemMasterGuardian()
    inicial, optimizado, msg = agente.optimizar_umbral_hill_climbing("MB-B650")
    assert inicial == 15
    assert optimizado == 25  # Safety(10) + Consumo(3) * LeadTime(5)
    assert "[OPTIMIZADO]" in msg


def test_bloqueo_cantidad_cero_o_negativa():
    agente = ItemMasterGuardian()
    for qty in (0, -5):
        valido, msg = agente.validar_transaccion_model_checking("MB-B650", qty)
        assert valido is False
        assert "Cantidad inválida" in msg
    # El stock no debe haberse modificado
    assert agente.catalogo["MB-B650"].stock_actual == 18