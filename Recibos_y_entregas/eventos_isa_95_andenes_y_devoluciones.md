{
  "empresa": "TechAssembly S.A.",
  "estandar": "ISA-95",
  "modulo": "Recibos y Entregas - Gestion de Andenes y Logistica Inversa",
  "matricula": "179800",
  "jerarquia_equipos": [
    {
      "linea": "LINEA-PATIOS-ANDENES-01",
      "maquina": "MQ-CONTROL-MUELLES-01",
      "nivel_isa95": "Nivel 3 - MES / Yard Management",
      "evento": {
        "evento_id": "EVT-AND-01",
        "timestamp": "2026-11-10T08:30:00Z",
        "tipo": "AsignacionAnden",
        "regla_aplicada": "RF-01 / RN-01",
        "descripcion": "Validacion de cita de transporte y asignacion automatica de anden de carga disponible."
      }
    },
    {
      "linea": "LINEA-EMBARQUES-OUT-01",
      "maquina": "MQ-SCANNER-SALIDA-01",
      "nivel_isa95": "Nivel 2/3 - Control RFID & MES",
      "evento": {
        "evento_id": "EVT-EMB-02",
        "timestamp": "2026-11-10T09:15:20Z",
        "tipo": "ValidacionEmbarque",
        "regla_aplicada": "RF-02 / RF-03 / RN-02",
        "descripcion": "Escaneo completo de bultos contra orden de entrega, descuento de stock y liberacion de anden."
      }
    },
    {
      "linea": "LINEA-LOGISTICA-INVERSA-01",
      "maquina": "MQ-ESTACION-RMA-01",
      "nivel_isa95": "Nivel 3/4 - MES & ERP Calidad/Finanzas",
      "evento": {
        "evento_id": "EVT-RMA-03",
        "timestamp": "2026-11-10T10:40:00Z",
        "tipo": "LogisticaInversa",
        "regla_aplicada": "RF-04 / RF-05 / RN-03 / RN-04",
        "descripcion": "Recepcion de devolucion con folio RMA, clasificacion de estado del producto y disparo de nota de credito."
      }
    }
  ]
}