from dataclasses import dataclass, field
import heapq
import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple

try:
    from neo4j import GraphDatabase
except ImportError:
    GraphDatabase = None


@dataclass
class Articulo:
    sku: str
    nombre: str
    metodo_valuacion: str  # FIFO, PROMEDIO_MOVIL, ESTANDAR
    costo_estandar: float
    costo_promedio: float
    tolerancia_conteo_pct: float = 5.0
    estado: str = "Activo"


@dataclass
class CapaCosto:
    id_capa: str
    sku: str
    almacen: str
    fecha_entrada: str
    cantidad_inicial: int
    cantidad_disponible: int
    costo_unitario: float
    proveedor: str = "PROV-01"


@dataclass
class AsientoContable:
    id_poliza: str
    cuenta_cargo: str
    cuenta_abono: str
    total_cargo: float
    total_abono: float


@dataclass
class MovimientoInventario:
    folio: str
    tipo: str  # ENTRADA, SALIDA, AJUSTE_CONTEO
    sku: str
    almacen: str
    fecha: str
    cantidad: int
    costo_total: float
    detalle_capas: List[Tuple[str, int, float]] = field(default_factory=list)
    poliza: Optional[AsientoContable] = None
    estado: str = "APLICADO"
    inmutable: bool = True


@dataclass
class DocumentoReversion:
    folio_reversion: str
    folio_original: str
    fecha: str
    motivo: str
    cantidad_restituida: int
    monto_revertido: float
    poliza_inversa: AsientoContable


class AgenteValuacionInventario:
    def __init__(self):
        self.articulos: Dict[str, Articulo] = {}
        self.capas: List[CapaCosto] = []
        self.movimientos: Dict[str, MovimientoInventario] = {}
        self.reversiones: Dict[str, DocumentoReversion] = {}
        self._consecutivo_mov = 1000
        self._consecutivo_rev = 2000
        self._consecutivo_pol = 5000
        self._consecutivo_capa = 10
        self._cargar_datos_base()

    def _cargar_datos_base(self):
        # datos iniciales equivalentes al modelo en neo4j para pruebas locales y ci
        self.articulos = {
            "GPU-RTX-4070": Articulo(
                "GPU-RTX-4070", "Tarjeta Grafica RTX 4070 12GB", "FIFO", 10500.0, 10820.0, 5.0, "Activo"
            ),
            "SSD-NVME-1TB": Articulo(
                "SSD-NVME-1TB", "Unidad SSD NVMe 1TB Gen4", "PROMEDIO_MOVIL", 1350.0, 1410.0, 5.0, "Activo"
            ),
            "RAM-DDR5-16G": Articulo(
                "RAM-DDR5-16G", "Memoria RAM 16GB DDR5", "ESTANDAR", 1180.0, 1180.0, 5.0, "Activo"
            ),
            "PSU-600W-OLD": Articulo(
                "PSU-600W-OLD", "Fuente 600W Modelo Anterior", "FIFO", 950.0, 950.0, 5.0, "Inactivo"
            ),
        }

        self.capas = [
            CapaCosto("CAPA-GPU-01", "GPU-RTX-4070", "ALM-CENTRAL", "2026-11-02", 6, 4, 10400.0, "PROV-01"),
            CapaCosto("CAPA-GPU-02", "GPU-RTX-4070", "ALM-CENTRAL", "2026-11-15", 8, 8, 11050.0, "PROV-01"),
            CapaCosto("CAPA-GPU-03", "GPU-RTX-4070", "ALM-ENSAMBLE", "2026-11-26", 5, 5, 11400.0, "PROV-02"),
            CapaCosto("CAPA-SSD-01", "SSD-NVME-1TB", "ALM-CENTRAL", "2026-11-08", 20, 15, 1380.0, "PROV-01"),
            CapaCosto("CAPA-SSD-02", "SSD-NVME-1TB", "ALM-CENTRAL", "2026-11-21", 15, 15, 1440.0, "PROV-02"),
            CapaCosto("CAPA-RAM-01", "RAM-DDR5-16G", "ALM-CENTRAL", "2026-11-10", 30, 24, 1180.0, "PROV-01"),
        ]

    def _nuevo_folio_mov(self) -> str:
        self._consecutivo_mov += 1
        return f"MOV-{self._consecutivo_mov}"

    def _nuevo_folio_rev(self) -> str:
        self._consecutivo_rev += 1
        return f"REV-{self._consecutivo_rev}"

    def _nuevo_id_poliza(self) -> str:
        self._consecutivo_pol += 1
        return f"POL-{self._consecutivo_pol}"

    def stock_disponible(self, sku: str, almacen: Optional[str] = None) -> int:
        total = 0
        for c in self.capas:
            if c.sku == sku and (almacen is None or c.almacen == almacen):
                total += c.cantidad_disponible
        return total

    def _validar_articulo(self, sku: str, cantidad: int) -> Tuple[bool, str]:
        # regla ID01: el codigo debe existir en el maestro y estar activo
        if sku not in self.articulos:
            return False, f"RECHAZADO_ID01: el articulo {sku} no existe en el catalogo"
        art = self.articulos[sku]
        if art.estado != "Activo":
            return False, f"RECHAZADO_ID01: el articulo {sku} tiene estado {art.estado}"
        if cantidad <= 0:
            return False, "RECHAZADO_CANTIDAD: la cantidad debe ser mayor a cero"
        return True, "OK"

    def validar_poliza_contable(self, costo_movimiento: float, poliza: AsientoContable) -> Tuple[bool, str]:
        # regla ID03: cargo y abono deben cuadrar entre si y contra el valor del inventario
        cargo = round(poliza.total_cargo, 2)
        abono = round(poliza.total_abono, 2)
        esperado = round(costo_movimiento, 2)
        if cargo != abono:
            return False, f"DESCUADRE_ID03: cargo ({cargo}) distinto de abono ({abono})"
        if cargo != esperado:
            return False, f"DESCUADRE_ID03: poliza ({cargo}) no coincide con movimiento ({esperado})"
        return True, "OK"

    def registrar_entrada(
        self,
        sku: str,
        almacen: str,
        fecha: str,
        cantidad: int,
        costo_unitario: float,
        proveedor: str = "PROV-01",
        poliza_externa: Optional[AsientoContable] = None,
    ) -> dict:
        valido, msg = self._validar_articulo(sku, cantidad)
        if not valido:
            return {"aprobado": False, "estado": "RECHAZADO", "mensaje": msg}
        if costo_unitario <= 0:
            return {"aprobado": False, "estado": "RECHAZADO", "mensaje": "costo unitario invalido"}

        art = self.articulos[sku]
        stock_previo = self.stock_disponible(sku)
        costo_total = round(cantidad * costo_unitario, 2)

        poliza = poliza_externa or AsientoContable(
            id_poliza=self._nuevo_id_poliza(),
            cuenta_cargo="1150-Inventario",
            cuenta_abono="2110-RecepcionCompras",
            total_cargo=costo_total,
            total_abono=costo_total,
        )

        cuadra, motivo_pol = self.validar_poliza_contable(costo_total, poliza)
        if not cuadra:
            # rollback: no agregamos capa ni cambiamos el costo promedio
            return {"aprobado": False, "estado": "ROLLBACK_ID03", "mensaje": motivo_pol}

        # actualizamos promedio movil ponderado con el stock global antes de meter la capa
        nuevo_promedio = ((stock_previo * art.costo_promedio) + costo_total) / (stock_previo + cantidad)
        art.costo_promedio = round(nuevo_promedio, 2)

        self._consecutivo_capa += 1
        id_capa = f"CAPA-{sku[:3]}-{self._consecutivo_capa}"
        nueva_capa = CapaCosto(id_capa, sku, almacen, fecha, cantidad, cantidad, costo_unitario, proveedor)
        self.capas.append(nueva_capa)

        folio = self._nuevo_folio_mov()
        mov = MovimientoInventario(
            folio=folio,
            tipo="ENTRADA",
            sku=sku,
            almacen=almacen,
            fecha=fecha,
            cantidad=cantidad,
            costo_total=costo_total,
            detalle_capas=[(id_capa, cantidad, costo_unitario)],
            poliza=poliza,
        )
        self.movimientos[folio] = mov

        alerta_costo = None
        variacion_pct = ((costo_unitario - art.costo_estandar) / art.costo_estandar) * 100
        if variacion_pct > 15.0:
            alerta_costo = f"ALERTA_SOBRECOSTO: compra supera en {variacion_pct:.1f}% el costo estandar"

        return {
            "aprobado": True,
            "estado": "APLICADO",
            "folio": folio,
            "id_capa": id_capa,
            "costo_total": costo_total,
            "nuevo_costo_promedio": art.costo_promedio,
            "alerta": alerta_costo,
        }

    def registrar_salida(
        self,
        sku: str,
        almacen: str,
        fecha: str,
        cantidad: int,
        poliza_externa: Optional[AsientoContable] = None,
    ) -> dict:
        valido, msg = self._validar_articulo(sku, cantidad)
        if not valido:
            return {"aprobado": False, "estado": "RECHAZADO", "mensaje": msg}

        disponible = self.stock_disponible(sku, almacen)
        if disponible < cantidad:
            return {
                "aprobado": False,
                "estado": "RECHAZADO_SIN_STOCK",
                "mensaje": f"stock insuficiente en {almacen}: disponible={disponible}, solicitado={cantidad}",
            }

        art = self.articulos[sku]
        # sacamos las capas del almacen ordenadas por fecha para respetar primeras entradas
        capas_alm = sorted(
            [c for c in self.capas if c.sku == sku and c.almacen == almacen and c.cantidad_disponible > 0],
            key=lambda x: x.fecha_entrada,
        )

        por_surtir = cantidad
        consumo_simulado: List[Tuple[CapaCosto, int]] = []
        costo_capas_fifo = 0.0

        for capa in capas_alm:
            if por_surtir == 0:
                break
            tomar = min(capa.cantidad_disponible, por_surtir)
            consumo_simulado.append((capa, tomar))
            costo_capas_fifo += tomar * capa.costo_unitario
            por_surtir -= tomar

        if art.metodo_valuacion == "FIFO":
            costo_total = round(costo_capas_fifo, 2)
        elif art.metodo_valuacion == "PROMEDIO_MOVIL":
            costo_total = round(cantidad * art.costo_promedio, 2)
        else:
            costo_total = round(cantidad * art.costo_estandar, 2)

        poliza = poliza_externa or AsientoContable(
            id_poliza=self._nuevo_id_poliza(),
            cuenta_cargo="5100-CostoVentas",
            cuenta_abono="1150-Inventario",
            total_cargo=costo_total,
            total_abono=costo_total,
        )

        # checamos primero que cuadre el asiento antes de descontar stock real (ID03)
        cuadra, motivo_pol = self.validar_poliza_contable(costo_total, poliza)
        if not cuadra:
            return {"aprobado": False, "estado": "ROLLBACK_ID03", "mensaje": motivo_pol}

        detalle_aplicado: List[Tuple[str, int, float]] = []
        for capa, tomar in consumo_simulado:
            capa.cantidad_disponible -= tomar
            costo_u = capa.costo_unitario if art.metodo_valuacion == "FIFO" else (
                art.costo_promedio if art.metodo_valuacion == "PROMEDIO_MOVIL" else art.costo_estandar
            )
            detalle_aplicado.append((capa.id_capa, tomar, round(costo_u, 2)))

        folio = self._nuevo_folio_mov()
        mov = MovimientoInventario(
            folio=folio,
            tipo="SALIDA",
            sku=sku,
            almacen=almacen,
            fecha=fecha,
            cantidad=cantidad,
            costo_total=costo_total,
            detalle_capas=detalle_aplicado,
            poliza=poliza,
        )
        self.movimientos[folio] = mov

        variacion_estandar = round(costo_capas_fifo - (cantidad * art.costo_estandar), 2)
        return {
            "aprobado": True,
            "estado": "APLICADO",
            "folio": folio,
            "metodo": art.metodo_valuacion,
            "costo_total": costo_total,
            "capas_consumidas": detalle_aplicado,
            "variacion_vs_estandar": variacion_estandar,
            "stock_restante_almacen": self.stock_disponible(sku, almacen),
        }

    def modificar_movimiento_directo(self, folio: str, nueva_cantidad: int) -> dict:
        # por regla RN03 ningun documento de inventario se puede editar ni borrar directamente
        if folio not in self.movimientos:
            return {"aprobado": False, "estado": "NO_ENCONTRADO", "mensaje": f"no existe el folio {folio}"}
        return {
            "aprobado": False,
            "estado": "BLOQUEADO_RN03",
            "mensaje": (
                f"el movimiento {folio} es inmutable (RN03); no se permite editar cantidad a {nueva_cantidad}, "
                "debe generarse un documento de reversion"
            ),
        }

    def revertir_movimiento(self, folio_original: str, fecha: str, motivo: str) -> dict:
        if folio_original not in self.movimientos:
            return {"aprobado": False, "estado": "NO_ENCONTRADO", "mensaje": f"folio {folio_original} inexistente"}

        mov = self.movimientos[folio_original]
        if mov.estado == "REVERTIDO":
            return {"aprobado": False, "estado": "YA_REVERTIDO", "mensaje": f"el folio {folio_original} ya fue revertido"}

        mapa_capas = {c.id_capa: c for c in self.capas}
        if mov.tipo == "SALIDA":
            for id_capa, cant, _ in mov.detalle_capas:
                if id_capa in mapa_capas:
                    mapa_capas[id_capa].cantidad_disponible += cant
        elif mov.tipo == "ENTRADA":
            for id_capa, cant, _ in mov.detalle_capas:
                capa = mapa_capas.get(id_capa)
                if not capa or capa.cantidad_disponible < cant:
                    return {
                        "aprobado": False,
                        "estado": "BLOQUEADO_CONSUMO_PREVIO",
                        "mensaje": "no se puede revertir la entrada porque parte de su capa ya fue consumida",
                    }
            for id_capa, cant, _ in mov.detalle_capas:
                mapa_capas[id_capa].cantidad_disponible -= cant

        mov.estado = "REVERTIDO"
        folio_rev = self._nuevo_folio_rev()
        pol_inv = AsientoContable(
            id_poliza=self._nuevo_id_poliza(),
            cuenta_cargo=mov.poliza.cuenta_abono if mov.poliza else "1150-Inventario",
            cuenta_abono=mov.poliza.cuenta_cargo if mov.poliza else "5100-CostoVentas",
            total_cargo=mov.costo_total,
            total_abono=mov.costo_total,
        )
        doc_rev = DocumentoReversion(
            folio_reversion=folio_rev,
            folio_original=folio_original,
            fecha=fecha,
            motivo=motivo,
            cantidad_restituida=mov.cantidad,
            monto_revertido=mov.costo_total,
            poliza_inversa=pol_inv,
        )
        self.reversiones[folio_rev] = doc_rev

        return {
            "aprobado": True,
            "estado": "REVERTIDO_CON_DOCUMENTO",
            "folio_reversion": folio_rev,
            "folio_original": folio_original,
            "monto_revertido": mov.costo_total,
            "stock_actual_almacen": self.stock_disponible(mov.sku, mov.almacen),
        }

    def planear_ajuste_capas_ucs(
        self, capas_almacen: List[CapaCosto], unidades_faltantes: int, costo_referencia: float
    ) -> List[Tuple[str, int, float]]:
        # busqueda de costo uniforme (UCS) para elegir que capas descontar en un faltante fisico
        # priorizando orden cronologico y menor desviacion frente al costo de referencia
        estado_inicial = tuple(c.cantidad_disponible for c in capas_almacen)
        frontera = [(0.0, 0, estado_inicial, [])]
        visitados = {}
        paso_id = 0

        while frontera:
            costo_acum, _, saldos, plan = heapq.heappop(frontera)
            descontado = sum(estado_inicial[i] - saldos[i] for i in range(len(saldos)))
            if descontado == unidades_faltantes:
                # agrupamos las unidades tomadas por capa
                resumen: Dict[str, Tuple[int, float]] = {}
                for id_capa, u, cu in plan:
                    prev_u, _ = resumen.get(id_capa, (0, cu))
                    resumen[id_capa] = (prev_u + u, cu)
                return [(cid, datos[0], datos[1]) for cid, datos in resumen.items()]

            if saldos in visitados and visitados[saldos] <= costo_acum:
                continue
            visitados[saldos] = costo_acum

            restante = unidades_faltantes - descontado
            for idx, capa in enumerate(capas_almacen):
                if saldos[idx] <= 0:
                    continue
                bloque = min(saldos[idx], restante)
                nuevos_saldos = list(saldos)
                nuevos_saldos[idx] -= bloque
                nuevos_saldos_t = tuple(nuevos_saldos)
                # penalizamos ligeramente saltar capas antiguas para mantener disciplina FIFO
                penalizacion_orden = idx * 5.0
                desviacion = abs(capa.costo_unitario - costo_referencia) * 0.01
                nuevo_costo = round(costo_acum + (bloque * capa.costo_unitario) + penalizacion_orden + desviacion, 4)
                paso_id += 1
                heapq.heappush(
                    frontera,
                    (nuevo_costo, paso_id, nuevos_saldos_t, plan + [(capa.id_capa, bloque, capa.costo_unitario)]),
                )
        return []

    def conciliar_conteo_fisico(self, sku: str, almacen: str, cantidad_contada: int, fecha: str) -> dict:
        if sku not in self.articulos:
            return {"aprobado": False, "estado": "RECHAZADO_ID01", "mensaje": f"sku {sku} no registrado"}
        if cantidad_contada < 0:
            return {"aprobado": False, "estado": "RECHAZADO", "mensaje": "conteo fisico no puede ser negativo"}

        art = self.articulos[sku]
        stock_sistema = self.stock_disponible(sku, almacen)
        diferencia = cantidad_contada - stock_sistema

        if diferencia == 0:
            return {
                "aprobado": True,
                "estado": "CONCILIADO_SIN_DIFERENCIA",
                "sku": sku,
                "almacen": almacen,
                "diferencia": 0,
            }

        base_pct = max(stock_sistema, 1)
        desviacion_pct = round((abs(diferencia) / base_pct) * 100, 2)

        capas_alm = sorted(
            [c for c in self.capas if c.sku == sku and c.almacen == almacen and c.cantidad_disponible > 0],
            key=lambda x: x.fecha_entrada,
        )

        if diferencia < 0:
            faltante = abs(diferencia)
            plan_capas = self.planear_ajuste_capas_ucs(capas_alm, faltante, art.costo_promedio)
            monto_ajuste = round(sum(cant * cu for _, cant, cu in plan_capas), 2)
        else:
            plan_capas = [(f"AJUSTE-SOBRANTE-{sku[:3]}", diferencia, art.costo_promedio)]
            monto_ajuste = round(diferencia * art.costo_promedio, 2)

        # si la diferencia rebasa la tolerancia del articulo escalamos a supervision sin tocar saldos
        if desviacion_pct > art.tolerancia_conteo_pct:
            return {
                "aprobado": False,
                "estado": "ESCALADO_SUPERVISION",
                "sku": sku,
                "almacen": almacen,
                "stock_sistema": stock_sistema,
                "cantidad_contada": cantidad_contada,
                "diferencia": diferencia,
                "desviacion_pct": desviacion_pct,
                "plan_propuesto": plan_capas,
                "monto_estimado": monto_ajuste,
                "mensaje": (
                    f"diferencia de {desviacion_pct}% supera tolerancia ({art.tolerancia_conteo_pct}%); "
                    "requiere aprobacion de supervisor"
                ),
            }

        # dentro de tolerancia aplicamos ajuste inmutable y generamos poliza cuadrada
        mapa_capas = {c.id_capa: c for c in self.capas}
        if diferencia < 0:
            for id_capa, cant, _ in plan_capas:
                mapa_capas[id_capa].cantidad_disponible -= cant
            poliza = AsientoContable(
                self._nuevo_id_poliza(), "5300-AjusteMermaConteo", "1150-Inventario", monto_ajuste, monto_ajuste
            )
        else:
            self._consecutivo_capa += 1
            nueva_id = f"CAPA-AJU-{self._consecutivo_capa}"
            self.capas.append(
                CapaCosto(nueva_id, sku, almacen, fecha, diferencia, diferencia, art.costo_promedio, "AJUSTE-CONTEO")
            )
            plan_capas = [(nueva_id, diferencia, art.costo_promedio)]
            poliza = AsientoContable(
                self._nuevo_id_poliza(), "1150-Inventario", "4200-AjusteSobranteConteo", monto_ajuste, monto_ajuste
            )

        folio = self._nuevo_folio_mov()
        mov = MovimientoInventario(
            folio=folio,
            tipo="AJUSTE_CONTEO",
            sku=sku,
            almacen=almacen,
            fecha=fecha,
            cantidad=abs(diferencia),
            costo_total=monto_ajuste,
            detalle_capas=plan_capas,
            poliza=poliza,
        )
        self.movimientos[folio] = mov

        return {
            "aprobado": True,
            "estado": "AJUSTE_APLICADO",
            "folio": folio,
            "diferencia": diferencia,
            "desviacion_pct": desviacion_pct,
            "plan_aplicado": plan_capas,
            "monto_ajuste": monto_ajuste,
            "nuevo_stock": self.stock_disponible(sku, almacen),
        }

    def consultar_resumen_neo4j(self) -> Optional[dict]:
        # si hay un servidor neo4j disponible (ej. en github actions) consultamos el grafo real
        if GraphDatabase is None:
            return None
        uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
        user = os.getenv("NEO4J_USER", "neo4j")
        password = os.getenv("NEO4J_PASSWORD", "password")

        try:
            with GraphDatabase.driver(uri, auth=(user, password)) as driver:
                driver.verify_connectivity()
                ruta_cypher = Path(__file__).with_name("modelo_valuacion_178991.cypher")
                texto = "\n".join(
                    linea for linea in ruta_cypher.read_text(encoding="utf-8").splitlines()
                    if not linea.strip().startswith("//")
                )
                sentencias = [q.strip() for q in texto.split(";") if q.strip()]
                with driver.session() as session:
                    for q in sentencias:
                        session.run(q)

                    capas_gpu = [
                        dict(r)
                        for r in session.run(
                            "MATCH (:ArticuloInv {sku: 'GPU-RTX-4070'})-[:TIENE_CAPA]->(c:CapaCosto) "
                            "RETURN c.idCapa AS capa, c.cantidadDisponible AS disp, c.costoUnitario AS costo "
                            "ORDER BY c.fechaEntrada ASC"
                        )
                    ]
                    descuadres = [
                        dict(r)
                        for r in session.run(
                            "MATCH (m:MovimientoInventario)-[:GENERA_POLIZA]->(p:AsientoContable) "
                            "WHERE m.costoTotal <> p.totalCargo OR p.totalCargo <> p.totalAbono "
                            "RETURN m.folio AS folio, p.idPoliza AS poliza"
                        )
                    ]
                    return {"conectado": True, "capas_gpu": capas_gpu, "descuadres_detectados": descuadres}
        except Exception:
            return None


def ejecutar_demostracion():
    agente = AgenteValuacionInventario()
    print("Ejecucion del Agente de Valuacion FIFO y Conciliacion Inmutable (178991)")
    print("-" * 72)

    # 1. salida consumiendo dos capas FIFO distintas en ALM-CENTRAL
    res_fifo = agente.registrar_salida("GPU-RTX-4070", "ALM-CENTRAL", "2026-12-01", 6)
    print("[Caso 1 - Salida FIFO multi-capa]:", res_fifo)

    # 2. nueva entrada con sobrecosto y salida por promedio movil
    res_ent = agente.registrar_entrada("SSD-NVME-1TB", "ALM-CENTRAL", "2026-12-01", 10, 1620.0, "PROV-02")
    res_prom = agente.registrar_salida("SSD-NVME-1TB", "ALM-CENTRAL", "2026-12-01", 8)
    print("[Caso 2 - Entrada con alerta de sobrecosto]:", res_ent)
    print("[Caso 2 - Salida Promedio Movil]:", res_prom)

    # 3. intento de edicion directa bloqueado por RN03 y reversion con documento
    folio_salida = res_fifo["folio"]
    res_mod = agente.modificar_movimiento_directo(folio_salida, 2)
    res_rev = agente.revertir_movimiento(folio_salida, "2026-12-01", "Cancelacion de pedido del cliente")
    print("[Caso 3 - Intento edicion directa RN03]:", res_mod)
    print("[Caso 3 - Reversion inmutable RN03]:", res_rev)

    # 4. conciliacion de conteo fisico dentro de tolerancia vs fuera de tolerancia
    res_cnt_ok = agente.conciliar_conteo_fisico("RAM-DDR5-16G", "ALM-CENTRAL", 23, "2026-12-01")
    res_cnt_esc = agente.conciliar_conteo_fisico("GPU-RTX-4070", "ALM-CENTRAL", 9, "2026-12-01")
    print("[Caso 4 - Conteo dentro de tolerancia]:", res_cnt_ok)
    print("[Caso 4 - Conteo escalado a supervision]:", res_cnt_esc)

    # 5. rechazo de asiento descuadrado (ID03)
    poliza_mala = AsientoContable("POL-ERR", "5100-CostoVentas", "1150-Inventario", 1180.0, 900.0)
    res_id03 = agente.registrar_salida("RAM-DDR5-16G", "ALM-CENTRAL", "2026-12-01", 1, poliza_externa=poliza_mala)
    print("[Caso 5 - Validacion contable ID03]:", res_id03)

    res_grafo = agente.consultar_resumen_neo4j()
    if res_grafo:
        print("[Neo4j activo - Resumen grafo]:", res_grafo)
    else:
        print("[Modo local sin servidor Neo4j activo]")


if __name__ == "__main__":
    ejecutar_demostracion()
