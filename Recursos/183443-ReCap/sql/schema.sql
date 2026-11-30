-- ReCap: esquema PostgreSQL (3.1). Se puede ejecutar varias veces sin error.
CREATE SCHEMA IF NOT EXISTS recap;

CREATE TABLE IF NOT EXISTS recap.calendario (
    id SERIAL PRIMARY KEY,
    nombre VARCHAR(80) UNIQUE NOT NULL
);

CREATE TABLE IF NOT EXISTS recap.turno (
    id SERIAL PRIMARY KEY,
    calendario_id INT NOT NULL REFERENCES recap.calendario (id) ON DELETE CASCADE,
    dia_semana SMALLINT NOT NULL CHECK (dia_semana BETWEEN 1 AND 7),
    hora_inicio TIME NOT NULL,
    hora_fin TIME NOT NULL,
    CHECK (hora_fin > hora_inicio)
);

CREATE TABLE IF NOT EXISTS recap.dia_no_laboral (
    id SERIAL PRIMARY KEY,
    calendario_id INT NOT NULL REFERENCES recap.calendario (id) ON DELETE CASCADE,
    fecha DATE NOT NULL,
    motivo VARCHAR(120),
    UNIQUE (calendario_id, fecha)
);

CREATE TABLE IF NOT EXISTS recap.recurso (
    id SERIAL PRIMARY KEY,
    codigo VARCHAR(30) UNIQUE NOT NULL,
    nombre VARCHAR(120) NOT NULL,
    tipo VARCHAR(20) NOT NULL CHECK (tipo IN ('maquina', 'mano_obra', 'otro')),
    unidad_medida VARCHAR(20) NOT NULL CHECK (length(trim(unidad_medida)) > 0),
    estado VARCHAR(20) NOT NULL DEFAULT 'activo' CHECK (estado IN ('activo', 'inactivo', 'mantenimiento')),
    calendario_id INT REFERENCES recap.calendario (id),
    creado_en TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS recap.capacidad_recurso (
    recurso_id INT PRIMARY KEY REFERENCES recap.recurso (id) ON DELETE CASCADE,
    capacidad_diaria NUMERIC(10, 2) NOT NULL CHECK (capacidad_diaria >= 0),
    unidades_simultaneas INT NOT NULL CHECK (unidades_simultaneas >= 1),
    rendimiento NUMERIC(5, 2) NOT NULL DEFAULT 1 CHECK (rendimiento > 0)
);

CREATE TABLE IF NOT EXISTS recap.mantenimiento (
    id SERIAL PRIMARY KEY,
    recurso_id INT NOT NULL REFERENCES recap.recurso (id) ON DELETE CASCADE,
    tipo VARCHAR(20) NOT NULL CHECK (tipo IN ('preventivo', 'correctivo')),
    desde TIMESTAMPTZ NOT NULL,
    hasta TIMESTAMPTZ NOT NULL,
    CHECK (hasta > desde)
);

CREATE TABLE IF NOT EXISTS recap.asignacion (
    id SERIAL PRIMARY KEY,
    recurso_id INT NOT NULL REFERENCES recap.recurso (id) ON DELETE CASCADE,
    orden_codigo VARCHAR(40) NOT NULL,
    ruta_codigo VARCHAR(40),
    inicio TIMESTAMPTZ NOT NULL,
    fin TIMESTAMPTZ NOT NULL,
    carga NUMERIC(10, 2) NOT NULL CHECK (carga > 0),
    estado VARCHAR(20) NOT NULL CHECK (estado IN ('aprobada', 'bloqueada')),
    CHECK (fin > inicio)
);

CREATE INDEX IF NOT EXISTS idx_asignacion_recurso_tiempo ON recap.asignacion (recurso_id, inicio, fin);
CREATE INDEX IF NOT EXISTS idx_mantenimiento_recurso_tiempo ON recap.mantenimiento (recurso_id, desde, hasta);
