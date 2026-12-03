"""Pruebas del componente Modelo de Inventarios ERP - matrícula 182679."""
from decimal import Decimal


def convertir(conn, item, qty, de, a):
    return conn.execute("SELECT fn_convert_uom(%s, %s, %s, %s)", (item, qty, de, a)).fetchone()[0]


# --------------------------------------------------------------------------- PU03
def test_pu03_caja_a_pza(conn, a1):
    assert str(convertir(conn, "A1", Decimal("2.5"), "CAJA", "PZA")) == "125.000000"


def test_pu03_pza_a_caja(conn, a1):
    assert str(convertir(conn, "A1", 7, "PZA", "CAJA")) == "0.140000"


def test_sin_perdida_de_decimales(conn, a1):
    assert str(convertir(conn, "A1", Decimal("0.000001"), "CAJA", "PZA")) == "0.000050"
    assert str(convertir(conn, "A1", Decimal("0.1"), "CAJA", "PZA")) == "5.000000"   # trampa clásica de FLOAT
    assert str(convertir(conn, "A1", Decimal("0.3"), "PZA", "CAJA")) == "0.006000"
    assert str(convertir(conn, "A1", 100, "DOCENA", "CAJA")) == "24.000000"          # vía unidad base
    assert str(convertir(conn, "A1", 1, "PZA", "DOCENA")) == "0.083333"              # redondeo a 6


def test_misma_unidad_y_minusculas(conn, a1):
    assert convertir(conn, "A1", Decimal("3.25"), "PZA", "PZA") == Decimal("3.25")
    assert convertir(conn, "A1", 2, "caja", "pza") == Decimal("100")


# ------------------------------------------------------------------- unidades ajenas
def test_unidad_ajena_al_grupo(conn, a1, make_group, expect_pg_error):
    make_group(name="Peso", base="KG", extras={"G": Decimal("0.001")})
    expect_pg_error("SELECT fn_convert_uom('A1', 1, 'KG', 'PZA')", message="InvalidUoM")
    expect_pg_error("SELECT fn_convert_uom('A1', 1, 'PZA', 'XYZ')", message="InvalidUoM")


def test_articulo_inexistente(conn, expect_pg_error):
    expect_pg_error("SELECT fn_convert_uom('NOPE', 1, 'PZA', 'PZA')", message="ItemNotFound")


def test_argumentos_nulos(conn, a1, expect_pg_error):
    expect_pg_error("SELECT fn_convert_uom('A1', NULL, 'PZA', 'CAJA')", message="InvalidArgument")


# ------------------------------------------------------------- udm / conversion
def test_unidad_base_se_inserta_con_factor_1(conn, make_group):
    gid = make_group(name="Peso", base="KG")
    row = conn.execute(
        "SELECT udm_codigo, factor_a_base FROM udm_conversiones WHERE udm_id = %s", (gid,)
    ).fetchall()
    assert row == [("KG", Decimal("1"))]


def test_fk_unidad_base_valida_al_commit(conn, make_group):
    make_group(name="Peso", base="KG")
    conn.execute("SET CONSTRAINTS ALL IMMEDIATE")  # no debe lanzar error


def test_unidad_base_protegida(conn, make_group, expect_pg_error):
    gid = make_group(base="PZA", extras={"CAJA": 50})
    expect_pg_error("DELETE FROM udm_conversiones WHERE udm_id = %s AND udm_codigo = 'PZA'", (gid,),
                    message="BaseUoMProtected")
    expect_pg_error("UPDATE udm_conversiones SET factor_a_base = 2 WHERE udm_id = %s AND udm_codigo = 'PZA'",
                    (gid,), message="BaseUoMFactorInvalid")
    expect_pg_error("UPDATE udm SET unidad_base = 'CAJA' WHERE udm_id = %s", (gid,),
                    message="BaseUoMImmutable")


def test_factor_debe_ser_positivo(conn, make_group, expect_pg_error):
    gid = make_group()
    expect_pg_error("INSERT INTO udm_conversiones VALUES (%s, 'CAJA', 0)", (gid,), constraint="udm_conversiones_factor_a_base_check")
    expect_pg_error("INSERT INTO udm_conversiones VALUES (%s, 'CAJA', -5)", (gid,), constraint="udm_conversiones_factor_a_base_check")


# ------------------------------------------------------------------------------ item
def test_checks_de_item(conn, make_group, make_item, expect_pg_error):
    gid = make_group()
    base = "INSERT INTO item (codigo, descripcion, udm_id, {c}) VALUES ('X', 'x', %s, {v})"
    expect_pg_error(base.format(c="es_inventario, es_por_lotes", v="FALSE, TRUE"), (gid,),
                    constraint="chk_item_tracking")
    expect_pg_error(base.format(c="es_por_lotes, es_por_serie", v="TRUE, TRUE"), (gid,),
                    constraint="chk_item_no_es_ambos")
    expect_pg_error(base.format(c="costo_estandar", v="-1"), (gid,), constraint="item_costo_estandar_check")
    expect_pg_error(base.format(c="costo_promedio", v="-0.01"), (gid,), constraint="item_costo_promedio_check")


def test_item_requiere_grupo_valido(conn, expect_pg_error):
    expect_pg_error("INSERT INTO item (codigo, descripcion, udm_id) VALUES ('X', 'x', 999999)")


def test_articulos_no_se_borran_se_desactivan(conn, a1, expect_pg_error):
    expect_pg_error("DELETE FROM item WHERE codigo = 'A1'", message="ItemNotDeletable")
    conn.execute("UPDATE item SET activo = FALSE WHERE codigo = 'A1'")
    assert conn.execute("SELECT activo FROM item WHERE codigo = 'A1'").fetchone()[0] is False


def test_codigo_inmutable(conn, a1, expect_pg_error):
    expect_pg_error("UPDATE item SET codigo = 'A2' WHERE codigo = 'A1'", message="ItemCodeImmutable")


def test_sin_movimientos_se_pueden_cambiar_banderas(conn, a1):
    assert conn.execute("SELECT fn_item_has_movements('A1')").fetchone()[0] is False
    conn.execute("UPDATE item SET es_por_lotes = TRUE WHERE codigo = 'A1'")


def test_con_movimientos_se_bloquean_banderas_y_grupo(conn, a1, make_group, lineas, expect_pg_error):
    conn.execute("INSERT INTO inventory_doc_line (item_code, uom_code, qty) VALUES ('A1', 'CAJA', 1)")
    assert conn.execute("SELECT fn_item_has_movements('A1')").fetchone()[0] is True

    expect_pg_error("UPDATE item SET es_por_lotes = TRUE WHERE codigo = 'A1'", message="ItemLockedByMovements")
    expect_pg_error("UPDATE item SET es_por_serie = TRUE WHERE codigo = 'A1'", message="ItemLockedByMovements")
    otro = make_group(name="Otro", base="UN")
    expect_pg_error("UPDATE item SET udm_id = %s WHERE codigo = 'A1'", (otro,), message="ItemLockedByMovements")

    # Campos no estructurales siguen editables
    conn.execute("UPDATE item SET descripcion = 'Nueva', costo_estandar = 10 WHERE codigo = 'A1'")


# -------------------------------------------------------- inventory_doc_line (UoM)
def test_linea_con_unidad_del_grupo(conn, a1, lineas):
    conn.execute("INSERT INTO inventory_doc_line (item_code, uom_code, qty) VALUES ('A1', 'CAJA', 2)")


def test_linea_con_unidad_ajena_se_rechaza(conn, a1, make_group, lineas, expect_pg_error):
    make_group(name="Peso", base="KG")
    expect_pg_error("INSERT INTO inventory_doc_line (item_code, uom_code, qty) VALUES ('A1', 'KG', 1)",
                    message="InvalidUoM")


# ------------------------------------------------------------ consultas esperadas
def test_tabla_de_equivalencias(conn, a1):
    rows = conn.execute(
        """SELECT format('1 %s = %s %s', c.udm_codigo, trim_scale(c.factor_a_base), g.unidad_base)
             FROM item i
             JOIN udm g ON g.udm_id = i.udm_id
             JOIN udm_conversiones c ON c.udm_id = g.udm_id
            WHERE i.codigo = 'A1' ORDER BY c.factor_a_base DESC"""
    ).fetchall()
    assert [r[0] for r in rows] == ["1 CAJA = 50 PZA", "1 DOCENA = 12 PZA", "1 PZA = 1 PZA"]


def test_calidad_estandar_sin_costo(conn, make_group, make_item):
    gid = make_group()
    make_item("E1", gid, metodo_contable="ESTANDAR", costo_estandar=0)
    make_item("E2", gid, metodo_contable="ESTANDAR", costo_estandar=5)
    rows = conn.execute(
        "SELECT codigo FROM item WHERE metodo_contable = 'ESTANDAR' AND costo_estandar = 0"
    ).fetchall()
    assert rows == [("E1",)]


# ------------------------------------------------------------------------- vistas
def test_vista_equivalencias(conn, a1):
    rows = conn.execute(
        "SELECT equivalencia FROM v_item_equivalencias WHERE codigo = 'A1' ORDER BY factor_a_base DESC"
    ).fetchall()
    assert [r[0] for r in rows] == ["1 CAJA = 50 PZA", "1 DOCENA = 12 PZA", "1 PZA = 1 PZA"]


def test_vista_activos_y_trazabilidad(conn, make_group, make_item):
    gid = make_group()
    make_item("L1", gid, es_por_lotes=True)
    make_item("S1", gid, es_por_serie=True)
    make_item("N1", gid)
    make_item("X1", gid, activo=False)
    rows = dict(conn.execute("SELECT codigo, trazabilidad FROM v_item_activos").fetchall())
    assert rows == {"L1": "LOTE", "S1": "SERIE", "N1": "NINGUNA"}


def test_vista_calidad_de_datos(conn, make_group, make_item):
    gid = make_group()  # grupo con solo unidad base
    make_item("E1", gid, metodo_contable="ESTANDAR", costo_estandar=0)
    rows = set(conn.execute("SELECT referencia, problema FROM v_calidad_datos_item").fetchall())
    assert ("E1", "ESTANDAR_SIN_COSTO_ESTANDAR") in rows
    assert ("Piezas y cajas", "GRUPO_SIN_CONVERSIONES") in rows
    assert ("Piezas y cajas", "GRUPO_SIN_ARTICULOS") not in rows