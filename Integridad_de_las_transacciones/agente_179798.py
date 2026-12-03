"""RestorePilot ERP: selección de respaldos recuperables del ERP comercial."""
import argparse
import json
import os
import sqlite3
import tempfile
import uuid
from contextlib import closing
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / 'sql/comercial_schema_sqlite.sql'
CYPHER = Path(__file__).with_name('consultas_179798.cypher')


def utc(value):
    t = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if t.tzinfo is None:
        raise ValueError('Se requiere zona horaria explícita')
    return t.astimezone(timezone.utc)


def quote(name):
    return '"' + name.replace('"', '""') + '"'


def contract(con):
    tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'commercial_%' ORDER BY name")]
    columns = {t: sorted(r[1] for r in con.execute('PRAGMA table_info(' + quote(t) + ')')) for t in tables}
    # Incluye columnas origen/destino y acciones referenciales.
    fks = sorted([t, r[3], r[2], r[4], r[5], r[6]] for t in tables for r in con.execute('PRAGMA foreign_key_list(' + quote(t) + ')'))
    definitions = {r[0]: r[1] for r in con.execute("SELECT name, sql FROM sqlite_master WHERE type='table' AND name LIKE 'commercial_%'")}
    return {'columns': columns, 'fks': fks, 'definitions': definitions}


def expected_contract(schema=SCHEMA):
    with closing(sqlite3.connect(':memory:')) as con:
        con.executescript(Path(schema).read_text(encoding='utf-8'))
        result = contract(con)
        if not result['columns']:
            raise ValueError('El esquema de referencia no contiene tablas comerciales')
        return result


def backup(source, target):
    """SQLite Backup API: copia consistente; no sobrescribe archivos existentes."""
    source, target = Path(source).resolve(), Path(target).resolve()
    if source == target or target.exists():
        raise ValueError('El respaldo debe ser un archivo nuevo')
    with closing(sqlite3.connect(source.as_uri() + '?mode=ro', uri=True)) as src:
        # Reservar el nombre sin sobrescribir un archivo creado por otro proceso.
        with target.open('xb'):
            pass
        try:
            with closing(sqlite3.connect(target)) as dst:
                src.backup(dst)
        except BaseException:
            target.unlink(missing_ok=True)
            raise


def inspect(path, expected):
    """Ensayo de restauración en memoria, jamás sobre la base activa."""
    result = {'tables': [], 'dependencies': [], 'findings': []}
    try:
        with closing(sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True)) as src, closing(sqlite3.connect(':memory:')) as restored:
            src.backup(restored)
            messages = [r[0] for r in restored.execute('PRAGMA integrity_check')]
            if messages != ['ok']:
                result['findings'].append('INTEGRIDAD_SQLITE')
            actual = contract(restored)
            for table, cols in actual['columns'].items():
                count = restored.execute('SELECT count(*) FROM ' + quote(table)).fetchone()[0]
                result['tables'].append({'name': table, 'rows': count})
            result['dependencies'] = sorted({(f[0], f[2]) for f in actual['fks']})
            if any(actual['columns'].get(t) != cols for t, cols in expected['columns'].items()):
                result['findings'].append('ESQUEMA_INCOMPLETO_O_DIFERENTE')
            # Exige definiciones de tablas del esquema de referencia (comparación estricta).
            if any(actual['definitions'].get(t) != sql for t, sql in expected['definitions'].items()):
                result['findings'].append('DEFINICIONES_DIFERENTES')
            if any(f not in actual['fks'] for f in expected['fks']):
                result['findings'].append('RESTRICCIONES_FK_FALTANTES')
            violations = restored.execute('PRAGMA foreign_key_check').fetchall()
            if violations:
                result['findings'].append('REFERENCIAS_ROTAS')
            result['fk_violations'] = len(violations)
    except (sqlite3.Error, OSError, ValueError) as exc:
        result['findings'].append('RESPALDO_NO_LEGIBLE')
        result['error'] = str(exc)
    return result


def evaluate(candidates, cutoff, rpo_minutes, expected):
    if type(rpo_minutes) is not int or rpo_minutes < 0:
        raise ValueError('RPO debe ser un entero no negativo')
    if not candidates:
        raise ValueError('Se requiere al menos un respaldo')
    end = utc(cutoff)
    ids = set()
    results = []
    for c in candidates:
        identifier = c['id']
        if not isinstance(identifier, str) or not identifier.strip() or identifier in ids:
            raise ValueError('Identificador vacío o repetido')
        ids.add(identifier)
        created = utc(c['captured_at'])
        age = (end - created).total_seconds()
        report = inspect(c['path'], expected)
        physical_ok = not report['findings']
        if age < 0:
            report['findings'].append('POSTERIOR_AL_INCIDENTE')
        elif age > rpo_minutes * 60:
            report['findings'].append('FUERA_DE_RPO')
        results.append({'id': identifier, 'captured_at': created.isoformat(), 'age_seconds': age,
                        'restorable': physical_ok, 'eligible': not report['findings'], **report})
    eligible = sorted((r for r in results if r['eligible']), key=lambda r: (r['age_seconds'], r['id']))
    selected = eligible[0]['id'] if eligible else None
    if selected:
        decision = 'RECOMENDAR_RESTAURACION'
        actions = ['Preservar la base original y detener escrituras con autorización de TI',
                   f'Validar copia aislada del respaldo {selected} con el responsable ERP',
                   'Solicitar aprobación del responsable y restaurar en entorno controlado',
                   'Reconciliar operaciones posteriores al respaldo antes de reabrir el servicio']
    else:
        decision = 'ESCALAR_SIN_RESPALDO_ELEGIBLE'
        actions = ['Preservar base y respaldos disponibles', 'Buscar copia alternativa o registros de recuperación',
                   'Escalar a TI y al responsable ERP; no restaurar automáticamente']
    return {'agent': 'RestorePilot ERP', 'cutoff': end.isoformat(), 'rpo_minutes': rpo_minutes,
            'decision': decision, 'selected': selected, 'candidates': results,
            'plan': [{'order': i, 'action': a} for i, a in enumerate(actions, 1)]}


def queries():
    return {part.split('\n', 1)[0].strip(): part.split('\n', 1)[1].strip()
            for part in CYPHER.read_text(encoding='utf-8').split('// @')[1:]}


def persist_graph(report, driver):
    q = queries()
    run = uuid.uuid4().hex
    with driver.session() as session:
        session.run(q['constraint_run']).consume()
        session.run(q['constraint_backup']).consume()
        session.run(q['constraint_table']).consume()
        def write(tx):
            tx.run(q['run'], run=run, decision=report['decision'], rpo=report['rpo_minutes']).consume()
            for c in report['candidates']:
                tx.run(q['backup'], run=run, id=c['id'], age=c['age_seconds'], eligible=c['eligible'],
                       findings=c['findings'], restorable=c['restorable']).consume()
                tx.run(q['tables'], run=run, id=c['id'], tables=c['tables']).consume()
                tx.run(q['dependencies'], run=run, id=c['id'], deps=[list(d) for d in c['dependencies']]).consume()
            tx.run(q['plan'], run=run, plan=report['plan']).consume()
        session.execute_write(write)
        selected = session.run(q['select'], run=run).single()
        graph_selected = selected['id'] if selected else None
        if graph_selected != report['selected']:
            raise RuntimeError('La selección de Neo4j difiere de la del sistema experto')
        if graph_selected:
            session.run(q['recommend'], run=run, id=graph_selected).consume()
        stats = session.run(q['summary'], run=run).single().data()
        return {'run_id': run, 'selected_by_cypher': graph_selected, **stats}


def demo(directory):
    """Datos simulados con el esquema SQL original del ERP."""
    from src.erp_comercial_cristian import ComercialERP
    d = Path(directory)
    db = d / 'erp.sqlite'
    erp = ComercialERP(str(db))
    try:
        erp.bootstrap_admin('demo@example.test', 'Demo12345!')
        admin = erp.login('demo@example.test', 'Demo12345!')
        erp.add_product(admin, 'ERP-001', 'Componente demo', '125', '75', 10)
        backup(db, d / 'antiguo.sqlite')
        erp.adjust_stock(admin, 'ERP-001', 2, 'Entrada demo')
        backup(db, d / 'valido.sqlite')
        backup(db, d / 'roto.sqlite')
    finally:
        erp.close()
    with closing(sqlite3.connect(d / 'roto.sqlite')) as con, con:
        con.execute('PRAGMA foreign_keys=OFF')
        con.execute('UPDATE commercial_movements SET product_id=999999')
    (d / 'corrupto.sqlite').write_bytes(b'archivo simulado danado')
    base = datetime(2026, 11, 10, 12, tzinfo=timezone.utc)
    return [{'id': n, 'path': str(d / (n + '.sqlite')),
             'captured_at': (base - timedelta(minutes=m)).isoformat()}
            for n, m in [('antiguo', 120), ('valido', 20), ('roto', 5), ('corrupto', 1)]], base.isoformat()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['demo', 'evaluate'])
    parser.add_argument('--manifest', type=Path)
    parser.add_argument('--cutoff')
    parser.add_argument('--rpo', type=int, default=60)
    parser.add_argument('--neo4j', action='store_true')
    args = parser.parse_args()
    expected = expected_contract()
    with tempfile.TemporaryDirectory() as tmp:
        if args.mode == 'demo':
            candidates, cutoff = demo(tmp)
        else:
            if not args.manifest or not args.cutoff:
                parser.error('evaluate requiere --manifest y --cutoff')
            candidates = json.loads(args.manifest.read_text(encoding='utf-8'))
            cutoff = args.cutoff
        result = evaluate(candidates, cutoff, args.rpo, expected)
        if args.neo4j:
            from neo4j import GraphDatabase
            with GraphDatabase.driver(os.environ['NEO4J_URI'], auth=(os.environ['NEO4J_USER'], os.environ['NEO4J_PASSWORD'])) as driver:
                driver.verify_connectivity()
                result['neo4j'] = persist_graph(result, driver)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if args.mode == 'demo' and result['selected'] != 'valido':
            raise SystemExit(1)


if __name__ == '__main__':
    main()
