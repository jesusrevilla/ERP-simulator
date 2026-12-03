"""Pruebas de preferencias de comunicación; datos didácticos, sin envío real."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import unittest
import uuid

HERE = Path(__file__).resolve().parent
CHANNELS = {"CORREO", "PORTAL", "TELEFONO"}


def queries():
    return {part.split('\n',1)[0].strip():part.split('\n',1)[1].strip()
            for part in (HERE/'consultas.cypher').read_text(encoding='utf-8').split('// @')[1:]}


def reference_codes():
    # Reutiliza el catálogo y proyector existentes; no copia datos personales.
    path = HERE.parent/'CristianGodinez'/'business_partner_events_cristian.py'
    spec = importlib.util.spec_from_file_location('bp_existing', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return sorted(mod.project_events(mod.load_catalog())['partners'])


def expected_route(rows, card, asunto, disponibles):
    """Oráculo independiente para las pruebas, no es otro agente."""
    routes = sorted((r for r in rows if r['card_code']==card and r['asunto']==asunto
                     and r['canal'] in disponibles), key=lambda r:r['prioridad'])
    return {k:routes[0][k] for k in ('idioma','canal','prioridad')} if routes else None


FIXTURE = [
    ('BP-V-001','COMPRAS','es',['CORREO','PORTAL']),
    ('BP-V-001','SOPORTE','en',['PORTAL','TELEFONO']),
    ('BP-L-001','VENTAS','es',['TELEFONO','CORREO']),
]
CASES = [
    ('preferido','BP-V-001','COMPRAS',['PORTAL','CORREO'],{'idioma':'es','canal':'CORREO','prioridad':1}),
    ('alternativa','BP-V-001','COMPRAS',['PORTAL'],{'idioma':'es','canal':'PORTAL','prioridad':2}),
    ('otro_asunto','BP-V-001','SOPORTE',['TELEFONO'],{'idioma':'en','canal':'TELEFONO','prioridad':2}),
    ('sin_canal','BP-V-001','COMPRAS',['TELEFONO'],None),
    ('sin_asunto','BP-V-001','VENTAS',['CORREO'],None),
    ('sin_disponibilidad','BP-V-001','COMPRAS',[],None),
    ('socio_desconocido','NO-EXISTE','COMPRAS',['CORREO'],None),
]


def fixture_rows():
    return [dict(card_code=card,asunto=asunto,idioma=idioma,canal=canal,prioridad=i)
            for card,asunto,idioma,canales in FIXTURE for i,canal in enumerate(canales,1)]


class LocalTests(unittest.TestCase):
    def test_casos(self):
        for name,card,asunto,available,want in CASES:
            with self.subTest(name=name):
                self.assertEqual(expected_route(fixture_rows(),card,asunto,available),want)
    def test_canales_validos(self):
        self.assertTrue(all(set(c)<=CHANNELS and len(set(c))==len(c) for *_,c in FIXTURE))
    def test_consultas(self):
        self.assertEqual(set(queries()), {'constraint_socio','constraint_preferencia','constraint_canal',
                         'socios','preferencias','canales','resolver','resumen'})
    def test_claves(self):
        self.assertEqual(len({(a,b) for a,b,*_ in FIXTURE}),len(FIXTURE))


def integration():
    import psycopg
    from psycopg.rows import dict_row
    from neo4j import GraphDatabase
    from pymongo import MongoClient

    checks=[]
    def check(name, condition):
        if not condition:
            raise AssertionError(name)
        checks.append(name)
        print('OK:',name,flush=True)

    def reject(conn, name, statement, params, state):
        try:
            with conn.transaction():
                conn.execute(statement,params)
        except psycopg.Error as exc:
            check(name,exc.sqlstate==state)
        else:
            raise AssertionError(name+' debió fallar')

    with psycopg.connect(os.environ['PG_DSN'], autocommit=True, row_factory=dict_row) as conn:
        conn.execute((HERE/'modelo.sql').read_text(encoding='utf-8'))
        codes=reference_codes()
        check('Catálogo original reutilizado', all(c in codes for c,*_ in FIXTURE))
        for code in codes:
            conn.execute('INSERT INTO bpcom179798.socios_ref VALUES (%s) ON CONFLICT DO NOTHING',(code,))
        call='CALL bpcom179798.configurar_preferencia(%s,%s,%s,%s)'
        for item in FIXTURE:
            conn.execute(call,item)
        # Una segunda carga debe ser equivalente.
        for item in FIXTURE:
            conn.execute(call,item)
        rows=conn.execute('SELECT * FROM bpcom179798.v_rutas ORDER BY card_code,asunto,prioridad').fetchall()
        check('Carga repetible sin duplicados',sorted(rows,key=lambda r:(r['card_code'],r['asunto'],r['prioridad']))==sorted(fixture_rows(),key=lambda r:(r['card_code'],r['asunto'],r['prioridad'])))
        reject(conn,'Socio inexistente',call,('NO-EXISTE','COMPRAS','es',['CORREO']),'23503')
        reject(conn,'Idioma no admitido',call,('BP-V-001','COMPRAS','xx',['CORREO']),'23514')
        reject(conn,'Asunto no admitido',call,('BP-V-001','OTRO','es',['CORREO']),'23514')
        reject(conn,'Canal no admitido',call,('BP-V-001','COMPRAS','es',['SMS']),'23514')
        reject(conn,'Canal duplicado',call,('BP-V-001','COMPRAS','es',['CORREO','CORREO']),'22023')
        reject(conn,'Lista vacía',call,('BP-V-001','COMPRAS','es',[]),'22023')
        reject(conn,'Prioridad duplicada','INSERT INTO bpcom179798.canales VALUES (%s,%s,%s,%s)',('BP-V-001','COMPRAS','TELEFONO',1),'23505')
        reject(conn,'Prioridad inválida','INSERT INTO bpcom179798.canales VALUES (%s,%s,%s,%s)',('BP-V-001','COMPRAS','TELEFONO',0),'23514')
        check('Configuración conservada tras rechazo',conn.execute('SELECT * FROM bpcom179798.v_rutas ORDER BY card_code,asunto,prioridad').fetchall()==rows)
        check('Sin preferencias incompletas',conn.execute('SELECT count(*) AS n FROM bpcom179798.v_preferencias_incompletas').fetchone()['n']==0)
        with conn.transaction(force_rollback=True):
            before=conn.execute("SELECT actualizado FROM bpcom179798.preferencias WHERE card_code='BP-V-001' AND asunto='COMPRAS'").fetchone()['actualizado']
            conn.execute(call,('BP-V-001','COMPRAS','en',['PORTAL','CORREO']))
            after=conn.execute("SELECT actualizado FROM bpcom179798.preferencias WHERE card_code='BP-V-001' AND asunto='COMPRAS'").fetchone()['actualizado']
            check('Trigger y actualización de orden',after>before and conn.execute('SELECT * FROM bpcom179798.resolver(%s,%s,%s)',('BP-V-001','COMPRAS',['CORREO','PORTAL'])).fetchone()=={'idioma':'en','canal':'PORTAL','prioridad':1})
        preferences=conn.execute('SELECT card_code,asunto,idioma FROM bpcom179798.preferencias ORDER BY card_code,asunto').fetchall()
        sql_results=[]
        for name,card,asunto,available,want in CASES:
            got=conn.execute('SELECT * FROM bpcom179798.resolver(%s,%s,%s)',(card,asunto,available)).fetchone()
            check('SQL '+name,got==want and got==expected_route(rows,card,asunto,available))
            sql_results.append(got)

    run=uuid.uuid4().hex
    q=queries()
    with GraphDatabase.driver(os.environ['NEO4J_URI'],auth=(os.environ['NEO4J_USER'],os.environ['NEO4J_PASSWORD'])) as driver:
        driver.verify_connectivity()
        with driver.session() as session:
            for key in ('constraint_socio','constraint_preferencia','constraint_canal'):
                session.run(q[key]).consume()
            for key,data in [('socios',[{'card_code':c} for c in codes]),('preferencias',preferences),('canales',rows)]:
                session.run(q[key],run=run,rows=data).consume()
            # Repite la carga en el mismo ámbito para verificar MERGE.
            for key,data in [('socios',[{'card_code':c} for c in codes]),('preferencias',preferences),('canales',rows)]:
                session.run(q[key],run=run,rows=data).consume()
            stats=session.run(q['resumen'],run=run).single().data()
            check('Conteos Neo4j iguales a SQL',stats=={'socios':len(codes),'preferencias':len(preferences),'canales':len({r['canal'] for r in rows}),'rutas':len(rows)})
            cases=[]
            for (name,card,asunto,available,want),sql in zip(CASES,sql_results):
                result=session.run(q['resolver'],run=run,card_code=card,asunto=asunto,disponibles=available).single()
                graph=result.data() if result else None
                check('Cypher '+name, graph==sql==want)
                cases.append({'caso':name,'card_code':card,'asunto':asunto,'disponibles':available,'sql':sql,'cypher':graph,'decision':'RUTA_CONFIGURADA' if graph else 'REVISION_MANUAL'})
    report={'run_id':run,'simulado':True,'conteos':stats,'casos':cases,'rutas':rows}
    with MongoClient(os.environ['MONGO_URI'],serverSelectionTimeoutMS=10000) as client:
        client.admin.command('ping')
        coll=client.bpcom179798.resultados
        doc={'_id':run,**report}
        coll.replace_one({'_id':run},doc,upsert=True)
        coll.replace_one({'_id':run},doc,upsert=True)
        check('MongoDB conserva reporte sin duplicados',coll.find_one({'_id':run})==doc and coll.count_documents({'_id':run})==1)
    report['pruebas_integracion_aprobadas']=len(checks)
    report['pruebas']=checks
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--integracion',action='store_true')
    parser.add_argument('--salida',type=Path)
    args=parser.parse_args()
    if args.integracion:
        report=integration()
        output=json.dumps(report,ensure_ascii=False,indent=2)
        if args.salida:
            args.salida.write_text(output+'\n',encoding='utf-8')
        print(output)
    else:
        unittest.main(argv=[__file__],verbosity=2)
