# Agente de recomendación de proveedores alternativos — 177876

**Issue:** [#453](https://github.com/jesusrevilla/ERP-simulator/issues/453)
**Alumno:** Bruno Axel Puente Luna
**Módulo:** Reglas de Órdenes de Compra (OC) y Órdenes de Producción (OP)

## Propósito

Evaluar proveedores alternativos para un material requerido cuando el proveedor inicialmente considerado no es elegible. El agente aplica reglas deterministas de elegibilidad y un criterio de utilidad ordenado para recomendar una alternativa explicable.

## Alineación con el repositorio

- `Business-Partners/sql/supplier_rules.sql` aporta la relación proveedor-material, proveedor preferente, `lead_time_days`, `moq` y `order_multiple`.
- `Business-Partners/CristianGodinez/business_partner_events_cristian.py` proyecta el estado del Business Partner: tipo, activo y bloqueos por ámbito (`PURCHASES`).
- `Business-Partners/business-partners.md` identifica como integración pendiente vincular `supplier_code` con el `CardCode` antes de convertir una recomendación MRP en OC.
- `reglas_oc_y_op/eventos_isa95/actividad2_181591.json` documenta `RN-OC-02` (proveedor activo y con homologación vigente) y `RN-OC-01` (MOQ/MPQ).
- `datos/05_Contrato_de_Integracion_IA.md` define el caso `SUPPLIER_BLOCKED`, la explicación mediante `reasonCodes`, `correlationId`, caducidad y aprobación humana.

## Reglas de elegibilidad

1. Debe existir un mapeo explícito y verificable entre `supplier_code` y `CardCode` mediante `supplier_business_partner_map`; los códigos pueden ser distintos.
2. El socio debe ser proveedor (`bp_type = V`) y estar activo.
3. No debe estar bloqueado para compras (`PURCHASES` o `ALL`).
4. La homologación debe estar explícitamente confirmada. Si no hay dato vigente, se excluye la alternativa (fail closed).
5. Debe existir una regla de suministro para el material solicitado.
6. Debe tener `lead_time_days`, `moq` y `order_multiple` válidos.
7. Si existe una fecha límite expresada como días disponibles, el Lead Time no debe excederla.
8. Si hay información explícita de capacidad y es insuficiente, el proveedor se excluye.

## Cálculo de cantidad

Se aplica RN-OC-01:

`cantidad_sugerida = ceil(max(requerimiento_neto, MOQ) / MPQ) * MPQ`

## Criterio de ranking

Se aplica orden lexicográfico, sin pesos arbitrarios:

1. Menor Lead Time.
2. Menor precio unitario, si está disponible.
3. Mayor desempeño, si está disponible.
4. Proveedor preferente como desempate.
5. Código para hacer el resultado determinista.

Los campos de precio, desempeño y capacidad son opcionales porque no están todos presentes en `supplier_rules.sql`. El agente no inventa valores faltantes y los deja visibles en la recomendación.

## Salida y seguridad

La salida incluye `recommendationId`, `scenario`, `correlationId`, `reasonCodes`, datos usados, alternativa recomendada, descartes, `requiresHumanApproval` y `expiresAt`. El agente no crea OC ni modifica proveedores, compras o inventario.

## Integración del MVP y pendientes productivos

El MVP local integra PostgreSQL mediante `postgres_repository.py`. Consulta las reglas de suministro, el mapeo explícito entre `supplier_code` y `CardCode`, y la vigencia de homologación.

Los estados de Business Partners se proyectan desde el catálogo didáctico existente. Este catálogo está identificado como simulado y no representa una conexión empresarial en vivo.

La integración productiva todavía requiere una fuente empresarial autorizada para los estados BP y la homologación, además de información verificable sobre precios, desempeño y capacidad.

## Ejecutar pruebas

Desde la raíz del repositorio:

```bash
pytest -q tests/test_agente_recomendacion_177876.py
```


## Integración PostgreSQL — MVP local

### Tablas utilizadas

| Tabla | Función |
|---|---|
| `materials` | Identifica el material requerido |
| `supplier_rules` | Lead Time, MOQ, MPQ y proveedor preferente |
| `supplier_business_partner_map` | Relaciona el código de proveedor con CardCode |
| `supplier_homologations` | Estado y vigencia de homologación |

`mrp_recommendations` permanece disponible en el esquema, pero el agente no inserta recomendaciones ni genera órdenes de compra.

### Configuración y ejecución

La instancia local utiliza `docker-compose.postgres.yml` y la base `erp_agent_177876`.

La contraseña se mantiene fuera del repositorio:

`export PG_AGENT_PASSWORD="$(cat "$HOME/.config/erp-agent-177876/postgres_password")"`

Para iniciar PostgreSQL:

`docker compose --env-file /dev/null -f reglas_oc_y_op/agente_proveedores_177876/docker-compose.postgres.yml up -d`

Para ejecutar la prueba positiva:

`python -m reglas_oc_y_op.agente_proveedores_177876.integration_demo`

### Prueba transaccional

La demostración utiliza cinco proveedores ficticios para verificar mapeos, bloqueos, homologaciones aprobadas, suspendidas y vencidas.

Las filas SQL se insertan en una transacción que termina con `ROLLBACK`. Al finalizar se verifica que no permanezcan las reglas, los mapeos ni las homologaciones de prueba.

Los estados BP adicionales se construyen en memoria exclusivamente para esta demostración.

### Limitaciones

- El catálogo BP es didáctico, no una fuente empresarial en vivo.
- Los precios, el desempeño y la capacidad no están disponibles en las reglas actuales y no se inventan.
- No se crean órdenes de compra ni se modifica el inventario.
- Todas las recomendaciones requieren aprobación humana.
