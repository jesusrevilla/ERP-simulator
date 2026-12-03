-- PostgreSQL: fuente de ordenes de compra y recepciones
CREATE TABLE IF NOT EXISTS proveedor (id TEXT PRIMARY KEY, nombre TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS orden_compra (
  oc TEXT PRIMARY KEY,
  proveedor_id TEXT REFERENCES proveedor(id),
  componente_id TEXT NOT NULL,
  fecha_emision DATE NOT NULL,
  fecha_prometida DATE NOT NULL,
  fecha_recepcion DATE,
  monto NUMERIC(12,2)
);

-- Lead time real contra prometido por proveedor y componente
SELECT proveedor_id, componente_id,
       COUNT(*)                                             AS entregas,
       AVG(fecha_recepcion - fecha_emision)                 AS lt_real_media,
       STDDEV_SAMP(fecha_recepcion - fecha_emision)         AS lt_real_desv,
       PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY fecha_recepcion - fecha_emision) AS lt_real_p95,
       AVG((fecha_recepcion - fecha_emision) - (fecha_prometida - fecha_emision)) AS retraso_promedio
FROM orden_compra
WHERE fecha_recepcion IS NOT NULL
GROUP BY proveedor_id, componente_id
ORDER BY proveedor_id, componente_id;
