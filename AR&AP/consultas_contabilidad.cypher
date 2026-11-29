// 1. Trazabilidad completa de documento -> asiento -> cuentas afectadas
MATCH (d)-[:GENERA_ASIENTO]->(a:Asiento)-[m:AFECTA_CUENTA]->(c:CuentaContable)
RETURN d.folio AS documento,
       a.tipo_doc AS tipo_poliza,
       a.fecha AS fecha,
       c.codigo AS codigo_cuenta,
       c.nombre AS cuenta,
       m.cargo AS cargo,
       m.abono AS abono
ORDER BY a.fecha DESC, a.tipo_doc;

// 2. Auditoría de partida doble en el grafo (detecta pólizas donde cargos <> abonos)
MATCH (a:Asiento)-[m:AFECTA_CUENTA]->(:CuentaContable)
WITH a, sum(m.cargo) AS total_cargos, sum(m.abono) AS total_abonos
WHERE round(total_cargos, 2) <> round(total_abonos, 2)
RETURN a.tipo_doc AS tipo_poliza,
       a.folio AS folio,
       total_cargos,
       total_abonos,
       (total_cargos - total_abonos) AS diferencia;

// 3. Rastreo de documentos cancelados y sus contra-asientos inversos
MATCH (d {estatus: 'X'})-[:GENERA_ASIENTO]->(orig:Asiento),
      (d)-[:GENERA_ASIENTO_INVERSO]->(inv:Asiento)
RETURN d.folio AS documento_cancelado,
       orig.tipo_doc AS poliza_original,
       inv.tipo_doc AS poliza_inversa,
       inv.fecha AS fecha_cancelacion;
