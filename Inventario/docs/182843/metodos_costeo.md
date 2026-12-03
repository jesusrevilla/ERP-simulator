# Metodos de valuacion

## FIFO
Consume primero las capas de entrada mas antiguas por received_at. Ejemplo: 10 unidades a $5 y 10 a $7; salida de 15 = 10×5 + 5×7 = **$85**.

## Promedio movil
Cada recepcion recalcula avg_cost = (q0*c0 + q1*c1)/(q0+q1). Con 10×$5 y 10×$7 el promedio es **$6**; una salida de 15 se valua en **$90**.

## Costo estandar
La salida se valua con item.standard_cost; las capas se descargan para conservar el control de existencia. La variacion contable no esta definida en el issue.
