// ============================================================================
// ISA95-TxGuard B2MML - Knowledge Graph de Integridad Transaccional y Genealogía
// Alumno: Matrícula 182068
// Rama: feature/182068 | Issue: #341
// ============================================================================


// 1. Limpieza inicial del entorno de pruebas
MATCH (n) DETACH DELETE n;

// 2. Restricciones de unicidad (Integridad estructural del grafo)
CREATE CONSTRAINT prov_id IF NOT EXISTS FOR (p:Proveedor) REQUIRE p.id IS UNIQUE;
CREATE CONSTRAINT lote_id IF NOT EXISTS FOR (l:Lote) REQUIRE l.id IS UNIQUE;
CREATE CONSTRAINT comp_serial IF NOT EXISTS FOR (c:Componente) REQUIRE c.serial IS UNIQUE;
CREATE CONSTRAINT equipo_serial IF NOT EXISTS FOR (e:Equipo) REQUIRE e.serial IS UNIQUE;
CREATE CONSTRAINT caja_id IF NOT EXISTS FOR (bx:Caja) REQUIRE bx.id IS UNIQUE;
CREATE CONSTRAINT evento_id IF NOT EXISTS FOR (ev:EventoB2MML) REQUIRE ev.id IS UNIQUE;

// 3. Catálogo base de proveedores y lotes de recepción ERP (Nivel L4)
CREATE (prov1:Proveedor {id: 'PROV-101', nombre: 'SiliconCore Technologies', estatus: 'ACTIVO'})
CREATE (prov2:Proveedor {id: 'PROV-202', nombre: 'ThermalVRM Components', estatus: 'ACTIVO'})

CREATE (lote1:Lote {id: 'LOT-CPU-2026A', material: 'Procesador Ryzen 9', estado: 'LIBERADO', motivo_bloqueo: ''})
CREATE (lote2:Lote {id: 'LOT-SSD-2026B', material: 'NVMe 2TB Gen5', estado: 'LIBERADO', motivo_bloqueo: ''})
CREATE (lote3:Lote {id: 'LOT-PSU-2026X', material: 'Fuente 850W Gold', estado: 'BLOQUEADO', motivo_bloqueo: 'Falla de capacitor detectada en QA'})

CREATE (prov1)-[:SUMINISTRA]->(lote1)
CREATE (prov1)-[:SUMINISTRA]->(lote2)
CREATE (prov2)-[:SUMINISTRA]->(lote3)

// 4. Escenario A: Equipo íntegro que pasó todas las compuertas ISA-95
CREATE (eq1:Equipo {serial: 'PC-2026-001', modelo: 'Workstation-Pro-X1', estado_calidad: 'EMPACADO'})
CREATE (comp1:Componente {serial: 'SN-CPU-9001', tipo: 'CPU'})
CREATE (comp2:Componente {serial: 'SN-SSD-9002', tipo: 'SSD'})
CREATE (caja1:Caja {id: 'BOX-SLP-001', destino: 'Almacén Central SLP'})

CREATE (comp1)-[:PROVIENE_DE]->(lote1)
CREATE (comp2)-[:PROVIENE_DE]->(lote2)
CREATE (comp1)-[:ENSAMBLADO_EN]->(eq1)
CREATE (comp2)-[:ENSAMBLADO_EN]->(eq1)
CREATE (eq1)-[:EMPACADO_EN]->(caja1)

CREATE (ev1:EventoB2MML {
    id: 'EV-1001',
    nivel: 'L3',
    verbo: 'ProcessProductionPerformance',
    accion: 'CONSUMIR_COMPONENTE_SERIE',
    secuencia: 1,
    latencia_ms: 12,
    estado_sync: 'sincronizado',
    hash_integridad: '8f434346648f6b96df89dda901c5176b10a6d83961dd3c1ac88b59b2dc327aa4'
})
CREATE (ev1)-[:REGISTRA_SOBRE]->(eq1)

// 5. Escenario B: Equipo puesto en cuarentena automática por lote contaminado
CREATE (eq2:Equipo {serial: 'PC-2026-002', modelo: 'Workstation-Pro-X1', estado_calidad: 'CUARENTENA_LOTE'})
CREATE (comp3:Componente {serial: 'SN-PSU-7701', tipo: 'PSU'})
CREATE (alerta1:AlertaIntegridad {
    id: 'ALT-ISA95-001',
    regla: 'EV-L3-009',
    severidad: 'CRITICA',
    descripcion: 'Equipo ensamblado con componente proveniente de lote bloqueado LOT-PSU-2026X',
    accion_tomada: 'CUARENTENA_AUTOMATICA_Y_BLOQUEO_EMPAQUE'
})

CREATE (comp3)-[:PROVIENE_DE]->(lote3)
CREATE (comp3)-[:ENSAMBLADO_EN]->(eq2)
CREATE (alerta1)-[:AUDITA_A]->(eq2)
CREATE (alerta1)-[:ORIGINADA_POR_LOTE]->(lote3)

// 6. Escenario C: Equipo rechazado en prueba térmica Burn-In (>= 90°C)
CREATE (eq3:Equipo {serial: 'PC-2026-003', modelo: 'Workstation-Pro-X1', estado_calidad: 'RECHAZADO_PRUEBA'})
CREATE (alerta2:AlertaIntegridad {
    id: 'ALT-ISA95-002',
    regla: 'EV-L3-006',
    severidad: 'ALTA',
    descripcion: 'Temperatura Burn-in alcanzó 94.5°C (umbral máximo 90.0°C); empaque bloqueado',
    accion_tomada: 'RECHAZAR_CALIDAD_Y_RETENER_LINEA'
})
CREATE (alerta2)-[:AUDITA_A]->(eq3)

// ============================================================================
// CONSULTAS DE AUDITORÍA Y TRAZABILIDAD GENEALÓGICA (Para evidencia en Neo4j)
// ============================================================================

// Consulta 1: Rastreo en cascada de impacto por lotes bloqueados
MATCH (l:Lote {estado: 'BLOQUEADO'})<-[:PROVIENE_DE]-(c:Componente)-[:ENSAMBLADO_EN]->(e:Equipo)
OPTIONAL MATCH (e)-[:EMPACADO_EN]->(bx:Caja)
RETURN l.id AS lote_bloqueado,
       l.motivo_bloqueo AS motivo,
       c.serial AS componente_afectado,
       e.serial AS equipo_contaminado,
       e.estado_calidad AS estatus_equipo,
       COALESCE(bx.id, 'SIN_EMPACAR') AS caja_destino;

// Consulta 2: Visualización completa del Knowledge Graph
MATCH (n) RETURN n;
