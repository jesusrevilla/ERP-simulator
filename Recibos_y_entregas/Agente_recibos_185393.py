import argparse
import json
import os
import time
from pathlib import Path
from decimal import Decimal


def ruta_eventos():
    if os.getenv('EVENTOS_JSON'):
        return Path(os.environ['EVENTOS_JSON'])
    carpeta = Path(__file__).resolve().parent
    candidatos = [p for p in (carpeta / 'eventos.json', carpeta.parent / 'eventos.json') if p.is_file()]
    if len(candidatos) != 1:
        raise ValueError('Indica la ruta exacta de eventos.json mediante EVENTOS_JSON')
    return candidatos[0]


def leer_eventos(ruta=None):
    with (Path(ruta) if ruta is not None else ruta_eventos()).open(encoding='utf-8-sig') as f:
        datos = json.load(f)
    return [dict(m, step_code=a['step_code'], line_id=l['line_id'], machine_id=q['machine_id'])
            for l in datos['isa_95_hierarchy']['manufacturing_lines']
            if l['line_id'] == 'LINE-INBOUND-01'
            for q in l['machines'] for a in q['sequence_activities'] for m in a['messages']]


def contexto(eventos):
    def unico(pred):
        encontrados = [m for m in eventos if pred(m['payload'])]
        if len(encontrados) != 1:
            raise ValueError('Se esperaba exactamente un evento por tipo de recepción')
        return encontrados[0]
    orden = unico(lambda p: p.get('operation') == 'GET_PURCHASE_ORDER')['payload']
    items = unico(lambda p: p.get('operation') == 'RESPONSE_PO_LINES')['payload']['items_expected']
    regla = unico(lambda p: p.get('rule_id') == 'RN-03')
    if len(items) != 1 or items[0]['qty'] != regla['payload']['ordered_qty']:
        raise ValueError('No se puede asociar RN-03 inequívocamente al artículo')
    return orden, items[0], regla


def validar(eventos, cantidad=None):
    orden, item, regla = contexto(eventos)
    p = regla['payload']
    cantidad = p['received_qty'] if cantidad is None else cantidad
    limite = Decimal(str(p['ordered_qty'])) * (1 + Decimal(str(p['tolerance_limit_pct'])) / 100)
    if orden['status'] != 'Approved' or cantidad <= 0:
        decision = 'RECHAZAR'
    elif cantidad > limite:
        decision = 'SOLICITAR_AUTORIZACION'
    else:
        decision = 'CONTINUAR'
    return {'msg_id': regla['msg_id'], 'orden': orden['po_number'], 'articulo': item['item_id'],
            'cantidad_solicitada': p['ordered_qty'], 'cantidad_recibida': cantidad,
            'tolerancia_pct': p['tolerance_limit_pct'], 'limite': float(limite),
            'regla': 'RN-03', 'decision': decision,
            'modo': 'evento original' if cantidad == p['received_qty'] else 'simulacion'}


def conectar():
    from neo4j import GraphDatabase
    return GraphDatabase.driver('bolt://' + os.getenv('NEO4J_HOST', 'localhost') + ':' + os.getenv('NEO4J_PORT', '7687'),
                                auth=(os.getenv('NEO4J_USER', 'neo4j'), os.getenv('NEO4J_PASSWORD', 'password')))


def esperar():
    for i in range(30):
        try:
            with conectar() as driver:
                driver.verify_connectivity()
            print('Neo4j listo')
            return
        except Exception as e:
            print(f'Intento {i+1}: {type(e).__name__}')
            time.sleep(5)
    raise RuntimeError('Neo4j no disponible')


def cargar(ruta=None):
    eventos = leer_eventos(ruta)
    contexto(eventos)
    filas = [dict(m, payload_json=json.dumps(m['payload'], ensure_ascii=False)) for m in eventos]
    with conectar() as driver:
        driver.execute_query('''UNWIND $filas AS f
        MERGE (e:EventoRecepcion185393 {msg_id: f.msg_id})
        SET e.payload_json=f.payload_json, e.timestamp=f.timestamp,
            e.sender=f.sender, e.receiver=f.receiver, e.step_code=f.step_code
        MERGE (a:ActividadRecepcion185393 {step_code:f.step_code, machine_id:f.machine_id})
        MERGE (a)-[:CONTIENE]->(e)''', filas=filas)
    print(f'Eventos inbound cargados: {len(filas)}')


def leer_grafo(ruta=None):
    ids = [m['msg_id'] for m in leer_eventos(ruta)]
    with conectar() as driver:
        registros, _, _ = driver.execute_query('MATCH (e:EventoRecepcion185393) WHERE e.msg_id IN $ids RETURN e.msg_id AS msg_id, e.payload_json AS payload', ids=ids)
    eventos = [{'msg_id': r['msg_id'], 'payload': json.loads(r['payload'])} for r in registros]
    if len(eventos) != len(ids):
        raise RuntimeError('Grafo incompleto')
    return eventos


def demo():
    entrada = os.getenv('CANTIDAD_RECIBIDA', '').strip()
    cantidad = int(entrada) if entrada else None
    print(json.dumps(validar(leer_grafo(), cantidad), ensure_ascii=False, indent=2))


def test_evento_original():
    r = validar(leer_eventos())
    assert r['decision'] == 'CONTINUAR' and r['cantidad_recibida'] == 105


def test_exceso():
    assert validar(leer_eventos(), 106)['decision'] == 'SOLICITAR_AUTORIZACION'


def test_cero():
    assert validar(leer_eventos(), 0)['decision'] == 'RECHAZAR'


def test_negativo():
    assert validar(leer_eventos(), -1)['decision'] == 'RECHAZAR'


def test_orden_no_aprobada():
    eventos = leer_eventos()
    contexto(eventos)[0]['status'] = 'Pending'
    assert validar(eventos)['decision'] == 'RECHAZAR'


def test_grafo():
    assert validar(leer_grafo()) == validar(leer_eventos())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Agente de recepción de compras 185393')
    parser.add_argument('eventos', type=Path, help='Ruta del archivo eventos.json')
    args = parser.parse_args()
    eventos = leer_eventos(args.eventos)
    contexto(eventos)
    esperar()
    cargar(args.eventos)
    resultado = validar(leer_grafo(args.eventos))
    print(json.dumps(resultado, ensure_ascii=False, indent=2))
