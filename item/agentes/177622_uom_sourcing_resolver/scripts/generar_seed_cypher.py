"""Genera cypher/02_seed.cypher a partir de data/seed.json.

Uso: python scripts/generar_seed_cypher.py
El archivo resultante puede pegarse en Neo4j Browser o ejecutarse con cypher-shell.
"""

import json
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent


def lit(v):
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    return "'" + str(v).replace("\\", "\\\\").replace("'", "\\'") + "'"


def main():
    raw = json.loads((BASE / "data" / "seed.json").read_text(encoding="utf-8"))
    L = [
        "// =====================================================================",
        "// Agente 5 - UoM & Sourcing Parameter Resolver | 177622",
        "// 02. Datos semilla (GENERADO por scripts/generar_seed_cypher.py)",
        "// =====================================================================",
        "",
        "// --- Unidades de medida --------------------------------------------",
    ]
    for u in raw["units"]:
        L.append(f"MERGE (u:Unit {{code: {lit(u['code'])}}}) SET u.name = {lit(u['name'])}, u.dimension = {lit(u['dimension'])};")

    L += ["", "// --- Equivalencias (grafo de conversion) ---------------------------"]
    for c in raw["conversions"]:
        L.append(
            f"MATCH (a:Unit {{code: {lit(c['from'])}}}), (b:Unit {{code: {lit(c['to'])}}}) "
            f"MERGE (a)-[r:CONVERTS_TO {{scope: {lit(c.get('scope', 'GLOBAL'))}}}]->(b) "
            f"SET r.factor = {lit(c['factor'])}, r.factorNum = toFloat({lit(c['factor'])}), "
            f"r.exact = {lit(c.get('exact', True))}, r.authorized = {lit(c.get('authorized', True))}, "
            f"r.nota = {lit(c.get('nota', ''))};"
        )

    L += ["", "// --- Articulos (Item_Master) ---------------------------------------"]
    for i in raw["items"]:
        L.append(
            f"MATCH (u:Unit {{code: {lit(i['inventoryUom'])}}}) "
            f"MERGE (i:Item {{code: {lit(i['code'])}}}) "
            f"SET i.name = {lit(i['name'])}, i.itemType = {lit(i['itemType'])}, i.category = {lit(i['category'])}, "
            f"i.critical = {lit(i['critical'])}, i.onHand = {lit(i['onHand'])}, i.reorderPoint = {lit(i['reorderPoint'])}, "
            f"i.maxStock = {lit(i['maxStock'])}, i.maxLeadTimeDays = {lit(i.get('maxLeadTimeDays'))} "
            f"MERGE (i)-[:INVENTORY_UOM]->(u);"
        )

    L += ["", "// --- Proveedores (socios de negocio) --------------------------------"]
    for v in raw["vendors"]:
        L.append(
            f"MERGE (v:Vendor {{code: {lit(v['code'])}}}) SET v.name = {lit(v['name'])}, "
            f"v.status = {lit(v['status'])}, v.capacityOrders = {lit(v['capacityOrders'])};"
        )

    L += ["", "// --- Item_Vendor_Params ---------------------------------------------"]
    for p in raw["itemVendorParams"]:
        L.append(
            f"MATCH (i:Item {{code: {lit(p['item'])}}}), (v:Vendor {{code: {lit(p['vendor'])}}}) "
            f"MERGE (i)-[s:SUPPLIED_BY]->(v) SET s.preferred = {lit(p['preferred'])}, "
            f"s.leadTimeDays = {lit(p['leadTimeDays'])}, s.purchaseUom = {lit(p['purchaseUom'])}, "
            f"s.moq = {lit(p['moq'])}, s.orderMultiple = {lit(p['orderMultiple'])}, s.unitCost = {lit(p['unitCost'])};"
        )

    L += ["", "// --- Solicitudes de conversion -------------------------------------"]
    for r in raw["conversionRequests"]:
        L.append(
            f"MATCH (i:Item {{code: {lit(r['item'])}}}) MERGE (r:ConversionRequest {{id: {lit(r['id'])}}}) "
            f"SET r.qty = {lit(r['qty'])}, r.fromUom = {lit(r['from'])}, r.toUom = {lit(r['to'])}, "
            f"r.contexto = {lit(r.get('contexto', ''))} MERGE (r)-[:FOR_ITEM]->(i);"
        )

    out = BASE / "cypher" / "02_seed.cypher"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"Escrito {out} ({len(L)} lineas)")


if __name__ == "__main__":
    main()
