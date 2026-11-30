// 02. Borra solo los nodos creados por este agente (no toca datos de otros módulos)
MATCH (n {origen: 'agente_rutas_175329'})
DETACH DELETE n;
