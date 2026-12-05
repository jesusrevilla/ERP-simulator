# Contrato funcional de integración con IA

## Principio
Los agentes IA apoyan la decisión, pero no sustituyen las validaciones deterministas ni confirman operaciones financieras/inventario sin autorización humana. El ERP conserva la autoridad sobre OC, OP, inventario y transacciones.

## Entradas autorizadas
- Requerimiento neto por material y fecha.
- Estado de homologación del proveedor, MOQ/MPQ y Lead Time.
- Órdenes de compra enviadas y ventana fija.
- Inventario físico, reservado y entradas confirmadas.
- Fechas compromiso y prioridad de OP.

## Salidas permitidas
- Alerta al comprador sobre posible excedente si cae la demanda dentro del horizonte fijo.
- Recomendación de proveedor alternativo solo entre proveedores homologados y activos.
- Ranking de OP que compiten por material crítico con explicación basada en fecha compromiso.
- Propuesta de compra por faltante calculado por el ERP.

## Reglas de seguridad y control
1. No permitir que la IA modifique o cancele automáticamente una OC enviada.
2. No permitir que la IA libere una OP si el ERP no confirma disponibilidad y reserva.
3. Respetar autorización por monto y segregación de funciones.
4. Registrar prompt/version de modelo, entradas relevantes, recomendación, actor aprobador y resultado.
5. Enviar a la IA datos mínimos necesarios; no enviar credenciales ni datos personales innecesarios.
6. Toda recomendación deberá incluir `correlationId`, `reasonCodes`, datos usados y caducidad.

## Casos de decisión
| Caso | Condición | Recomendación | Aprobación |
|---|---|---|---|
| Caída de demanda | OC enviada y fecha dentro de horizonte fijo | Calcular excedente, mostrar opciones (consumir después, renegociar, reprogramar futuras propuestas) | Comprador |
| Proveedor bloqueado | Proveedor de propuesta deja de estar homologado | Ordenar proveedores alternativos homologados por Lead Time, costo y desempeño disponible | Comprador |
| Competencia de OP | Dos o más OP requieren el mismo material limitado | Priorizar por fecha compromiso y criticidad; proponer OC por faltante | Planeador / Compras |

## Ejemplo de respuesta de agente
```json
{
  "recommendationId": "UUID",
  "scenario": "SUPPLIER_BLOCKED",
  "correlationId": "UUID",
  "recommendedSupplierCode": "SUP-ALT-01",
  "reasonCodes": ["APPROVED_SUPPLIER", "LOWER_WORKING_DAY_LEAD_TIME"],
  "requiresHumanApproval": true,
  "expiresAt": "2026-12-03T18:00:00Z"
}
```
