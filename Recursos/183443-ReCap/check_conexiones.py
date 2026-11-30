import psycopg2
from pymongo import MongoClient
from neo4j import GraphDatabase

pg = psycopg2.connect(host="localhost", port=5432, user="erp",
                      password="erp123", dbname="erp_db")
cur = pg.cursor()
cur.execute("SELECT version()")
print("PostgreSQL OK:", cur.fetchone()[0][:25])
pg.close()

mongo = MongoClient("mongodb://localhost:27017", serverSelectionTimeoutMS=3000)
print("MongoDB OK:", mongo.server_info()["version"])

driver = GraphDatabase.driver("bolt://localhost:7687",
                              auth=("neo4j", "SuperPassword123"))
driver.verify_connectivity()
print("Neo4j OK")
driver.close()