-- Componente independiente. No modifica tablas de otros integrantes.
CREATE SCHEMA IF NOT EXISTS bpcom179798;
CREATE TABLE IF NOT EXISTS bpcom179798.socios_ref (
    card_code text PRIMARY KEY CHECK (btrim(card_code) <> '')
);
CREATE TABLE IF NOT EXISTS bpcom179798.preferencias (
    card_code text NOT NULL REFERENCES bpcom179798.socios_ref(card_code),
    asunto text NOT NULL CHECK (asunto IN ('COMPRAS','VENTAS','SOPORTE','FACTURACION')),
    idioma text NOT NULL CHECK (idioma IN ('es','en','fr')),
    actualizado timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (card_code, asunto)
);
CREATE TABLE IF NOT EXISTS bpcom179798.canales (
    card_code text NOT NULL,
    asunto text NOT NULL,
    canal text NOT NULL CHECK (canal IN ('CORREO','PORTAL','TELEFONO')),
    prioridad integer NOT NULL CHECK (prioridad BETWEEN 1 AND 3),
    PRIMARY KEY (card_code, asunto, canal),
    UNIQUE (card_code, asunto, prioridad),
    FOREIGN KEY (card_code, asunto) REFERENCES bpcom179798.preferencias(card_code, asunto)
);
CREATE INDEX IF NOT EXISTS bpcom179798_asunto_idx ON bpcom179798.preferencias(asunto, card_code);
CREATE OR REPLACE FUNCTION bpcom179798.marcar_actualizacion() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN NEW.actualizado := clock_timestamp(); RETURN NEW; END;
$$;
DROP TRIGGER IF EXISTS marcar_actualizacion ON bpcom179798.preferencias;
CREATE TRIGGER marcar_actualizacion BEFORE UPDATE ON bpcom179798.preferencias
FOR EACH ROW EXECUTE FUNCTION bpcom179798.marcar_actualizacion();

-- Sustituye una configuración completa de forma atómica; no envía mensajes.
CREATE OR REPLACE PROCEDURE bpcom179798.configurar_preferencia(
    p_card text, p_asunto text, p_idioma text, p_canales text[])
LANGUAGE plpgsql AS $$
BEGIN
    IF p_canales IS NULL OR cardinality(p_canales) NOT BETWEEN 1 AND 3
       OR array_ndims(p_canales) <> 1
       OR EXISTS (SELECT 1 FROM unnest(p_canales) AS x(c) WHERE c IS NULL)
       OR (SELECT count(DISTINCT c) FROM unnest(p_canales) AS x(c)) <> cardinality(p_canales) THEN
        RAISE EXCEPTION 'Se requieren de uno a tres canales distintos' USING ERRCODE = '22023';
    END IF;
    INSERT INTO bpcom179798.preferencias(card_code, asunto, idioma)
    VALUES (p_card, p_asunto, p_idioma)
    ON CONFLICT (card_code, asunto) DO UPDATE SET idioma = EXCLUDED.idioma;
    DELETE FROM bpcom179798.canales WHERE card_code = p_card AND asunto = p_asunto;
    INSERT INTO bpcom179798.canales(card_code, asunto, canal, prioridad)
    SELECT p_card, p_asunto, c, ord::integer FROM unnest(p_canales) WITH ORDINALITY AS x(c,ord);
END;
$$;

CREATE OR REPLACE VIEW bpcom179798.v_rutas AS
SELECT p.card_code,p.asunto,p.idioma,c.canal,c.prioridad
FROM bpcom179798.preferencias p
JOIN bpcom179798.canales c USING (card_code,asunto);

CREATE OR REPLACE VIEW bpcom179798.v_preferencias_incompletas AS
SELECT p.card_code,p.asunto,p.idioma FROM bpcom179798.preferencias p
WHERE NOT EXISTS (SELECT 1 FROM bpcom179798.canales c
                  WHERE c.card_code=p.card_code AND c.asunto=p.asunto);

CREATE OR REPLACE FUNCTION bpcom179798.resolver(p_card text,p_asunto text,p_disponibles text[])
RETURNS TABLE(idioma text,canal text,prioridad integer)
LANGUAGE sql STABLE AS $$
    SELECT r.idioma,r.canal,r.prioridad FROM bpcom179798.v_rutas r
    WHERE r.card_code=p_card AND r.asunto=p_asunto AND r.canal=ANY(p_disponibles)
    ORDER BY r.prioridad LIMIT 1;
$$;
