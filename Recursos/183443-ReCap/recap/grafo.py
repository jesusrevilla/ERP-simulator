"""Acceso a Neo4j: relaciones recurso-operación-ruta-orden y sustitutos (3.3)."""
from __future__ import annotations

from pathlib import Path

from neo4j import GraphDatabase

ETIQUETAS = ("Recurso", "Calendario", "Mantenimiento", "Operacion", "Ruta", "Orden")


class Grafo:
    def __init__(self, uri, usuario, clave):
        self.driver = GraphDatabase.driver(uri, auth=(usuario, clave))

    def cerrar(self):
        self.driver.close()

    def _run(self, consulta, **parametros):
        with self.driver.session() as sesion:
            return [fila.data() for fila in sesion.run(consulta, **parametros)]

    # ------------------------------------------------------------ preparación
    def reiniciar(self):
        """Borra solo los nodos de ReCap."""
        condicion = " OR ".join(f"n:{e}" for e in ETIQUETAS)
        self._run(f"MATCH (n) WHERE {condicion} DETACH DELETE n")

    def ejecutar_archivo(self, ruta):
        """Ejecuta un archivo .cypher: ignora líneas // y separa las sentencias por punto y coma."""
        texto = Path(ruta).read_text(encoding="utf-8")
        lineas = [linea for linea in texto.splitlines() if not linea.strip().startswith("//")]
        for sentencia in "\n".join(lineas).split(";"):
            if sentencia.strip():
                self._run(sentencia)

    def contar_nodos(self) -> dict:
        filas = self._run("MATCH (n) WHERE any(l IN labels(n) WHERE l IN $etiquetas) "
                          "UNWIND labels(n) AS etiqueta RETURN etiqueta, count(*) AS total ORDER BY etiqueta",
                          etiquetas=list(ETIQUETAS))
        return {f["etiqueta"]: f["total"] for f in filas}

    # ------------------------------------------------------------ sincronización desde PostgreSQL
    def sincronizar_recurso(self, rec):
        self._run(
            "MERGE (r:Recurso {codigo: $codigo}) "
            "SET r.nombre = $nombre, r.tipo = $tipo, r.unidad = $unidad, r.estado = $estado",
            codigo=rec.codigo, nombre=rec.nombre, tipo=rec.tipo, unidad=rec.unidad_medida, estado=rec.estado)
        if rec.calendario is not None:
            self._run(
                "MATCH (r:Recurso {codigo: $codigo}) "
                "OPTIONAL MATCH (r)-[u:USA_CALENDARIO]->(:Calendario) DELETE u "
                "WITH DISTINCT r "
                "MERGE (c:Calendario {nombre: $calendario}) "
                "MERGE (r)-[:USA_CALENDARIO]->(c)",
                codigo=rec.codigo, calendario=rec.calendario.nombre)
        for m in rec.mantenimientos:
            self._run(
                "MATCH (r:Recurso {codigo: $codigo}) "
                "MERGE (m:Mantenimiento {recurso: $codigo, desde: $desde, hasta: $hasta}) "
                "MERGE (r)-[:TIENE_MANTENIMIENTO]->(m)",
                codigo=rec.codigo, desde=m.inicio, hasta=m.fin)

    # ------------------------------------------------------------ consultas
    def sustitutos(self, codigo) -> list:
        """Códigos de los recursos que pueden sustituir a `codigo` (el estado lo valida el planificador)."""
        filas = self._run(
            "MATCH (s:Recurso)-[:SUSTITUYE_A]->(r:Recurso {codigo: $codigo}) "
            "RETURN s.codigo AS codigo ORDER BY codigo", codigo=codigo)
        return [f["codigo"] for f in filas]

    def donde_se_usa(self, codigo) -> list:
        return self._run(
            "MATCH (r:Recurso {codigo: $codigo})<-[:REQUIERE]-(op:Operacion)<-[:INCLUYE]-(ruta:Ruta) "
            "OPTIONAL MATCH (o:Orden)-[:SIGUE]->(ruta) "
            "RETURN ruta.codigo AS ruta, op.codigo AS operacion, o.codigo AS orden "
            "ORDER BY ruta, operacion, orden", codigo=codigo)

    def ordenes_en_riesgo(self) -> list:
        return self._run(
            "MATCH (r:Recurso) WHERE r.estado IN ['inactivo', 'mantenimiento'] "
            "MATCH (r)<-[:REQUIERE]-(:Operacion)<-[:INCLUYE]-(:Ruta)<-[:SIGUE]-(o:Orden) "
            "RETURN r.codigo AS recurso, r.estado AS estado, collect(DISTINCT o.codigo) AS ordenes "
            "ORDER BY recurso")
