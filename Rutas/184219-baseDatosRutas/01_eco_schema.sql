-- =====================================================================
--  Control de Cambios de Ingenieria (ECO) y Trazabilidad Historica
--  de Hojas de Ruta - 184219
--
--  Requiere: Rutas/Scheme.sql (hoja_ruta, hoja_ruta_operacion, ...)
--  Fuentes:
--    [BPMN]  README_BPMN_hojas_de_ruta.md  RF-06 / RN-13 (versiones),
--            RN-12 (segregacion), RN-14 (hoja vigente), RN-15 / F3
--    [RUTAS] Rutas.md  C1 (secuencia correlativa), D3 (reenumeracion)
-- =====================================================================

BEGIN;

-- ---------------------------------------------------------------------
-- 1. Solicitud de cambio de ingenieria (ECO)
-- ---------------------------------------------------------------------
-- Un ECO documenta por que, quien y desde cuando cambia una hoja de ruta
-- liberada. Al implementarse genera la version siguiente (RF-06 / RN-13).
CREATE TABLE eco_solicitud (
    eco_id                  INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    folio                   VARCHAR(20)   NOT NULL UNIQUE,
    hoja_ruta_id            INTEGER       NOT NULL REFERENCES hoja_ruta (hoja_ruta_id),
    hoja_ruta_nueva_id      INTEGER       UNIQUE REFERENCES hoja_ruta (hoja_ruta_id),
    tipo_cambio             VARCHAR(15)   NOT NULL
                            CHECK (tipo_cambio IN ('TIEMPO', 'CENTRO_TRABAJO', 'SECUENCIA',
                                                   'OPERACION', 'MIXTO')),
    -- Los agentes de otros equipos tambien pueden levantar un ECO
    origen                  VARCHAR(20)   NOT NULL DEFAULT 'MANUAL'
                            CHECK (origen IN ('MANUAL', 'AGENTE_TIEMPOS', 'AGENTE_CUELLOS',
                                              'CALIDAD', 'PROVEEDOR')),
    prioridad               VARCHAR(10)   NOT NULL DEFAULT 'MEDIA'
                            CHECK (prioridad IN ('BAJA', 'MEDIA', 'ALTA', 'URGENTE')),
    motivo                  VARCHAR(500)  NOT NULL CHECK (btrim(motivo) <> ''),
    estatus                 VARCHAR(12)   NOT NULL DEFAULT 'ABIERTA'
                            CHECK (estatus IN ('ABIERTA', 'EN_REVISION', 'APROBADA',
                                               'RECHAZADA', 'IMPLEMENTADA', 'CANCELADA')),
    fecha_efectividad       DATE          NOT NULL,
    solicitado_por          INTEGER       NOT NULL REFERENCES usuario (usuario_id),
    solicitado_en           TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    aprobado_por            INTEGER       REFERENCES usuario (usuario_id),
    aprobado_en             TIMESTAMP,
    implementado_en         TIMESTAMP,
    comentario_revision     VARCHAR(300),
    -- RN-12: quien solicita el cambio no lo aprueba
    CONSTRAINT ck_eco_segregacion
        CHECK (aprobado_por IS NULL OR aprobado_por <> solicitado_por),
    CONSTRAINT ck_eco_aprobacion
        CHECK (estatus NOT IN ('APROBADA', 'IMPLEMENTADA')
               OR (aprobado_por IS NOT NULL AND aprobado_en IS NOT NULL)),
    CONSTRAINT ck_eco_implementacion
        CHECK (estatus <> 'IMPLEMENTADA'
               OR (hoja_ruta_nueva_id IS NOT NULL AND implementado_en IS NOT NULL)),
    CONSTRAINT ck_eco_rechazo
        CHECK (estatus <> 'RECHAZADA'
               OR (comentario_revision IS NOT NULL AND btrim(comentario_revision) <> '')),
    CONSTRAINT ck_eco_versiones_distintas
        CHECK (hoja_ruta_nueva_id IS NULL OR hoja_ruta_nueva_id <> hoja_ruta_id)
);

-- ---------------------------------------------------------------------
-- 2. Detalle del cambio por operacion
-- ---------------------------------------------------------------------
-- La operacion se identifica por su etapa (etapa_ruta_id): AGREGAR una
-- etapa nueva, MODIFICAR o ELIMINAR una etapa de la version base.
-- Las columnas nulas en MODIFICAR significan "conservar el valor actual".
CREATE TABLE eco_detalle (
    eco_detalle_id          INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    eco_id                  INTEGER       NOT NULL
                            REFERENCES eco_solicitud (eco_id) ON DELETE CASCADE,
    accion                  VARCHAR(10)   NOT NULL
                            CHECK (accion IN ('AGREGAR', 'MODIFICAR', 'ELIMINAR')),
    etapa_ruta_id           INTEGER       NOT NULL REFERENCES etapa_ruta (etapa_ruta_id),
    -- Posicion deseada en la nueva version (obligatoria al AGREGAR)
    secuencia_destino       INTEGER       CHECK (secuencia_destino >= 1),
    centro_trabajo_id       INTEGER       REFERENCES centro_trabajo (centro_trabajo_id),
    descripcion             VARCHAR(200),
    tiempo_preparacion_min  NUMERIC(10,2) CHECK (tiempo_preparacion_min >= 0),
    tiempo_ejecucion_min    NUMERIC(10,2) CHECK (tiempo_ejecucion_min > 0),
    dias_espera             INTEGER       CHECK (dias_espera >= 0),
    justificacion           VARCHAR(300),
    CONSTRAINT uq_eco_detalle_etapa UNIQUE (eco_id, etapa_ruta_id),
    CONSTRAINT ck_eco_detalle_agregar
        CHECK (accion <> 'AGREGAR'
               OR (secuencia_destino IS NOT NULL AND centro_trabajo_id IS NOT NULL
                   AND tiempo_ejecucion_min IS NOT NULL)),
    CONSTRAINT ck_eco_detalle_modificar
        CHECK (accion <> 'MODIFICAR'
               OR num_nonnulls(secuencia_destino, centro_trabajo_id, descripcion,
                               tiempo_preparacion_min, tiempo_ejecucion_min, dias_espera) > 0)
);

-- ---------------------------------------------------------------------
-- 3. Auditoria de cambios en el maestro de rutas
-- ---------------------------------------------------------------------
-- Una fila por INSERT / UPDATE / DELETE en hoja_ruta y hoja_ruta_operacion.
-- "cambios" guarda solo las columnas que cambiaron: {"col": [antes, despues]}.
-- eco_id se toma de la variable de sesion erp.eco_id cuando el cambio
-- lo hace fn_eco_implementar.
CREATE TABLE eco_auditoria (
    auditoria_id        BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tabla               VARCHAR(40)   NOT NULL,
    operacion           CHAR(1)       NOT NULL CHECK (operacion IN ('I', 'U', 'D')),
    registro_id         INTEGER       NOT NULL,
    hoja_ruta_id        INTEGER       NOT NULL,
    eco_id              INTEGER       REFERENCES eco_solicitud (eco_id),
    datos_anteriores    JSONB,
    datos_nuevos        JSONB,
    cambios             JSONB,
    usuario_bd          TEXT          NOT NULL DEFAULT current_user,
    fecha               TIMESTAMPTZ   NOT NULL DEFAULT clock_timestamp()
);

-- ---------------------------------------------------------------------
-- 4. Indices
-- ---------------------------------------------------------------------
-- Parcial: los agentes solo consultan ECO que siguen en proceso
CREATE INDEX ix_eco_solicitud_pendiente ON eco_solicitud (estatus, fecha_efectividad)
    WHERE estatus IN ('ABIERTA', 'EN_REVISION', 'APROBADA');
CREATE INDEX ix_eco_solicitud_hoja      ON eco_solicitud (hoja_ruta_id);
CREATE INDEX ix_eco_detalle_eco         ON eco_detalle (eco_id);
CREATE INDEX ix_eco_auditoria_hoja      ON eco_auditoria (hoja_ruta_id, fecha);
CREATE INDEX ix_eco_auditoria_eco       ON eco_auditoria (eco_id) WHERE eco_id IS NOT NULL;
-- BRIN: la bitacora solo crece y se consulta por rangos de fecha
CREATE INDEX ix_eco_auditoria_fecha     ON eco_auditoria USING brin (fecha);
-- GIN: buscar que columnas cambiaron, p. ej. cambios ? 'tiempo_ejecucion_min'
CREATE INDEX ix_eco_auditoria_cambios   ON eco_auditoria USING gin (cambios);
-- Seleccion de version vigente por numero (RN-14 / consultas "a una fecha")
CREATE INDEX ix_hoja_ruta_numero_vigencia ON hoja_ruta (numero, vigente_desde, vigente_hasta);

COMMIT;
