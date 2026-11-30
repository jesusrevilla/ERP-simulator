"""Cristian David Villanueva Venegas 183443
"""
import json
import sys
from pathlib import Path

from recap import config
from recap.bitacora import Bitacora
from recap.grafo import Grafo
from recap.procesador import Procesador
from recap.repositorio import Repositorio

BASE = Path(__file__).resolve().parent


def preparar_esquema(repo):
    repo.reiniciar_esquema()
    repo.ejecutar_sql(BASE / "sql" / "schema.sql")
    repo.ejecutar_sql(BASE / "sql" / "seed.sql")


def preparar_grafo(repo, grafo):
    grafo.reiniciar()
    for codigo in repo.listar_codigos():
        grafo.sincronizar_recurso(repo.obtener_recurso(codigo))
    grafo.ejecutar_archivo(BASE / "cypher" / "grafo.cypher")


def imprimir_tabla(titulo, datos: dict):
    print(f"\n== {titulo} ==")
    for clave, valor in datos.items():
        print(f"  {clave:<22}{valor}")


def cmd_esquema():
    repo = Repositorio(config.PG)
    try:
        preparar_esquema(repo)
        imprimir_tabla("Filas por tabla (esquema recap)", repo.contar_tablas())
        print("\nRecursos:", ", ".join(repo.listar_codigos()))
    finally:
        repo.cerrar()


def cmd_grafo():
    repo = Repositorio(config.PG)
    grafo = Grafo(**config.NEO4J)
    try:
        preparar_grafo(repo, grafo)
        imprimir_tabla("Nodos en Neo4j", grafo.contar_nodos())
        print("\nSustitutos de ENS-01:", grafo.sustitutos("ENS-01"))
        print("\nDónde se usa ENS-01:")
        for uso in grafo.donde_se_usa("ENS-01"):
            print("  ", uso)
        print("\nÓrdenes en riesgo (recursos inactivos o en mantenimiento):")
        for fila in grafo.ordenes_en_riesgo():
            print("  ", fila)
    finally:
        grafo.cerrar()
        repo.cerrar()


def linea_resultado(ev, res):
    extra = ""
    alt = res.get("alternativa")
    if alt:
        extra = f" -> {alt['tipo']} {alt['recurso']} {alt['inicio']:%Y-%m-%d %H:%M}"
    elif res.get("escalado"):
        extra = " -> ESCALADO al planeador"
    elif res.get("ordenes_afectadas"):
        extra = f" -> impacto en {', '.join(res['ordenes_afectadas'])}"
    elif res.get("usos"):
        extra = f" -> {len(res['usos'])} uso(s)"
    nombre = ev["eventType"].replace("Resource.", "")
    return (f"{ev['id']:<4}{ev.get('escenario', ''):<18}{nombre:<20}{str(res['recurso']):<8}"
            f"{res['resultado']:<10}{','.join(res['reglas'])}{extra}")


def cmd_eventos():
    repo = Repositorio(config.PG)
    grafo = Grafo(**config.NEO4J)
    bitacora = Bitacora(config.MONGO_URI, config.MONGO_DB)
    try:
        preparar_esquema(repo)
        preparar_grafo(repo, grafo)
        bitacora.reiniciar()
        procesador = Procesador(repo, grafo, bitacora, config.HORIZONTE_DIAS)
        eventos = json.loads((BASE / "eventos_ejemplo.json").read_text(encoding="utf-8"))
        print(f"{'Id':<4}{'Escenario':<18}{'Evento':<20}{'Rec.':<8}{'Resultado':<10}Reglas")
        print("-" * 100)
        for ev in eventos:
            print(linea_resultado(ev, procesador.procesar(ev)))
        imprimir_tabla("Documentos en MongoDB", bitacora.resumen())
        imprimir_tabla("Notificaciones por tipo", bitacora.notificaciones_por_tipo())
        imprimir_tabla("Filas por tabla (PostgreSQL)", repo.contar_tablas())
    finally:
        bitacora.cerrar()
        grafo.cerrar()
        repo.cerrar()


COMANDOS = {"esquema": cmd_esquema, "grafo": cmd_grafo, "eventos": cmd_eventos}

if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2 or sys.argv[1] not in COMANDOS:
        print(__doc__)
        sys.exit(1)
    COMANDOS[sys.argv[1]]()
