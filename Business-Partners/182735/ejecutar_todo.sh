#!/usr/bin/env bash
# Ejecuta todo el componente 182735 sobre el docker-compose de esta carpeta
# y guarda las salidas en docs/evidencias/local/.
# Uso (Git Bash, Linux o macOS, desde esta carpeta):  bash ejecutar_todo.sh
set -euo pipefail
export MSYS_NO_PATHCONV=1            # evita que Git Bash en Windows cambie las rutas /workspace

cd "$(dirname "$0")"
OUT=docs/evidencias/local
mkdir -p "$OUT"
SQL=/workspace/182735/sql
PSQL="docker exec -i bp182735_postgres psql -U postgres -d erp_bp -v ON_ERROR_STOP=1"

echo "== 1/4 Creando esquema, reglas, vistas, datos e integración MRP"
for f in 00_prerequisitos_integracion 01_esquema 02_funciones_triggers 03_indices_vistas 04_datos_prueba 05_integracion_mrp; do
  echo "   - $f.sql"
  $PSQL -q -f "$SQL/$f.sql" > /dev/null
done

echo "== 2/4 Pruebas SQL"
$PSQL -f "$SQL/07_pruebas.sql" | tee "$OUT/resultado_pruebas_sql.txt" | tail -8

echo "== 3/4 Consultas para agentes"
$PSQL -f "$SQL/06_consultas_agentes.sql" > "$OUT/resultado_consultas_sql.txt"
echo "   guardado en $OUT/resultado_consultas_sql.txt"

echo "== 4/4 Sincronización con Neo4j (requiere: pip install -r requirements.txt)"
if python -c "import psycopg2, neo4j" 2>/dev/null; then
  PGPORT=5433 PGPASSWORD=postgres PGDATABASE=erp_bp \
  NEO4J_URI=bolt://localhost:7687 NEO4J_PASSWORD=password \
    python neo4j/bp_graph_182735.py | tee "$OUT/resultado_sync_neo4j.txt"
  NEO4J_URI=bolt://localhost:7687 NEO4J_PASSWORD=password \
    python neo4j/bp_graph_182735.py --queries neo4j/consultas_182735.cypher > "$OUT/resultado_consultas_cypher.txt"
  echo "   Abre http://localhost:7474 (neo4j / password) y ejecuta neo4j/consultas_182735.cypher"
else
  echo "   Omitido: instala los paquetes con  pip install -r requirements.txt"
fi
echo "Listo."
