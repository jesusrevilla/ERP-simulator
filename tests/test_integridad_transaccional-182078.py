"""Suite automatizada de pruebas unitarias, funcionales y de agentes IA (182078).

Cobertura obligatoria conforme a `Requerimientos_Integridad_ERP_Sandra_Puente_177886.pdf`:
    - Pruebas Unitarias: TU-01, TU-02, TU-03, TU-04, TU-05.
    - Pruebas Funcionales End-to-End: TF-01, TF-02, TF-03.
    - Requerimientos Funcionales: RF-01, RF-02, RF-03, RF-04, RF-05.
    - Reglas de Negocio: RN-01, RN-02, RN-03, RN-04, RN-05.
    - Integridad de Datos: ON DELETE RESTRICT, CHECK (>0, RFC 12/13), niveles de aislamiento.
    - Los 8 Agentes Inteligentes: Encadenamiento hacia adelante, Wait-For Graph DFS,
      Exponential Backoff + Jitter, FSM Saga, Isolation Forest, Holt-Winters, C4.5,
      y Conciliación Nocturna SHA-256 (+ puente con esquema `commercial_*`).
    - RNF-01: Desempeño bajo concurrencia (< 2 s con 300 operaciones simultáneas).

Autoría: 182078
"""

from __future__ import annotations

import sqlite3
import sys
import tempfile
import threading
import time
import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from typing import Any


ROOT_DIR = Path(__file__).resolve().parents[1]
MOD_DIR = ROOT_DIR / "Integridad_de_las_transacciones"
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


def _cargar(nombre_archivo: str) -> Any:
    ruta = MOD_DIR / nombre_archivo
    nombre_mod = f"erp_integridad_{ruta.stem.replace('-', '_')}"
    if nombre_mod in sys.modules:
        return sys.modules[nombre_mod]
    spec = spec_from_file_location(nombre_mod, ruta)
    assert spec is not None and spec.loader is not None
    mod = module_from_spec(spec)
    sys.modules[nombre_mod] = mod
    spec.loader.exec_module(mod)
    return mod


modelos = _cargar("modelos_excepciones-182078.py")
nucleo = _cargar("nucleo_transaccional-182078.py")
agentes = _cargar("agentes_ia-182078.py")
coordinador = _cargar("coordinador_integridad-182078.py")

SistemaIntegridadERP = coordinador.SistemaIntegridadERP
UnitOfWork = nucleo.UnitOfWork
StockService = nucleo.StockService
BitacoraInmutable = nucleo.BitacoraInmutable
PolizaValidator = agentes.PolizaValidator
AgenteConcurrencia = agentes.AgenteConcurrencia
RetryQueue = agentes.RetryQueue
AgenteOrquestadorCompensaciones = agentes.AgenteOrquestadorCompensaciones
AgenteDetectorAnomalias = agentes.AgenteDetectorAnomalias
AgenteReabastecimiento = agentes.AgenteReabastecimiento
AgenteRiesgoCredito = agentes.AgenteRiesgoCredito
AgenteConciliador = agentes.AgenteConciliador

PartidaPoliza = modelos.PartidaPoliza
PolizaContable = modelos.PolizaContable
PartidaRecepcion = modelos.PartidaRecepcion
RecepcionCompra = modelos.RecepcionCompra
NivelAislamiento = modelos.NivelAislamiento
EstadoSaga = modelos.EstadoSaga
NivelRiesgoCredito = modelos.NivelRiesgoCredito
ErrorConcurrencia = modelos.ErrorConcurrencia
ErrorDeadlockDetectado = modelos.ErrorDeadlockDetectado
ErrorBitacoraInmutable = modelos.ErrorBitacoraInmutable
ErrorDocumentoInmutable = modelos.ErrorDocumentoInmutable
ErrorPolizaDescuadrada = modelos.ErrorPolizaDescuadrada
ErrorCuentaInactiva = modelos.ErrorCuentaInactiva
ErrorExistenciaInsuficiente = modelos.ErrorExistenciaInsuficiente
ErrorPeriodoCerrado = modelos.ErrorPeriodoCerrado
ErrorLimiteCreditoExcedido = modelos.ErrorLimiteCreditoExcedido
ErrorAutorizacionRequerida = modelos.ErrorAutorizacionRequerida
ErrorValidacionDominio = modelos.ErrorValidacionDominio
validar_rfc = modelos.validar_rfc


class TestPruebasUnitariasObligatorias(unittest.TestCase):
    """Pruebas unitarias TU-01 a TU-05 del documento de requerimientos."""

    def setUp(self) -> None:
        self.erp = SistemaIntegridadERP(":memory:")
        self.erp.abrir_periodo("2026-11", "2026-11-01", "2026-11-30", "ABIERTO")
        self.erp.abrir_periodo("2026-10", "2026-10-01", "2026-10-31", "CERRADO")
        self.prov_id = self.erp.registrar_proveedor("PROV-TU", "Proveedor Prueba S.A.", "PPR200101AB1", "MORAL")
        self.prod_id = self.erp.registrar_producto("SKU-TU01", "SSD 1TB NVMe", 1500, 900, existencia_inicial=10)

    def tearDown(self) -> None:
        self.erp.close()

    def test_tu01_unit_of_work_commit_recepcion_4_inserciones(self) -> None:
        """TU-01 (UnitOfWork.Commit): 4 inserciones válidas -> COMMIT exitoso y 4 registros persistidos."""
        uow = UnitOfWork(self.erp.conn, NivelAislamiento.SERIALIZABLE, self.erp.bitacora)
        recepcion = RecepcionCompra(
            folio="REC-TU01-001",
            proveedor_id=self.prov_id,
            fecha="2026-11-12",
            usuario="compras_tu01",
            partidas=[PartidaRecepcion(producto_id=self.prod_id, cantidad=5, costo_unitario=Decimal("900.00"))],
        )

        resultado = uow.registrar_recepcion_compra(
            recepcion=recepcion,
            poliza_validator=self.erp.validador_polizas,
            generar_poliza=True,
        )

        self.assertTrue(uow.confirmada)
        self.assertFalse(uow.revertida)
        self.assertEqual(resultado["status"], "COMMIT")
        # Verificar las 4 tablas críticas persistidas tras COMMIT
        self.assertEqual(self.erp.conn.execute("SELECT COUNT(*) FROM recepciones_compra;").fetchone()[0], 1)
        self.assertEqual(self.erp.conn.execute("SELECT COUNT(*) FROM recepcion_partidas;").fetchone()[0], 1)
        self.assertEqual(
            self.erp.conn.execute(
                "SELECT COUNT(*) FROM movimientos_inventario WHERE tipo_movimiento = 'RECEPCION';"
            ).fetchone()[0],
            1,
        )
        self.assertEqual(self.erp.conn.execute("SELECT COUNT(*) FROM cuentas_por_pagar;").fetchone()[0], 1)
        self.assertEqual(
            self.erp.conn.execute("SELECT existencia_fisica FROM productos WHERE id = ?;", (self.prod_id,)).fetchone()[0],
            15,
        )

    def test_tu02_unit_of_work_rollback_por_error_fk_tercera_insercion(self) -> None:
        """TU-02 (UnitOfWork.Rollback): Error de FK en la 3.ª inserción -> ROLLBACK total y 0 registros nuevos."""
        uow = UnitOfWork(self.erp.conn, NivelAislamiento.SERIALIZABLE, self.erp.bitacora)
        recepcion = RecepcionCompra(
            folio="REC-TU02-FAIL",
            proveedor_id=self.prov_id,
            fecha="2026-11-12",
            usuario="compras_tu02",
            partidas=[PartidaRecepcion(producto_id=self.prod_id, cantidad=8, costo_unitario=Decimal("900.00"))],
        )

        with self.assertRaises(sqlite3.IntegrityError):
            uow.registrar_recepcion_compra(
                recepcion=recepcion,
                poliza_validator=self.erp.validador_polizas,
                simular_fallo_en_paso="fk_tercera_insercion",
            )

        self.assertTrue(uow.revertida)
        self.assertFalse(uow.confirmada)
        # 0 registros nuevos en TODAS las tablas
        self.assertEqual(self.erp.conn.execute("SELECT COUNT(*) FROM recepciones_compra;").fetchone()[0], 0)
        self.assertEqual(self.erp.conn.execute("SELECT COUNT(*) FROM recepcion_partidas;").fetchone()[0], 0)
        self.assertEqual(
            self.erp.conn.execute(
                "SELECT COUNT(*) FROM movimientos_inventario WHERE tipo_movimiento = 'RECEPCION';"
            ).fetchone()[0],
            0,
        )
        self.assertEqual(self.erp.conn.execute("SELECT COUNT(*) FROM cuentas_por_pagar;").fetchone()[0], 0)
        self.assertEqual(self.erp.conn.execute("SELECT COUNT(*) FROM polizas_contables;").fetchone()[0], 0)
        self.assertEqual(
            self.erp.conn.execute("SELECT existencia_fisica FROM productos WHERE id = ?;", (self.prod_id,)).fetchone()[0],
            10,
        )

    def test_tu03_poliza_validator_descuadrada_por_20(self) -> None:
        """TU-03 (PolizaValidator.Validar): Cargos $2,500.00 vs Abonos $2,480.00 -> 'Póliza descuadrada por $20.00'."""
        validador = PolizaValidator()
        poliza = PolizaContable(
            folio="POL-TU03-ERR",
            fecha="2026-11-12",
            modulo_origen="VENTAS",
            concepto="Prueba TU-03 póliza descuadrada",
            usuario="contador_test",
            partidas=[
                PartidaPoliza("1120-CLIENTES", cargo=Decimal("2500.00"), abono=Decimal("0.00")),
                PartidaPoliza("4100-VENTAS", cargo=Decimal("0.00"), abono=Decimal("2480.00")),
            ],
        )

        # Validar resultado estructurado sin lanzar excepción (traza de forward chaining)
        res = validador.Validar(poliza, conn=self.erp.conn, raise_on_error=False)
        self.assertFalse(res.valida)
        self.assertEqual(res.error, "Póliza descuadrada por $20.00")
        self.assertEqual(res.regla_fallida, "R4_PARTIDA_DOBLE")
        self.assertEqual(res.diferencia, Decimal("20.00"))
        self.assertEqual(
            res.reglas_disparadas,
            ["R1_PARTIDAS_VALIDAS", "R2_CUENTAS_ACTIVAS", "R3_PERIODO_CONTABLE", "R4_PARTIDA_DOBLE"],
        )

        # Validar rechazo con excepción exacta y confirmar que NO se persiste
        with self.assertRaises(ErrorPolizaDescuadrada) as ctx:
            validador.validar_y_guardar(poliza, conn=self.erp.conn, bitacora=self.erp.bitacora)
        self.assertEqual(str(ctx.exception), "Póliza descuadrada por $20.00")
        self.assertEqual(self.erp.conn.execute("SELECT COUNT(*) FROM polizas_contables;").fetchone()[0], 0)

    def test_tu04_stock_service_reservar_concurrencia_version_7_a_8(self) -> None:
        """TU-04 (StockService.Reservar): Dos hilos compiten en versión 7 -> 1 sube a 8 y 1 recibe ErrorConcurrencia."""
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "tu04_stock.db"
            sistema = SistemaIntegridadERP(db_path)
            pid = sistema.registrar_producto("SKU-TU04", "CPU Ryzen 7", 6000, 4000, existencia_inicial=20, version=7)
            sistema.close()

            servicio = StockService(db_path)
            barrera = threading.Barrier(2)
            resultados: list[tuple[str, Any]] = []
            lock_res = threading.Lock()

            def _trabajador(hilo_id: str) -> None:
                barrera.wait()
                try:
                    res = servicio.Reservar(producto_id=pid, cantidad=4, version_esperada=7, usuario=hilo_id)
                    with lock_res:
                        resultados.append(("OK", res))
                except ErrorConcurrencia as err:
                    with lock_res:
                        resultados.append(("CONCURRENCIA", str(err)))

            hilos = [threading.Thread(target=_trabajador, args=(f"vendedor_{i}",)) for i in (1, 2)]
            for h in hilos:
                h.start()
            for h in hilos:
                h.join()

            estados = sorted(r[0] for r in resultados)
            self.assertEqual(estados, ["CONCURRENCIA", "OK"])
            res_ok = next(r[1] for r in resultados if r[0] == "OK")
            self.assertEqual(res_ok.version_anterior, 7)
            self.assertEqual(res_ok.version_nueva, 8)

            verificador = nucleo.abrir_conexion_sqlite(db_path)
            try:
                fila = verificador.execute(
                    "SELECT version, existencia_apartada FROM productos WHERE id = ?;", (pid,)
                ).fetchone()
                self.assertEqual(fila["version"], 8)
                self.assertEqual(fila["existencia_apartada"], 4)
            finally:
                verificador.close()

    def test_tu05_retry_queue_enviar_idempotencia_3_envios_un_cfdi(self) -> None:
        """TU-05 (RetryQueue.Enviar): 3 envíos con misma clave -> 1 solo CFDI y mismo UUID + backoff exponencial."""
        esperas_registradas: list[float] = []
        cola = RetryQueue(
            conn=self.erp.conn,
            base_delay=1.0,
            jitter_max=0.4,
            max_intentos=5,
            sleep_fn=esperas_registradas.append,
            seed=182078,
        )

        intentos_servicio = {"total_llamadas": 0, "cfdis_creados": 0}

        def _pac_con_fallas_transitorias(payload: dict[str, Any], key: str) -> dict[str, Any]:
            intentos_servicio["total_llamadas"] += 1
            # Simular 2 fallas transitorias de red antes del timbrado exitoso
            if intentos_servicio["total_llamadas"] <= 2:
                raise ConnectionError(f"SAT PAC timeout transitorio #{intentos_servicio['total_llamadas']}")
            intentos_servicio["cfdis_creados"] += 1
            return {
                "cfdi_uuid": str(uuid.uuid5(uuid.NAMESPACE_OID, f"cfdi-{key}")),
                "folio_factura": payload["folio"],
                "estatus": "TIMBRADO",
            }

        clave = "IDEMP-SAT-FAC-2026-0001"
        payload = {"folio": "FAC-0001", "total": "2500.00"}

        # 3 envíos con la misma clave de idempotencia
        envio_1 = cola.Enviar(clave, "SAT_TIMBRADO", payload, _pac_con_fallas_transitorias)
        envio_2 = cola.Enviar(clave, "SAT_TIMBRADO", payload, _pac_con_fallas_transitorias)
        envio_3 = cola.Enviar(clave, "SAT_TIMBRADO", payload, _pac_con_fallas_transitorias)

        # Solo 1 CFDI timbrado en total
        self.assertEqual(intentos_servicio["cfdis_creados"], 1)
        self.assertEqual(intentos_servicio["total_llamadas"], 3)
        self.assertFalse(envio_1.duplicado_evitado)
        self.assertTrue(envio_2.duplicado_evitado)
        self.assertTrue(envio_3.duplicado_evitado)

        # Todos devuelven exactamente el mismo UUID timbrado
        self.assertIsNotNone(envio_1.cfdi_uuid)
        self.assertEqual(envio_1.cfdi_uuid, envio_2.cfdi_uuid)
        self.assertEqual(envio_1.cfdi_uuid, envio_3.cfdi_uuid)

        # Verificar retroceso exponencial 1s+jitter, 2s+jitter
        self.assertEqual(len(esperas_registradas), 2)
        self.assertTrue(1.0 <= esperas_registradas[0] <= 1.4)
        self.assertTrue(2.0 <= esperas_registradas[1] <= 2.4)


class TestPruebasFuncionalesE2E(unittest.TestCase):
    """Pruebas funcionales end-to-end TF-01, TF-02 y TF-03 con simulación de fallas."""

    def test_tf01_falla_bd_mitad_recepcion_20_piezas(self) -> None:
        """TF-01: Recepción de 20 piezas interrumpida tras actualizar existencias y antes de CxP -> 0 residuos."""
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "tf01_recepcion.db"
            erp = SistemaIntegridadERP(db_path)
            erp.abrir_periodo("2026-11", "2026-11-01", "2026-11-30", "ABIERTO")
            prov_id = erp.registrar_proveedor("PROV-TF01", "Mayorista Hardware S.A.", "MHA210202XY9", "MORAL")
            prod_id = erp.registrar_producto("SKU-TF01", "RAM 16GB DDR5", 1800, 1100, existencia_inicial=12)

            stock_intermedio_visto: dict[str, int] = {}

            def _comprobar_antes_de_caida(conn_tx: sqlite3.Connection) -> None:
                # Confirmar que dentro de la TX sin confirmar SÍ se habían sumado las 20 piezas
                stock_intermedio_visto["dentro_tx"] = conn_tx.execute(
                    "SELECT existencia_fisica FROM productos WHERE id = ?;", (prod_id,)
                ).fetchone()[0]

            uow = erp.crear_unit_of_work(NivelAislamiento.SERIALIZABLE)
            recepcion = RecepcionCompra(
                folio="REC-TF01-CRASH",
                proveedor_id=prov_id,
                fecha="2026-11-18",
                usuario="almacen_tf01",
                partidas=[PartidaRecepcion(producto_id=prod_id, cantidad=20, costo_unitario=Decimal("1100.00"))],
            )

            with self.assertRaises(sqlite3.OperationalError):
                uow.registrar_recepcion_compra(
                    recepcion=recepcion,
                    poliza_validator=erp.validador_polizas,
                    simular_fallo_en_paso="caida_bd_post_existencias",
                    hook_post_existencias=_comprobar_antes_de_caida,
                )

            # Dentro de la TX llegó a 32 (12 + 20), pero tras la caída debe revertirse a 12 intacto
            self.assertEqual(stock_intermedio_visto["dentro_tx"], 32)
            self.assertEqual(
                erp.conn.execute("SELECT existencia_fisica FROM productos WHERE id = ?;", (prod_id,)).fetchone()[0],
                12,
            )
            self.assertEqual(erp.conn.execute("SELECT COUNT(*) FROM recepciones_compra;").fetchone()[0], 0)
            self.assertEqual(erp.conn.execute("SELECT COUNT(*) FROM recepcion_partidas;").fetchone()[0], 0)
            self.assertEqual(erp.conn.execute("SELECT COUNT(*) FROM cuentas_por_pagar;").fetchone()[0], 0)
            self.assertEqual(erp.conn.execute("SELECT COUNT(*) FROM polizas_contables;").fetchone()[0], 0)
            self.assertEqual(
                erp.conn.execute(
                    "SELECT COUNT(*) FROM movimientos_inventario WHERE tipo_movimiento = 'RECEPCION';"
                ).fetchone()[0],
                0,
            )
            erp.close()

    def test_tf02_venta_simultanea_ultima_existencia_3_piezas(self) -> None:
        """TF-02: Stock en 3; dos vendedores confirman 3 c/u -> 1 confirma, 1 falla 'Existencia insuficiente', stock=0."""
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "tf02_venta_concurrente.db"
            erp = SistemaIntegridadERP(db_path)
            prod_id = erp.registrar_producto("SKU-TF02", "Motherboard B650", 3500, 2200, existencia_inicial=3)
            erp.close()

            stock_svc = StockService(db_path)
            barrera = threading.Barrier(2)
            resultados: list[tuple[str, str]] = []
            lock = threading.Lock()

            def _vendedor(vendedor_id: int) -> None:
                barrera.wait()
                try:
                    stock_svc.confirmar_venta_existencias(
                        producto_id=prod_id,
                        cantidad=3,
                        pedido_id=100 + vendedor_id,
                        fecha="2026-11-20",
                        usuario=f"vendedor_{vendedor_id}",
                    )
                    with lock:
                        resultados.append(("CONFIRMADO", "OK"))
                except ErrorExistenciaInsuficiente as err:
                    with lock:
                        resultados.append(("RECHAZADO", str(err)))

            hilos = [threading.Thread(target=_vendedor, args=(i,)) for i in (1, 2)]
            for h in hilos:
                h.start()
            for h in hilos:
                h.join()

            self.assertEqual(sorted(r[0] for r in resultados), ["CONFIRMADO", "RECHAZADO"])
            msg_rechazo = next(r[1] for r in resultados if r[0] == "RECHAZADO")
            self.assertEqual(msg_rechazo, "Existencia insuficiente")

            conn_chk = nucleo.abrir_conexion_sqlite(db_path)
            try:
                stock_final = conn_chk.execute(
                    "SELECT existencia_fisica FROM productos WHERE id = ?;", (prod_id,)
                ).fetchone()[0]
                self.assertEqual(stock_final, 0)  # Jamás -3
            finally:
                conn_chk.close()

    def test_tf03_compensacion_saga_cobro_aprobado_con_error_erp(self) -> None:
        """TF-03: Pasarela aprueba cobro, falla ERP -> reembolso < 5 min, pedido 'Pago revertido' y bitácora con ambos eventos."""
        erp = SistemaIntegridadERP(":memory:")
        try:
            cli_id = erp.registrar_cliente("CLI-TF03", "Cliente Web S.A.", "CWE220303ZZ1", "MORAL")
            with erp.crear_unit_of_work():
                cur = erp.conn.execute(
                    """
                    INSERT INTO pedidos_venta (folio, cliente_id, fecha, moneda, tipo_cambio, es_credito, total, estatus, usuario)
                    VALUES ('PED-TF03-001', ?, '2026-11-20', 'MXN', 1.0, 0, 4999.00, 'BORRADOR', 'ecommerce');
                    """,
                    (cli_id,),
                )
                pedido_id = int(cur.lastrowid)

            reembolsos_recibidos: list[dict[str, Any]] = []

            def _pasarela_cobro(pid: int, monto: Decimal) -> dict[str, Any]:
                return {"aprobado": True, "referencia_pasarela": f"GW-TEST-{pid}", "monto": str(monto)}

            def _pasarela_reembolso(ref: str, monto: Decimal) -> dict[str, Any]:
                reg = {"reembolsado": True, "referencia_pasarela": ref, "referencia_reembolso": f"REFUND-{ref}", "monto": str(monto)}
                reembolsos_recibidos.append(reg)
                return reg

            def _registro_erp_fallido(_conn: sqlite3.Connection, _pid: int, _monto: Decimal, _ref: str) -> dict[str, Any]:
                raise RuntimeError("Error interno simulado al registrar pago en módulo contable ERP")

            resultado = erp.orquestador_saga.procesar_pago_en_linea_con_compensacion(
                pedido_id=pedido_id,
                monto=Decimal("4999.00"),
                pasarela_cobro_fn=_pasarela_cobro,
                pasarela_reembolso_fn=_pasarela_reembolso,
                registro_erp_fn=_registro_erp_fallido,
                usuario="ecommerce_tf03",
                direccion_ip="10.20.30.40",
            )

            self.assertEqual(resultado.estado_final, EstadoSaga.REVERTIDA)
            self.assertEqual(resultado.historial_estados, ["iniciada", "cobrada", "compensando", "revertida"])
            self.assertEqual(resultado.pasos_compensados, ["cobro_pasarela_externa"])
            self.assertLess(resultado.duracion_compensacion_seg, 300.0)  # < 5 minutos
            self.assertEqual(len(reembolsos_recibidos), 1)

            estatus_pedido = erp.conn.execute(
                "SELECT estatus FROM pedidos_venta WHERE id = ?;", (pedido_id,)
            ).fetchone()[0]
            self.assertEqual(estatus_pedido, "Pago revertido")

            eventos = erp.bitacora.consultar(erp.conn, entidad_id=str(pedido_id))
            acciones = [e["accion"] for e in eventos]
            self.assertIn("COBRO_APROBADO", acciones)
            self.assertIn("REEMBOLSO_COMPENSATORIO", acciones)
            self.assertTrue(erp.bitacora.verificar_cadena_integridad(erp.conn))
        finally:
            erp.close()


class TestReglasNegocioAgentesEIntegridad(unittest.TestCase):
    """Pruebas exhaustivas de RF-03, RF-05, RN-02..RN-05, Integridad de Datos, los 8 agentes y RNF-01."""

    def setUp(self) -> None:
        self.erp = SistemaIntegridadERP(":memory:")
        self.erp.abrir_periodo("2026-11", "2026-11-01", "2026-11-30", "ABIERTO")
        self.erp.abrir_periodo("2026-10", "2026-10-01", "2026-10-31", "CERRADO")

    def tearDown(self) -> None:
        self.erp.close()

    def test_rf03_bitacora_inmutable_app_y_triggers_sql(self) -> None:
        """RF-03: La bitácora registra usuario/IP/antes/después y bloquea edición y borrado."""
        with self.erp.crear_unit_of_work():
            self.erp.bitacora.registrar(
                conn=self.erp.conn,
                usuario="auditor_test",
                direccion_ip="192.168.1.50",
                modulo="INVENTARIO",
                accion="AJUSTE_STOCK",
                entidad="productos",
                entidad_id=1,
                valores_antes={"stock": 10},
                valores_despues={"stock": 12},
                monto=Decimal("2000.00"),
            )

        with self.assertRaises(ErrorBitacoraInmutable):
            self.erp.bitacora.editar(1, {"stock": 99})
        with self.assertRaises(ErrorBitacoraInmutable):
            self.erp.bitacora.borrar(1)

        # Incluso un intento directo de UPDATE o DELETE en SQL es bloqueado por trigger
        with self.assertRaises(sqlite3.IntegrityError):
            self.erp.conn.execute("UPDATE bitacora_auditoria SET usuario = 'hacked' WHERE id = 1;")
        with self.assertRaises(sqlite3.IntegrityError):
            self.erp.conn.execute("DELETE FROM bitacora_auditoria WHERE id = 1;")
        self.assertTrue(self.erp.bitacora.verificar_cadena_integridad(self.erp.conn))

    def test_rf05_cancelacion_por_documento_inverso_sin_borrado_fisico(self) -> None:
        """RF-05: Prohíbe borrado físico de recepción/factura y revierte inventario y contabilidad por inverso."""
        prov_id = self.erp.registrar_proveedor("PROV-INV", "Proveedor Inverso S.A.", "PIN200505AA1", "MORAL")
        prod_id = self.erp.registrar_producto("SKU-INV", "PSU 750W", 2000, 1200, existencia_inicial=5)

        rec = self.erp.registrar_recepcion_compra(
            RecepcionCompra(
                folio="REC-INV-001",
                proveedor_id=prov_id,
                fecha="2026-11-10",
                usuario="compras",
                partidas=[PartidaRecepcion(producto_id=prod_id, cantidad=6, costo_unitario=Decimal("1200.00"))],
            )
        )
        rec_id = rec["recepcion_id"]

        # Prohibición a nivel de aplicación y de trigger SQL
        with self.assertRaises(ErrorDocumentoInmutable):
            self.erp.cancelacion_service.eliminar_documento_fisicamente("RECEPCION", rec_id)
        with self.assertRaises(sqlite3.IntegrityError):
            self.erp.conn.execute("DELETE FROM recepciones_compra WHERE id = ?;", (rec_id,))

        # Cancelación mediante documento inverso
        res_cancel = self.erp.cancelacion_service.cancelar_documento(
            tipo_documento="RECEPCION",
            documento_id=rec_id,
            motivo="Devolución total por defecto de fábrica",
            fecha_cancelacion="2026-11-11",
            usuario="supervisor_compras",
            poliza_validator=self.erp.validador_polizas,
        )
        self.assertEqual(res_cancel["status"], "CANCELADO_POR_INVERSO")
        self.assertIsNotNone(res_cancel["poliza_inversa_id"])
        # Existencia vuelve exactamente a 5 (5 + 6 - 6)
        self.assertEqual(
            self.erp.conn.execute("SELECT existencia_fisica FROM productos WHERE id = ?;", (prod_id,)).fetchone()[0],
            5,
        )
        # El documento original sigue existiendo en estatus CANCELADA
        self.assertEqual(
            self.erp.conn.execute("SELECT estatus FROM recepciones_compra WHERE id = ?;", (rec_id,)).fetchone()[0],
            "CANCELADA",
        )
        self.assertEqual(self.erp.conn.execute("SELECT COUNT(*) FROM documentos_inversos;").fetchone()[0], 1)

    def test_rn02_inventario_negativo_solo_con_config_y_gerente(self) -> None:
        """RN-02: Solo permite inventario negativo si permitir_negativo=1 Y existe autorización gerencial."""
        prod_sin_perm = self.erp.registrar_producto("SKU-RN02A", "Item A", 100, 50, existencia_inicial=2, permitir_negativo=False)
        prod_con_perm = self.erp.registrar_producto("SKU-RN02B", "Item B", 100, 50, existencia_inicial=2, permitir_negativo=True)

        with self.assertRaises(ErrorExistenciaInsuficiente):
            self.erp.stock_service.confirmar_venta_existencias(prod_sin_perm, 5, 1, "2026-11-12", autorizado_por_gerente=True)
        with self.assertRaises(ErrorExistenciaInsuficiente):
            self.erp.stock_service.confirmar_venta_existencias(prod_con_perm, 5, 2, "2026-11-12", autorizado_por_gerente=False)

        ok = self.erp.stock_service.confirmar_venta_existencias(prod_con_perm, 5, 3, "2026-11-12", autorizado_por_gerente=True)
        self.assertEqual(ok["existencia_final"], -3)

    def test_rn03_periodo_cerrado_y_poliza_ajuste_contador_general(self) -> None:
        """RN-03: Bloquea movimientos en periodo cerrado; solo permite ajuste en periodo abierto con Contador General."""
        poliza_cerrada = PolizaContable(
            folio="POL-OCT-BLOQ",
            fecha="2026-10-15",
            modulo_origen="VENTAS",
            concepto="Intento en periodo cerrado",
            partidas=[
                PartidaPoliza("1120-CLIENTES", cargo=Decimal("1000.00")),
                PartidaPoliza("4100-VENTAS", abono=Decimal("1000.00")),
            ],
        )
        with self.assertRaises(ErrorPeriodoCerrado):
            self.erp.validador_polizas.Validar(poliza_cerrada, conn=self.erp.conn)

        # Póliza de ajuste sin rol Contador General -> rechazada
        poliza_ajuste_sin_rol = PolizaContable(
            folio="POL-AJUSTE-1",
            fecha="2026-11-05",
            modulo_origen="CONTABILIDAD",
            concepto="Ajuste corrección octubre",
            es_ajuste=True,
            rol_autorizador="Ventas",
            partidas=[
                PartidaPoliza("1120-CLIENTES", cargo=Decimal("500.00")),
                PartidaPoliza("4100-VENTAS", abono=Decimal("500.00")),
            ],
        )
        with self.assertRaises(ErrorAutorizacionRequerida):
            self.erp.validador_polizas.Validar(poliza_ajuste_sin_rol, conn=self.erp.conn)

        # Póliza de ajuste en periodo ABIERTO autorizada por Contador General -> aprobada
        poliza_ajuste_ok = PolizaContable(
            folio="POL-AJUSTE-2",
            fecha="2026-11-05",
            modulo_origen="CONTABILIDAD",
            concepto="Ajuste autorizado corrección octubre",
            es_ajuste=True,
            rol_autorizador="Contador General",
            autorizado_por="C.P. Laura Méndez",
            partidas=[
                PartidaPoliza("1120-CLIENTES", cargo=Decimal("500.00")),
                PartidaPoliza("4100-VENTAS", abono=Decimal("500.00")),
            ],
        )
        res = self.erp.validador_polizas.Validar(poliza_ajuste_ok, conn=self.erp.conn)
        self.assertTrue(res.valida)

        # Cuenta inactiva -> rechazada por R2_CUENTAS_ACTIVAS
        poliza_cta_inactiva = PolizaContable(
            folio="POL-INACTIVA",
            fecha="2026-11-05",
            modulo_origen="CONTABILIDAD",
            concepto="Cuenta inactiva",
            partidas=[
                PartidaPoliza("9999-CUENTA-INACTIVA", cargo=Decimal("100.00")),
                PartidaPoliza("1010-BANCOS", abono=Decimal("100.00")),
            ],
        )
        with self.assertRaises(ErrorCuentaInactiva):
            self.erp.validador_polizas.Validar(poliza_cta_inactiva, conn=self.erp.conn)

    def test_rn04_tipo_cambio_fix_utilidad_y_perdida_cambiaria(self) -> None:
        """RN-04: Registra operaciones USD con FIX Banxico y contabiliza utilidad y pérdida cambiaria al pago."""
        prov_id = self.erp.registrar_proveedor("PROV-FX", "Global Chips Inc.", "GCI200101FX1", "MORAL")
        prod_id = self.erp.registrar_producto("SKU-FX", "Chipset B650", 3000, 1000, existencia_inicial=0)
        banco_id = self.erp.registrar_cuenta_bancaria("BCO-FX", "Santander MX", "MXN", 1000000)

        self.erp.tipo_cambio_service.registrar_fix("2026-11-01", "USD", Decimal("20.00"))
        self.erp.tipo_cambio_service.registrar_fix("2026-11-10", "USD", Decimal("19.00"))  # Utilidad cambiaria
        self.erp.tipo_cambio_service.registrar_fix("2026-11-20", "USD", Decimal("21.50"))  # Pérdida cambiaria

        # Caso 1: Utilidad cambiaria (compra USD 1000 @ 20.00 = 20,000 MXN; paga @ 19.00 = 19,000 MXN -> +1,000)
        rec1 = self.erp.registrar_recepcion_compra(
            RecepcionCompra(
                folio="REC-FX-1",
                proveedor_id=prov_id,
                fecha="2026-11-01",
                moneda="USD",
                usuario="compras",
                partidas=[PartidaRecepcion(producto_id=prod_id, cantidad=10, costo_unitario=Decimal("100.00"))],
            )
        )
        pago1 = self.erp.tipo_cambio_service.registrar_pago_proveedor_moneda_extranjera(
            rec1["cxp_id"], banco_id, "2026-11-10", "tesoreria", poliza_validator=self.erp.validador_polizas
        )
        self.assertEqual(pago1["tipo_diferencia"], "UTILIDAD_CAMBIARIA")
        self.assertEqual(pago1["diferencia_cambiaria_mxn"], "1000.00")

        # Caso 2: Pérdida cambiaria (compra USD 1000 @ 20.00 = 20,000 MXN; paga @ 21.50 = 21,500 MXN -> -1,500)
        rec2 = self.erp.registrar_recepcion_compra(
            RecepcionCompra(
                folio="REC-FX-2",
                proveedor_id=prov_id,
                fecha="2026-11-01",
                moneda="USD",
                usuario="compras",
                partidas=[PartidaRecepcion(producto_id=prod_id, cantidad=10, costo_unitario=Decimal("100.00"))],
            )
        )
        pago2 = self.erp.tipo_cambio_service.registrar_pago_proveedor_moneda_extranjera(
            rec2["cxp_id"], banco_id, "2026-11-20", "tesoreria", poliza_validator=self.erp.validador_polizas
        )
        self.assertEqual(pago2["tipo_diferencia"], "PERDIDA_CAMBIARIA")
        self.assertEqual(pago2["diferencia_cambiaria_mxn"], "-1500.00")

    def test_rn05_limite_credito_y_agente_riesgo_c45(self) -> None:
        """RN-05 + Agente C4.5: Clasifica BAJO/MEDIO/ALTO y bloquea sobregiro salvo Crédito y Cobranza."""
        agente_c45 = AgenteRiesgoCredito()
        r_bajo = agente_c45.evaluar_cliente(1, 0.97, 0.0, 10000, 5000, 100000, dias_mora_max=0)
        r_medio = agente_c45.evaluar_cliente(2, 0.80, 9000.0, 60000, 22000, 100000, dias_mora_max=20)
        r_alto = agente_c45.evaluar_cliente(3, 0.45, 35000.0, 80000, 30000, 100000, dias_mora_max=65)

        self.assertEqual(r_bajo.nivel_riesgo, NivelRiesgoCredito.BAJO)
        self.assertEqual(r_medio.nivel_riesgo, NivelRiesgoCredito.MEDIO)
        self.assertEqual(r_alto.nivel_riesgo, NivelRiesgoCredito.ALTO)
        self.assertTrue(r_alto.requiere_autorizacion)
        self.assertTrue(len(r_alto.ruta_decision) >= 1)

        cli_id = self.erp.registrar_cliente(
            "CLI-LIM", "Empresa Límite S.A.", "ELI200202AB3", "MORAL",
            limite_credito=20000, saldo_pendiente=15000, saldo_vencido=0, historial_pagos=0.95
        )
        # 15,000 + 8,000 > 20,000 -> bloquea sin autorización
        with self.assertRaises(ErrorLimiteCreditoExcedido):
            self.erp.credito_service.validar_venta_credito(cli_id, 8000, agente_riesgo=agente_c45)

        # Con autorización de Crédito y Cobranza -> aprueba excepción
        ok = self.erp.credito_service.validar_venta_credito(
            cli_id, 8000, rol_autorizador="Crédito y Cobranza", agente_riesgo=agente_c45
        )
        self.assertTrue(ok["aprobado"])
        self.assertTrue(ok["autorizado_por_excepcion"])

    def test_integridad_datos_rfc_12_13_check_y_on_delete_restrict(self) -> None:
        """Integridad de Datos: RFC 12 moral / 13 física, CHECK > 0 y ON DELETE RESTRICT."""
        self.assertEqual(validar_rfc("ABC200101XY1", "MORAL"), "ABC200101XY1")
        self.assertEqual(validar_rfc("GARC900515AB2", "FISICA"), "GARC900515AB2")

        with self.assertRaises(ErrorValidacionDominio):
            validar_rfc("ABCD200101XY1", "MORAL")  # 13 chars no válido para MORAL
        with self.assertRaises(ErrorValidacionDominio):
            validar_rfc("ABC200101XY1", "FISICA")  # 12 chars no válido para FISICA

        # CHECK precio > 0 a nivel BD
        with self.assertRaises(sqlite3.IntegrityError):
            self.erp.conn.execute(
                "INSERT INTO productos (sku, nombre, precio_unitario, costo_unitario) VALUES ('BAD-1', 'Bad', 0, 10);"
            )

        # ON DELETE RESTRICT impide borrar proveedor con recepción/CxP
        prov_id = self.erp.registrar_proveedor("PROV-RES", "Restringido S.A.", "RES200101ZZ8", "MORAL")
        prod_id = self.erp.registrar_producto("SKU-RES", "Componente", 500, 300, existencia_inicial=5)
        self.erp.registrar_recepcion_compra(
            RecepcionCompra(
                folio="REC-RES-1",
                proveedor_id=prov_id,
                fecha="2026-11-10",
                usuario="compras",
                partidas=[PartidaRecepcion(producto_id=prod_id, cantidad=2, costo_unitario=Decimal("300.00"))],
            )
        )
        with self.assertRaises(sqlite3.IntegrityError):
            self.erp.conn.execute("DELETE FROM proveedores WHERE id = ?;", (prov_id,))

    def test_agente_concurrencia_wait_for_graph_dfs_deadlock_aborta_mas_reciente(self) -> None:
        """Agente Concurrencia (Wait-For Graph + DFS): Detecta ciclo 3 nodos y aborta TX más reciente."""
        agente = AgenteConcurrencia()
        agente.solicitar_recurso("TX-1", "REC-A")
        agente.solicitar_recurso("TX-2", "REC-B")
        agente.solicitar_recurso("TX-3", "REC-C")

        # TX-1 espera REC-B (de TX-2), TX-2 espera REC-C (de TX-3) -> aún no hay ciclo
        r1 = agente.solicitar_recurso("TX-1", "REC-B")
        r2 = agente.solicitar_recurso("TX-2", "REC-C")
        self.assertEqual(r1["estado"], "ESPERANDO")
        self.assertEqual(r2["estado"], "ESPERANDO")
        self.assertIsNone(agente.detectar_ciclo_dfs())

        # TX-3 pide REC-A (de TX-1) -> ciclo TX-1 -> TX-2 -> TX-3 -> TX-1!
        # La transacción más reciente es TX-3 -> debe abortarse y encolarse a reintento.
        with self.assertRaises(ErrorDeadlockDetectado) as ctx:
            agente.solicitar_recurso("TX-3", "REC-A")

        self.assertEqual(ctx.exception.transaccion_abortada, "TX-3")
        self.assertGreaterEqual(len(ctx.exception.ciclo), 4)
        self.assertEqual(len(agente.cola_reintentos_deadlock), 1)
        self.assertEqual(agente.cola_reintentos_deadlock[0]["tx_id"], "TX-3")
        self.assertIsNone(agente.detectar_ciclo_dfs())

    def test_agente_detector_anomalias_isolation_forest(self) -> None:
        """Agente Detector de Anomalías (Isolation Forest): Detecta ajuste fuera de horario, cancelaciones y monto atípico."""
        registros_normales = [
            {
                "id": i + 1,
                "usuario": f"op_{i % 4}",
                "fecha_hora": f"2026-11-10T{9 + (i % 8):02d}:15:00Z",
                "direccion_ip": "10.0.0.10",
                "modulo": "VENTAS",
                "accion": "CONFIRMAR_VENTA",
                "entidad": "facturas_venta",
                "entidad_id": str(i + 1),
                "monto": 1200.0 + (i % 5) * 150.0,
            }
            for i in range(40)
        ]
        # Inyectar 3 anomalías explícitas descritas en el PDF:
        # 1) Ajuste de inventario a las 03:15 AM
        # 2) Monto extremo atípico ($950,000)
        # 3) Cancelaciones repetidas por un mismo usuario sospechoso
        anomalias_inyectadas = [
            {
                "id": 901,
                "usuario": "almacen_noche",
                "fecha_hora": "2026-11-11T03:15:00Z",
                "direccion_ip": "10.0.0.99",
                "modulo": "INVENTARIO",
                "accion": "AJUSTE_INVENTARIO",
                "entidad": "productos",
                "entidad_id": "99",
                "monto": 85000.0,
            },
            {
                "id": 902,
                "usuario": "ventas_ext",
                "fecha_hora": "2026-11-11T02:40:00Z",
                "direccion_ip": "10.0.0.98",
                "modulo": "VENTAS",
                "accion": "CONFIRMAR_VENTA",
                "entidad": "facturas_venta",
                "entidad_id": "902",
                "monto": 950000.0,
            },
            *[
                {
                    "id": 910 + k,
                    "usuario": "cancelador_serial",
                    "fecha_hora": f"2026-11-11T23:{10 + k:02d}:00Z",
                    "direccion_ip": "10.0.0.77",
                    "modulo": "VENTAS",
                    "accion": "CANCELAR_FACTURA",
                    "entidad": "facturas_venta",
                    "entidad_id": str(910 + k),
                    "monto": 45000.0,
                }
                for k in range(4)
            ],
        ]

        detector = AgenteDetectorAnomalias(n_estimators=120, umbral_anomalia=0.58, seed=182078)
        res = detector.analizar_bitacora(conn=self.erp.conn, registros=registros_normales + anomalias_inyectadas)

        self.assertGreaterEqual(res["anomalias_detectadas"], 3)
        refs_alertadas = {a.referencia for a in res["alertas"]}
        self.assertIn("BITACORA-901", refs_alertadas)
        self.assertIn("BITACORA-902", refs_alertadas)
        self.assertTrue(all(a.destinatario == "Auditor" for a in res["alertas"]))
        # Verificar persistencia de alertas para el Auditor
        self.assertGreaterEqual(
            self.erp.conn.execute("SELECT COUNT(*) FROM alertas_integridad WHERE destinatario = 'Auditor';").fetchone()[0],
            3,
        )

    def test_agente_reabastecimiento_holt_winters_pronostico_y_oc(self) -> None:
        """Agente Reabastecimiento (Holt-Winters): Pronostica demanda estacional y sugiere OC preventiva."""
        # Serie con tendencia creciente y estacionalidad trimestral m=4
        serie = [10, 15, 12, 20, 12, 17, 14, 22, 14, 19, 16, 24]
        agente = AgenteReabastecimiento()

        # Existencia disponible baja (25) vs demanda próxima de 3 periodos (~16 + 21 + 18 = 55) -> sugiere OC
        sug = agente.evaluar_producto(
            producto_id=1,
            sku="GPU-RTX",
            existencia_fisica=30,
            existencia_apartada=5,
            serie_demanda=serie,
            horizonte_periodos=3,
            periodo_estacional=4,
            conn=self.erp.conn,
        )
        self.assertIsNotNone(sug)
        assert sug is not None
        self.assertEqual(len(sug.pronostico_por_periodo), 3)
        # Validar que el pronóstico captura el crecimiento estacional (~16, ~21, ~18)
        self.assertGreater(sug.pronostico_por_periodo[1], sug.pronostico_por_periodo[0])
        self.assertGreater(sug.cantidad_sugerida, 20)

        # Con inventario sobrado (500) -> no genera OC innecesaria
        sin_sug = agente.evaluar_producto(
            producto_id=1,
            sku="GPU-RTX",
            existencia_fisica=500,
            existencia_apartada=0,
            serie_demanda=serie,
            horizonte_periodos=3,
            periodo_estacional=4,
        )
        self.assertIsNone(sin_sug)

    def test_agente_conciliador_sha256_limpio_discrepancia_y_comercial_sqlite(self) -> None:
        """Agente Conciliador (SHA-256): Concilia lotes nocturnos, localiza lote alterado y audita commercial_*."""
        prov_id = self.erp.registrar_proveedor("PROV-CON", "Proveedor Concilia S.A.", "PCO200101AA2", "MORAL")
        prod_id = self.erp.registrar_producto("SKU-CON", "Fuente 750W", 2200, 1400, existencia_inicial=10)
        self.erp.registrar_recepcion_compra(
            RecepcionCompra(
                folio="REC-CON-1",
                proveedor_id=prov_id,
                fecha="2026-11-15",
                usuario="compras",
                partidas=[PartidaRecepcion(producto_id=prod_id, cantidad=5, costo_unitario=Decimal("1400.00"))],
            )
        )

        # 1. Conciliación nocturna limpia -> todos los hashes SHA-256 coinciden
        res_ok = self.erp.agente_conciliador.conciliar_nocturno(self.erp.conn, "2026-11-30")
        self.assertTrue(res_ok["conciliado_global"])
        self.assertEqual(res_ok["lotes_con_discrepancia"], [])

        # 2. Alteración fuera de flujo en inventario -> localiza exactamente LOTE-2026-11-30-INVENTARIO y alerta a Sistemas
        self.erp.conn.execute("UPDATE productos SET existencia_fisica = 99 WHERE id = ?;", (prod_id,))
        res_fail = self.erp.agente_conciliador.conciliar_nocturno(self.erp.conn, "2026-11-30")
        self.assertFalse(res_fail["conciliado_global"])
        self.assertEqual(res_fail["lotes_con_discrepancia"], ["LOTE-2026-11-30-INVENTARIO"])
        self.assertEqual(res_fail["alertas"][0].destinatario, "Sistemas")

        # 3. Puente con el esquema preexistente del repositorio (`sql/comercial_schema_sqlite.sql`)
        from src.erp_comercial_cristian import ComercialERP

        com_erp = ComercialERP(":memory:")
        try:
            com_erp.bootstrap_admin("admin@erp.test", "Admin123!")
            tok = com_erp.login("admin@erp.test", "Admin123!")
            com_erp.add_product(tok, "PC-001", "Gaming PC", "25000.00", "18000.00", stock=10)
            res_com = AgenteConciliador().conciliar_esquema_comercial_sqlite(com_erp.connection)
            self.assertTrue(res_com["integridad_ok"])
            self.assertEqual(res_com["hash_movimientos_sha256"], res_com["hash_stock_sha256"])
        finally:
            com_erp.close()

    def test_rnf01_rendimiento_300_operaciones_concurrentes_menor_2_segundos(self) -> None:
        """RNF-01: Verifica que 300 operaciones concurrentes compuestas completen con latencia promedio < 2.0 s."""
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "rnf01_perf.db"
            erp = SistemaIntegridadERP(db_path)
            pids = [
                erp.registrar_producto(f"SKU-PERF-{i}", f"Producto {i}", 100, 50, existencia_inicial=1000)
                for i in range(10)
            ]
            erp.close()

            stock_svc = StockService(db_path)
            inicio_global = time.perf_counter()

            def _op_usuario(idx: int) -> float:
                t0 = time.perf_counter()
                pid = pids[idx % len(pids)]
                stock_svc.confirmar_venta_existencias(
                    producto_id=pid,
                    cantidad=1,
                    pedido_id=5000 + idx,
                    fecha="2026-11-25",
                    usuario=f"usr_{idx}",
                    max_reintentos_lock=10,
                )
                return time.perf_counter() - t0

            with ThreadPoolExecutor(max_workers=20) as pool:
                latencias = list(pool.map(_op_usuario, range(300)))

            duracion_total = time.perf_counter() - inicio_global
            latencia_p95 = sorted(latencias)[int(0.95 * len(latencias))]
            self.assertEqual(len(latencias), 300)
            self.assertLess(latencia_p95, 2.0)  # RNF-01: < 2 segundos
            self.assertLess(duracion_total, 10.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
