-- antigüedad de saldos por cliente (vigente, 1-30, 31-60, +60 días)
CREATE OR REPLACE VIEW vw_183894_antiguedad_saldos_cliente AS
SELECT
    c.id_cliente,
    c.codigo,
    c.razon_social,
    c.limite_credito,
    COALESCE(SUM(CASE WHEN CURRENT_DATE <= f.fecha_vencimiento THEN f.saldo ELSE 0 END), 0) AS vigente,
    COALESCE(SUM(CASE WHEN (CURRENT_DATE - f.fecha_vencimiento) BETWEEN 1 AND 30 THEN f.saldo ELSE 0 END), 0) AS dias_1_30,
    COALESCE(SUM(CASE WHEN (CURRENT_DATE - f.fecha_vencimiento) BETWEEN 31 AND 60 THEN f.saldo ELSE 0 END), 0) AS dias_31_60,
    COALESCE(SUM(CASE WHEN (CURRENT_DATE - f.fecha_vencimiento) > 60 THEN f.saldo ELSE 0 END), 0) AS dias_mas_60,
    COALESCE(SUM(f.saldo), 0) AS saldo_vencido_y_vigente_abierto
FROM clientes c
LEFT JOIN facturas_cliente f
    ON f.cliente_id = c.id_cliente
   AND f.estatus = 'A'
   AND f.saldo > 0
GROUP BY c.id_cliente, c.codigo, c.razon_social, c.limite_credito;

-- clientes con saldo abierto cercano (>= 80%) o superior a su límite de crédito
CREATE OR REPLACE VIEW vw_183894_clientes_riesgo_credito AS
SELECT
    id_cliente,
    codigo,
    razon_social,
    limite_credito,
    saldo_actual,
    ROUND((saldo_actual / NULLIF(limite_credito, 0)) * 100, 2) AS porcentaje_credito_usado,
    CASE
        WHEN saldo_actual > limite_credito THEN 'EXCEDIDO'
        WHEN saldo_actual >= limite_credito * 0.80 THEN 'CERCANO_AL_LIMITE'
        ELSE 'DENTRO_DE_LIMITE'
    END AS clasificacion_riesgo
FROM clientes
WHERE limite_credito > 0
  AND saldo_actual >= limite_credito * 0.80;

-- facturas abiertas y cobranza proyectada por semana
CREATE OR REPLACE VIEW vw_183894_cobranza_proyectada_semanal AS
SELECT
    DATE_TRUNC('week', fecha_vencimiento)::DATE AS inicio_semana,
    COUNT(*) AS total_facturas_abiertas,
    SUM(saldo) AS cobranza_proyectada
FROM facturas_cliente
WHERE estatus = 'A'
  AND saldo > 0
GROUP BY DATE_TRUNC('week', fecha_vencimiento)
ORDER BY inicio_semana;
