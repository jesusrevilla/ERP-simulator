import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from Integridad_de_las_transacciones import agente_179798 as agent

SQL = '''CREATE TABLE commercial_products(id INTEGER PRIMARY KEY, stock INTEGER CHECK(stock>=0));
CREATE TABLE commercial_movements(id INTEGER PRIMARY KEY, product_id INTEGER NOT NULL REFERENCES commercial_products(id), quantity INTEGER NOT NULL);'''
CUT = '2026-11-10T12:00:00Z'


class RestoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = Path(self.tmp.name)
        self.schema = self.d / 'schema.sql'
        self.schema.write_text(SQL, encoding='utf-8')
        self.expected = agent.expected_contract(self.schema)
        self.db = self.d / 'source.sqlite'
        with closing(sqlite3.connect(self.db)) as con, con:
            con.executescript(SQL)
            con.execute('INSERT INTO commercial_products VALUES(1,10)')
            con.execute('INSERT INTO commercial_movements VALUES(1,1,10)')
        self.good = self.d / 'good.sqlite'
        agent.backup(self.db, self.good)

    def candidate(self, name='good', time='2026-11-10T11:40:00Z', path=None):
        return {'id':name, 'captured_at':time, 'path':str(path or self.good)}

    def eval(self, *candidates, rpo=60):
        return agent.evaluate(list(candidates), CUT, rpo, self.expected)

    def test_restore_valid(self):
        result = self.eval(self.candidate())
        self.assertEqual(result['selected'], 'good')
        self.assertEqual(result['candidates'][0]['dependencies'], [('commercial_movements','commercial_products')])

    def test_old(self):
        result = self.eval(self.candidate(time='2026-11-10T10:00:00Z'))
        self.assertIsNone(result['selected'])
        self.assertIn('FUERA_DE_RPO', result['candidates'][0]['findings'])

    def test_boundary(self):
        self.assertEqual(self.eval(self.candidate(time='2026-11-10T11:00:00Z'))['selected'], 'good')

    def test_future(self):
        self.assertIn('POSTERIOR_AL_INCIDENTE', self.eval(self.candidate(time='2026-11-10T12:01:00Z'))['candidates'][0]['findings'])

    def test_newest(self):
        self.assertEqual(self.eval(self.candidate('a'),self.candidate('b','2026-11-10T11:55:00Z'))['selected'], 'b')

    def test_tie(self):
        self.assertEqual(self.eval(self.candidate('b'),self.candidate('a'))['selected'], 'a')

    def test_corrupt(self):
        bad = self.d / 'bad.sqlite'
        bad.write_bytes(b'invalid database')
        result = self.eval(self.candidate('bad','2026-11-10T11:59:00Z',bad),self.candidate())
        self.assertEqual(result['selected'], 'good')
        self.assertIn('RESPALDO_NO_LEGIBLE',result['candidates'][0]['findings'])

    def test_missing(self):
        path = self.d / 'missing.sqlite'
        self.assertIsNone(self.eval(self.candidate(path=path))['selected'])
        self.assertFalse(path.exists())

    def test_fk(self):
        with closing(sqlite3.connect(self.good)) as con, con:
            con.execute('UPDATE commercial_movements SET product_id=99')
        self.assertIn('REFERENCIAS_ROTAS', self.eval(self.candidate())['candidates'][0]['findings'])

    def test_schema(self):
        with closing(sqlite3.connect(self.good)) as con, con:
            con.execute('DROP TABLE commercial_movements')
        self.assertIn('ESQUEMA_INCOMPLETO_O_DIFERENTE',self.eval(self.candidate())['candidates'][0]['findings'])

    def test_constraints(self):
        with closing(sqlite3.connect(self.good)) as con, con:
            con.execute('DROP TABLE commercial_movements')
            con.execute('CREATE TABLE commercial_movements(id INTEGER PRIMARY KEY, product_id INTEGER NOT NULL, quantity INTEGER NOT NULL)')
        self.assertIn('RESTRICCIONES_FK_FALTANTES',self.eval(self.candidate())['candidates'][0]['findings'])

    def test_read_only(self):
        before = self.good.read_bytes()
        self.eval(self.candidate())
        self.assertEqual(before,self.good.read_bytes())

    def test_no_overwrite(self):
        with self.assertRaises(ValueError):
            agent.backup(self.db,self.good)

    def test_consistent_copy(self):
        with closing(sqlite3.connect(self.db)) as con, con:
            con.execute('UPDATE commercial_products SET stock=20')
        with closing(sqlite3.connect(self.good)) as con:
            self.assertEqual(con.execute('SELECT stock FROM commercial_products').fetchone()[0],10)

    def test_no_candidates(self):
        with self.assertRaises(ValueError): self.eval()

    def test_duplicate(self):
        with self.assertRaises(ValueError): self.eval(self.candidate(),self.candidate())

    def test_bad_rpo(self):
        with self.assertRaises(ValueError): self.eval(self.candidate(),rpo=-1)

    def test_missing_timezone(self):
        with self.assertRaises(ValueError): self.eval(self.candidate(time='2026-11-10T11:00:00'))

    def test_plan(self):
        result = self.eval(self.candidate(time='2026-11-10T10:00:00Z'))
        self.assertEqual(result['decision'],'ESCALAR_SIN_RESPALDO_ELEGIBLE')
        self.assertIn('no restaurar',result['plan'][-1]['action'])

    @unittest.skipUnless(agent.SCHEMA.is_file(), 'Requiere esquema original del repositorio')
    def test_original_erp(self):
        candidates, cut = agent.demo(self.d)
        report = agent.evaluate(candidates,cut,60,agent.expected_contract())
        self.assertEqual(report['selected'],'valido')
        self.assertIn('REFERENCIAS_ROTAS',report['candidates'][2]['findings'])
        self.assertGreater(len(report['candidates'][1]['tables']),5)

    @unittest.skipUnless(os.getenv('NEO4J_URI'), 'Requiere servicio Neo4j')
    def test_neo4j_real(self):
        from neo4j import GraphDatabase
        with GraphDatabase.driver(os.environ['NEO4J_URI'], auth=(os.environ['NEO4J_USER'],os.environ['NEO4J_PASSWORD'])) as driver:
            driver.verify_connectivity()
            result = agent.persist_graph(self.eval(self.candidate()),driver)
            self.assertEqual(result['selected_by_cypher'],'good')
            self.assertEqual((result['backups'],result['tables'],result['dependencies']),(1,2,1))
            result2 = agent.persist_graph(self.eval(self.candidate(time='2026-11-10T10:00:00Z')),driver)
            self.assertIsNone(result2['selected_by_cypher'])
            self.assertNotEqual(result['run_id'],result2['run_id'])


if __name__ == '__main__':
    unittest.main()
