// Consultas Cypher — Agentes de Prospectos y Recomendación (matrícula 179997)
// Se ejecutan desde src/neo4j_179997.py con parámetros ($rows, $lead, $k, $top).

// 1. Restricciones de unicidad
CREATE CONSTRAINT rec_partner_code IF NOT EXISTS FOR (n:RecPartner) REQUIRE n.card_code IS UNIQUE;
CREATE CONSTRAINT rec_product_sku IF NOT EXISTS FOR (n:RecProduct) REQUIRE n.sku IS UNIQUE;
CREATE CONSTRAINT rec_feature_key IF NOT EXISTS FOR (n:RecFeature) REQUIRE n.key IS UNIQUE;

// 2. Carga de productos
UNWIND $rows AS row
MERGE (p:RecProduct {sku: row.sku})
SET p.name = row.name, p.category = row.category;

// 3. Carga de clientes y compras
UNWIND $rows AS row
MERGE (c:RecPartner {card_code: row.card_code})
SET c.name = row.name, c.bp_type = 'C', c.industry = row.industry, c.city = row.city,
    c.active = row.active, c.credit_limit_cents = row.credit_limit_cents
WITH c, row
UNWIND row.bought AS sku
MATCH (p:RecProduct {sku: sku})
MERGE (c)-[:REC_BOUGHT]->(p);

// 4. Carga de prospectos
UNWIND $rows AS row
MERGE (l:RecPartner {card_code: row.card_code})
SET l.name = row.name, l.bp_type = 'L', l.industry = row.industry, l.city = row.city,
    l.active = true, l.employees = row.employees;

// 5. Rasgos de cada socio
UNWIND $rows AS row
MATCH (n:RecPartner {card_code: row.card_code})
UNWIND row.features AS key
MERGE (f:RecFeature {key: key})
MERGE (n)-[:REC_HAS_FEATURE]->(f);

// 6. Carga de proveedores y surtido
UNWIND $rows AS row
MERGE (v:RecPartner {card_code: row.card_code})
SET v.name = row.name, v.bp_type = 'V', v.active = row.active, v.blocked_for = row.blocked_for
WITH v, row
UNWIND row.supplies AS s
MATCH (p:RecProduct {sku: s.sku})
MERGE (v)-[r:REC_SUPPLIES]->(p)
SET r.lead_days = s.lead_days, r.price_cents = s.price_cents;

// 7. A4 — Clientes similares (Jaccard)
MATCH (l:RecPartner {card_code: $lead})-[:REC_HAS_FEATURE]->(f:RecFeature)
      <-[:REC_HAS_FEATURE]-(c:RecPartner {bp_type: 'C', active: true})
WITH l, c, count(f) AS inter
MATCH (l)-[:REC_HAS_FEATURE]->(lf)
WITH l, c, inter, count(lf) AS nl
MATCH (c)-[:REC_HAS_FEATURE]->(cf)
WITH c, inter, nl, count(cf) AS nc
WITH c, round(toFloat(inter) / (nl + nc - inter), 4) AS sim
RETURN c.card_code AS card_code, sim
ORDER BY sim DESC, card_code ASC
LIMIT $k;

// 8. A5 + A6 — Recomendación de productos y mejor proveedor
MATCH (l:RecPartner {card_code: $lead})-[:REC_HAS_FEATURE]->(f:RecFeature)
      <-[:REC_HAS_FEATURE]-(c:RecPartner {bp_type: 'C', active: true})
WITH l, c, count(f) AS inter
MATCH (l)-[:REC_HAS_FEATURE]->(lf)
WITH l, c, inter, count(lf) AS nl
MATCH (c)-[:REC_HAS_FEATURE]->(cf)
WITH c, inter, nl, count(cf) AS nc
WITH c, round(toFloat(inter) / (nl + nc - inter), 4) AS sim
ORDER BY sim DESC, c.card_code ASC
LIMIT $k
MATCH (c)-[:REC_BOUGHT]->(p:RecProduct)
WITH p, round(sum(sim), 4) AS score, collect(c.card_code) AS via
ORDER BY score DESC, p.sku ASC
LIMIT $top
OPTIONAL MATCH (v:RecPartner {bp_type: 'V', active: true})-[r:REC_SUPPLIES]->(p)
WHERE NOT 'PURCHASES' IN coalesce(v.blocked_for, [])
WITH p, score, via, v, r
ORDER BY r.lead_days ASC, r.price_cents ASC
WITH p, score, via,
     collect(CASE WHEN v IS NULL THEN NULL
                  ELSE {supplier: v.card_code, lead_days: r.lead_days, price_cents: r.price_cents} END) AS opts
RETURN p.sku AS sku, score, via, CASE WHEN size(opts) = 0 THEN NULL ELSE opts[0] END AS best_supplier
ORDER BY score DESC, sku ASC;

// 9. Guardar resultados de los agentes
MATCH (l:RecPartner {card_code: $lead})
SET l.lead_score = $score, l.lead_level = $level, l.duplicate_of = $duplicate_of,
    l.conversion_ready = $ready, l.suggested_credit_cents = $credit
WITH l
UNWIND $recs AS rec
MATCH (p:RecProduct {sku: rec.sku})
MERGE (l)-[r:REC_RECOMMENDED]->(p)
SET r.score = rec.score;

// 10. Verificar idempotencia (conteo de nodos)
MATCH (n) WHERE n:RecPartner OR n:RecProduct OR n:RecFeature
RETURN count(n) AS nodes;

// 11. Ver recomendaciones guardadas
MATCH (l:RecPartner {bp_type:'L'})-[r:REC_RECOMMENDED]->(p:RecProduct)
RETURN l.card_code AS prospecto, l.lead_score AS calificacion, p.sku AS producto, r.score AS score
ORDER BY prospecto, score DESC;
