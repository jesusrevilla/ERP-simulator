-- ReCap: datos semilla (3.1). Se ejecuta justo después de schema.sql sobre un esquema vacío.

INSERT INTO recap.calendario (nombre) VALUES ('Matutino');

-- Lunes a viernes, 08:00 a 16:00
INSERT INTO recap.turno (calendario_id, dia_semana, hora_inicio, hora_fin)
SELECT c.id, d, TIME '08:00', TIME '16:00'
FROM recap.calendario c, generate_series(1, 5) AS d
WHERE c.nombre = 'Matutino';

INSERT INTO recap.dia_no_laboral (calendario_id, fecha, motivo)
SELECT id, DATE '2026-12-25', 'Navidad' FROM recap.calendario WHERE nombre = 'Matutino';

INSERT INTO recap.recurso (codigo, nombre, tipo, unidad_medida, estado, calendario_id)
SELECT v.codigo, v.nombre, v.tipo, v.unidad, v.estado,
       (SELECT id FROM recap.calendario WHERE nombre = 'Matutino' AND v.con_calendario)
FROM (VALUES
    ('ENS-01', 'Ensambladora línea 1', 'maquina', 'horas', 'activo', TRUE),
    ('ENS-02', 'Ensambladora línea 2', 'maquina', 'horas', 'activo', TRUE),
    ('SOL-01', 'Soldadora 1', 'maquina', 'horas', 'mantenimiento', TRUE),
    ('OP-01', 'Operador de ensamble', 'mano_obra', 'horas', 'activo', TRUE),
    ('PRU-01', 'Banco de pruebas', 'maquina', 'horas', 'inactivo', TRUE),
    ('INS-01', 'Estación de inspección', 'maquina', 'horas', 'activo', FALSE)
) AS v (codigo, nombre, tipo, unidad, estado, con_calendario);

INSERT INTO recap.capacidad_recurso (recurso_id, capacidad_diaria, unidades_simultaneas, rendimiento)
SELECT id, 8, 1, 1.0 FROM recap.recurso;

INSERT INTO recap.mantenimiento (recurso_id, tipo, desde, hasta)
SELECT id, 'preventivo', TIMESTAMPTZ '2026-12-03 10:00:00+00', TIMESTAMPTZ '2026-12-03 14:00:00+00'
FROM recap.recurso WHERE codigo = 'ENS-01';

INSERT INTO recap.asignacion (recurso_id, orden_codigo, ruta_codigo, inicio, fin, carga, estado)
SELECT id, 'OC-1001', 'RUT-ENS', TIMESTAMPTZ '2026-12-01 08:00:00+00', TIMESTAMPTZ '2026-12-01 14:00:00+00', 6, 'aprobada'
FROM recap.recurso WHERE codigo = 'ENS-01';

INSERT INTO recap.asignacion (recurso_id, orden_codigo, ruta_codigo, inicio, fin, carga, estado)
SELECT id, 'OC-1002', 'RUT-ENS', TIMESTAMPTZ '2026-12-01 08:00:00+00', TIMESTAMPTZ '2026-12-01 12:00:00+00', 4, 'aprobada'
FROM recap.recurso WHERE codigo = 'OP-01';
