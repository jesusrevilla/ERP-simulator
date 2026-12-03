{
  "empresa": "TechAssembly S.A.",
  "estandar": "ISA-95",
  "modulo": "Recibos y Entregas",
  "jerarquia_equipos": [
    {
      "linea": "LINEA-LOGISTICA-01",
      "maquina": "MQ-INBOUND-SCANNER-01",
      "evento": {
        "evento_id": "EVT-01",
        "timestamp": "2026-11-10T20:00:01Z",
        "tipo": "Inbound",
        "descripcion": "Recepcion de mercancia, validacion de Orden de Compra aprobada y control de cantidades."
      }
    },
    {
      "linea": "LINEA-INVENTARIO-01",
      "maquina": "MQ-ALMACEN-SYS-01",
      "evento": {
        "evento_id": "EVT-02",
        "timestamp": "2026-11-10T20:05:00Z",
        "tipo": "Inventario",
        "descripcion": "Actualizacion automatica de stock en el almacen y bloqueo de edicion del recibo."
      }
    },
    {
      "linea": "LINEA-LOGISTICA-02",
      "maquina": "MQ-OUTBOUND-PACK-01",
      "evento": {
        "evento_id": "EVT-03",
        "timestamp": "2026-11-10T20:10:00Z",
        "tipo": "Outbound",
        "descripcion": "Verificacion de stock disponible, descuento de inventario y emision de guia de despacho."
      }
    }
  ]
}