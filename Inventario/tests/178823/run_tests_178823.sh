#!/usr/bin/env bash
# Corre las pruebas de trazabilidad de 178823 sobre una base ya creada con
# Inventario/00_run_all.sql. Todo ocurre dentro de una transacción con ROLLBACK:
# no deja datos de prueba. Sale con código != 0 si alguna prueba falla.
# Variables: PGHOST, PGPORT, PGUSER, PGPASSWORD, PGDATABASE (default erp)
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
INV="$(cd "$DIR/../.." && pwd)"
OUT="${OUT:-$INV/docs/178823/evidencia_pruebas_178823.txt}"
export PGDATABASE="${PGDATABASE:-erp}"

{
  echo "Pruebas 178823 - $(date -u +'%Y-%m-%d %H:%M:%S UTC') - $(psql -At -c 'SELECT version()')"
  psql -v ON_ERROR_STOP=1 -q -f "$DIR/20_test_traceability_178823.sql"
} 2>&1 | tee "$OUT"
