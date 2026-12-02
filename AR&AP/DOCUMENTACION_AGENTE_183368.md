# Documentación del Agente de Priorización de Cobranza (AR/AP) - 183368

* **Matrícula:** 183368
* **Rama:** `feature/183368`
* **Tema:** AR & AP

## 1. De qué trata el agente
En el módulo de cuentas por cobrar y pagar (AR/AP) del ERP pasa mucho que se le da seguimiento primero a facturas chicas o que acaban de vencer, dejando atrás las cuentas más grandes y más atrasadas. Eso afecta el dinero disponible para operar.

Este agente ordena las facturas pendientes dando prioridad a las de cobranza (`AR`) usando la fórmula `saldo_pendiente * dias_de_atraso`. Así salen primero las más pesadas y viejas. Al final muestra la lista ordenada para que el usuario la revise y la confirme antes de guardarla en una bitácora.

## 2. Archivos que subí al repo
* `AR&AP/agente_priorizacion_183368.py`: Tiene el código principal del agente en Python. Calcula el puntaje, revisa las reglas de alerta/escalamiento, arma la propuesta y guarda la bitácora si el usuario confirma.
* `AR&AP/consultas_priorizacion_183368.cypher`: Consultas en Cypher para sacar las facturas abiertas desde Neo4j ordenadas por impacto y para detectar facturas con datos raros o incompletos.
* `tests/test_agente_priorizacion_183368.py`: Pruebas con `pytest` para comprobar que el ordenamiento sí funciona bien, que marca incidencias y que guarda la bitácora.
* `.github/workflows/agente_priorizacion_183368.yml`: Archivo de GitHub Actions para que las pruebas corran solas cada que hago push a mi rama.
* `AR&AP/DOCUMENTACION_AGENTE_183368.md`: Este archivo explicando cómo quedó todo.

## 3. Cómo funciona la priorización
1. **Cálculo de impacto:** Se multiplica el saldo pendiente por los días de atraso:
   $$\text{impacto} = \text{saldo\_pendiente} \times \text{días\_de\_atraso}$$
2. **Ordenamiento:**
   * Primero van las facturas de cobranza (`AR`) antes que las de pago (`AP`).
   * Después se ordenan de mayor a menor `puntaje_impacto`.
   * Si empatan, gana la que tenga mayor saldo, luego más días de atraso y al final por `factura_id`.
3. **Reglas básicas (urgencia y alertas):**
   * **Urgencia:** Se clasifica en `CRITICA` ($\ge 1,500,000$), `ALTA` ($\ge 300,000$), `MEDIA` ($\ge 50,000$) o `BAJA`.
   * **Alertas:** Avisa cuando una factura `AR` tiene impacto crítico o tiene saldo $\ge \$50,000$ y más de $60$ días de atraso.
   * **Escalamiento:** Marca para revisión si faltan datos, si el saldo o los días vienen en negativo/cero o si ya lleva $180$ días o más vencida.
   * **Confirmación y bitácora:** No se guarda nada hasta que se confirma (`confirmado_por_usuario=True`), y cuando se confirma se escribe un registro en un archivo `.jsonl`.

## 4. Consulta Cypher para Neo4j
Esta consulta busca los socios (`BusinessPartner`) y sus facturas (`Factura`) abiertas en Neo4j y las ordena por impacto:

```cypher
MATCH (bp:BusinessPartner)-[:TIENE_FACTURA]->(f:Factura)
WHERE f.estado IN ['ABIERTA', 'PENDIENTE', 'VENCIDA']
  AND coalesce(f.tipo_cartera, 'AR') = 'AR'
  AND coalesce(f.saldo_pendiente, 0) > 0
  AND coalesce(f.dias_de_atraso, 0) >= 0
WITH bp, f,
     toFloat(f.saldo_pendiente) AS saldo,
     toInteger(f.dias_de_atraso) AS dias_atraso,
     (toFloat(f.saldo_pendiente) * toInteger(f.dias_de_atraso)) AS puntaje_impacto
RETURN f.id AS factura_id,
       bp.id AS socio_id,
       bp.nombre AS socio_nombre,
       coalesce(f.tipo_cartera, 'AR') AS tipo_cartera,
       saldo,
       dias_atraso,
       puntaje_impacto,
       f.fecha_emision AS fecha_emision,
       f.fecha_vencimiento AS fecha_vencimiento,
       f.estado AS estado
ORDER BY puntaje_impacto DESC, saldo DESC, dias_atraso DESC;
```

## 5. Cómo correr las pruebas
Desde la carpeta raíz del proyecto en la terminal:

```bash
python -m pytest tests/test_agente_priorizacion_183368.py -v
```

Y para probar rápido el ranking en consola:

```bash
python -c "import importlib.util, sys; spec = importlib.util.spec_from_file_location('ag_mod', 'AR&AP/agente_priorizacion_183368.py'); mod = importlib.util.module_from_spec(spec); sys.modules[spec.name] = mod; spec.loader.exec_module(mod); ag = mod.AgentePriorizacionCobranza(); fs = [mod.FacturaERP('F1','C1','Cliente Pequeño',3000,50), mod.FacturaERP('F2','C2','Cliente Pesado',60000,80)]; prop = ag.generar_propuesta(fs); print(prop['ranking'])"
```

## 6. Evidencias
* **Pruebas en local (`pytest`):** Corrieron las 3 pruebas unitarias y las 3 pasaron (`3 passed`).
* **GitHub Actions:** El workflow `Agente Priorizacion AR/AP (183368)` corrió en la rama `feature/183368` (commit `ae093a8`) y terminó en verde en 19 segundos.