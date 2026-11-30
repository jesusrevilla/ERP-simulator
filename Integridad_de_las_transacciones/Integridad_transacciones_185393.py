"""Carga y auditoría de eventos de pago ERP - David Torres, 185393."""
import argparse
import json
import os
from datetime import datetime
from decimal import Decimal
from pathlib import Path


def validar(data):
    eventos = data['event_sequence']
    def exigir(condicion, mensaje):
        if not condicion:
            raise ValueError(mensaje)
    exigir(len(eventos) == 12, 'Se esperan los 12 pasos del flujo de pago')
    for campo in ('event_id', 'idempotency_key'):
        valores = [e[campo] for e in eventos]
        exigir(all(valores) and len(set(valores)) == len(valores), f'Duplicados o valores vacíos: {campo}')
    exigir([e['step'] for e in eventos] == list(range(1, 13)), 'Secuencia incorrecta')
    fechas = [datetime.fromisoformat(e['timestamp_utc']) for e in eventos]
    exigir(all(e['timestamp_utc'].endswith('Z') for e in eventos) and fechas == sorted(fechas), 'Fechas UTC fuera de orden')
    exigir(len({e['transaction_context']['saga_id'] for e in eventos}) == 1, 'Saga inconsistente')
    nombres = ['InvoiceApprovedForPaymentEvent', 'PaymentBatchCreatedEvent', 'AccountBalanceReserveRequestedEvent', 'AccountBalanceReservedEvent', 'PaymentInstructionGeneratedEvent', 'BankingGatewayPayloadSignedEvent', 'BankTransactionDispatchedEvent', 'BankTransactionSettledEvent', 'GeneralLedgerPostedEvent', 'VendorBalanceUpdatedEvent', 'MaterialVendorStatusUnblockedEvent', 'PaymentSagaCompletedEvent']
    exigir([e['event_name'] for e in eventos] == nombres, 'Tipos de evento fuera de orden')
    a,b,c,d,e,f,g,h,i,j,k,l = [x['payload'] for x in eventos]
    monto = lambda x: Decimal(str(x))
    total = monto(a['total_amount'])
    exigir(total > 0 and a['purchase_order_id'] and a['receiving_report_id'] and a['approval_chain'], 'Factura sin referencias o aprobaciones')
    exigir(a['invoice_id'] in b['included_invoices'] and b['item_count'] == len(b['included_invoices']), 'Lote inconsistente')
    exigir(c['reservation_id'] == d['reservation_id'] == i['reservation_id_released'] and c['account_id'] == d['account_id'] and d['status'] == 'RESERVED_SUCCESSFULLY', 'Reserva inconsistente')
    exigir(all(monto(x) == total for x in (c['amount_to_reserve'], d['reserved_balance_total'], e['amount'], h['transferred_amount'])), 'Importes de pago inconsistentes')
    exigir(e['instruction_id'] == f['instruction_id'] == g['instruction_id'] and g['bank_tracking_id'] == h['bank_tracking_id'], 'Referencias bancarias inconsistentes')
    entradas = i['entries']
    exigir(all(x['type'] in ('DEBIT','CREDIT') and monto(x['amount']) >= 0 and x['currency'] == a['currency'] for x in entradas), 'Asiento inválido')
    debe = sum(monto(x['amount']) for x in entradas if x['type'] == 'DEBIT')
    haber = sum(monto(x['amount']) for x in entradas if x['type'] == 'CREDIT')
    exigir(debe == haber == total, 'RN-02: asiento desbalanceado')
    exigir(j['invoice_id'] == a['invoice_id'] and j['vendor_id'] == a['vendor_id'] == k['vendor_id'] and j['payment_reference'] == i['journal_entry_id'], 'Referencias contables inconsistentes')
    exigir(monto(j['previous_outstanding_balance']) - monto(j['current_outstanding_balance']) == total and j['invoice_status_after'] == 'PAID', 'Saldo inconsistente')
    exigir(l['saga_status'] == 'SUCCESS' and l['compensation_plan_active'] is False, 'Saga no completada')
    print(f'Validación documental correcta: {len(eventos)} eventos; Debe={debe}; Haber={haber}')
    return eventos


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('json_path', type=Path)
    parser.add_argument('--solo-validar', action='store_true')
    args = parser.parse_args()
    data = json.loads(args.json_path.read_text(encoding='utf-8-sig'))
    eventos = validar(data)
    if args.solo_validar:
        return
    from pymongo import MongoClient
    from pymongo.errors import DuplicateKeyError
    from bson.decimal128 import Decimal128
    def bson_value(value):
        if isinstance(value, float):
            return Decimal128(str(value))
        if isinstance(value, dict):
            return {k: bson_value(v) for k,v in value.items()}
        if isinstance(value, list):
            return [bson_value(v) for v in value]
        return value
    with MongoClient(os.getenv('MONGO_URI', 'mongodb://localhost:27017'), serverSelectionTimeoutMS=60000) as client:
        client.admin.command('ping')
        db = client[os.getenv('MONGO_DB', 'erpdb')]
        col = db['integridad_transacciones_185393']
        col.create_index('event_id', unique=True)
        col.create_index('idempotency_key', unique=True)
        nuevos = repetidos = 0
        for evento in eventos:
            doc = bson_value(evento)
            doc['metadata_origen'] = bson_value({k:v for k,v in data.items() if k != 'event_sequence'})
            try:
                col.insert_one(dict(doc))
                nuevos += 1
            except DuplicateKeyError:
                anterior = col.find_one({'event_id': evento['event_id']}, {'_id': 0})
                if anterior != doc:
                    raise ValueError('Conflicto de idempotencia: ' + evento['event_id'])
                repetidos += 1
        ids = [e['event_id'] for e in eventos]
        cantidad = col.count_documents({'event_id': {'$in': ids}})
        if cantidad != len(eventos):
            raise RuntimeError('Carga incompleta')
        print(f'MongoDB: {db.name}.{col.name}; nuevos={nuevos}; repetidos={repetidos}; verificados={cantidad}')
        for doc in col.find({'event_id': {'$in': ids}}, {'_id':0,'step':1,'event_id':1,'event_name':1}).sort('step',1):
            print(doc['step'], doc['event_id'], doc['event_name'])


if __name__ == '__main__':
    main()
