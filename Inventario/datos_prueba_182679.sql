-- Datos de ejemplo para las consultas y las evidencias (matrícula 182679).
-- Requiere tablas_item_182679.sql y funciones_uom_182679.sql. Idempotente.
BEGIN;

INSERT INTO udm (name, unidad_base) VALUES
  ('Piezas y cajas', 'PZA'), ('Peso', 'KG'), ('Volumen', 'L'), ('Sin equivalencias', 'UN')
ON CONFLICT (name) DO NOTHING;

INSERT INTO udm_conversiones (udm_id, udm_codigo, factor_a_base)
SELECT udm_id, v.code, v.factor
  FROM (VALUES ('Piezas y cajas','CAJA',50), ('Piezas y cajas','DOCENA',12),
               ('Peso','G',0.001), ('Peso','TON',1000),
               ('Volumen','ML',0.001)) AS v(grp, code, factor)
  JOIN udm g ON g.name = v.grp
ON CONFLICT DO NOTHING;

INSERT INTO item (codigo, descripcion, es_de_venta, es_de_compra, es_inventario,
                  es_por_lotes, es_por_serie, metodo_contable, costo_estandar, costo_promedio, udm_id)
SELECT v.codigo, v.descr, v.venta, v.compra, v.inv, v.lotes, v.serie, v.metodo::metodo_contable, v.cstd, v.cprom, g.udm_id
  FROM (VALUES
    ('A1','Tornillo hexagonal',            TRUE,  TRUE,  TRUE,  TRUE,  FALSE,'PROMEDIO_MOVIL', 0,   1.25,'Piezas y cajas'),
    ('A2','Laptop 14"',                    TRUE,  TRUE,  TRUE,  FALSE, TRUE, 'FIFO',      0,   9500,'Piezas y cajas'),
    ('A3','Empaque genérico',              FALSE, TRUE,  TRUE,  FALSE, FALSE,'ESTANDAR',  0,   0,   'Piezas y cajas'),
    ('S1','Servicio de instalación',       TRUE,  FALSE, FALSE, FALSE, FALSE,'ESTANDAR',  350, 0,   'Sin equivalencias'),
    ('M1','Harina',                        TRUE,  TRUE,  TRUE,  TRUE,  FALSE,'ESTANDAR',  18,  17.5,'Peso'),
    ('I1','Consumible interno de limpieza',FALSE, FALSE, TRUE,  FALSE, FALSE,'PROMEDIO_MOVIL',  0,   4.2, 'Volumen')
  ) AS v(codigo, descr, venta, compra, inv, lotes, serie, metodo, cstd, cprom, grp)
  JOIN udm g ON g.name = v.grp
ON CONFLICT (codigo) DO NOTHING;

COMMIT;