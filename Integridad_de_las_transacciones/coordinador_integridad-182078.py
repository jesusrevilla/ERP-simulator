"""Coordinador unificado del sistema de Agentes IA para Integridad Transaccional ERP.

Integra el núcleo ACID (`UnitOfWork`, `BitacoraInmutable`, `StockService`,
`CancelacionInversaService`, `TipoCambioService`, `CreditoService`) con los
8 agentes inteligentes requeridos por `Requerimientos_Integridad_ERP_Sandra_Puente_177886.pdf`.

Uso desde terminal:
    python Integridad_de_las_transacciones/coordinador_integridad-182078.py --demo
    python Integridad_de_las_transacciones/coordinador_integridad-182078.py --conciliar-comercial ruta.db

Autoría: 182078
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import uuid
from decimal import Decimal
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from typing import Any, Callable


def _cargar_hermano(nombre_archivo: str) -> Any:
    ruta = Path(__file__).resolve().parent / nombre_archivo
    nombre_mod = f"erp_integridad_{ruta.stem.replace('-', '_')}"
    if nombre_mod in sys.modules:
        return sys.modules[nombre_mod]
    spec = spec_from_file_location(nombre_mod, ruta)
    assert spec is not None and spec.loader is not None
    mod = module_from_spec(spec)
    sys.modules[nombre_mod] = mod
    spec.loader.exec_module(mod)
    return mod


_modelos = _cargar_hermano("modelos_excepciones-182078.py")
_nucleo = _cargar_hermano("nucleo_transaccional-182078.py")
_agentes = _cargar_hermano("agentes_ia-182078.py")

NivelAislamiento = _modelos.NivelAislamiento
PartidaPoliza = _modelos.PartidaPoliza
PolizaContable = _modelos.PolizaContable
PartidaRecepcion = _modelos.PartidaRecepcion
RecepcionCompra = _modelos.RecepcionCompra
PoliticasRNF = _modelos.PoliticasRNF
ErrorExistenciaInsuficiente = _modelos.ErrorExistenciaInsuficiente
ErrorPolizaDescuadrada = _modelos.ErrorPolizaDescuadrada
a_decimal = _modelos.a_decimal
validar_rfc = _modelos.validar_rfc
validar_cantidad_positiva = _modelos.validar_cantidad_positiva
validar_monto_positivo = _modelos.validar_monto_positivo
configurar_logger = _modelos.configurar_logger

abrir_conexion_sqlite = _nucleo.abrir_conexion_sqlite
inicializar_esquema_integridad = _nucleo.inicializar_esquema_integridad
cargar_catalogo_base = _nucleo.cargar_catalogo_base
BitacoraInmutable = _nucleo.BitacoraInmutable
UnitOfWork = _nucleo.UnitOfWork
StockService = _nucleo.StockService
CancelacionInversaService = _nucleo.CancelacionInversaService
TipoCambioService = _nucleo.TipoCambioService
CreditoService = _nucleo.CreditoService
persistir_poliza_contable = _nucleo.persistir_poliza_contable

PolizaValidator = _agentes.PolizaValidator
AgenteConcurrencia = _agentes.AgenteConcurrencia
RetryQueue = _agentes.RetryQueue
AgenteOrquestadorCompensaciones = _agentes.AgenteOrquestadorCompensaciones
AgenteDetectorAnomalias = _agentes.AgenteDetectorAnomalias
AgenteReabastecimiento = _agentes.AgenteReabastecimiento
AgenteRiesgoCredito = _agentes.AgenteRiesgoCredito
AgenteConciliador = _agentes.AgenteConciliador

LOGGER = configurar_logger("erp.integridad.coordinador.182078")


class SistemaIntegridadERP:
    """Fachada coordinada que reúne el núcleo ACID y los 8 agentes de IA del ERP."""

    def __init__(
        self,
        base_datos: str | Path = ":memory:",
        sleep_fn: Callable[[float], None] | None = None,
        politicas_rnf: PoliticasRNF | None = None,
    ) -> None:
        self.base_datos = base_datos
        self.politicas_rnf = politicas_rnf or PoliticasRNF()
        self.conn: sqlite3.Connection = abrir_conexion_sqlite(base_datos)
        inicializar_esquema_integridad(self.conn)
        cargar_catalogo_base(self.conn)

        # Servicios de núcleo transaccional
        self.bitacora = BitacoraInmutable()
        self.agente_concurrencia = AgenteConcurrencia()
        self.stock_service = StockService(
            base_datos=self.conn if str(base_datos) == ":memory:" else base_datos,
            bitacora=self.bitacora,
            agente_concurrencia=self.agente_concurrencia,
        )
        self.cancelacion_service = CancelacionInversaService(self.conn, self.bitacora)
        self.tipo_cambio_service = TipoCambioService(self.conn, self.bitacora)
        self.credito_service = CreditoService(self.conn)

        # Los 8 Agentes Inteligentes
        self.validador_polizas = PolizaValidator()
        self.agente_reintentos = RetryQueue(
            conn=self.conn,
            base_delay=1.0,
            jitter_max=0.35,
            max_intentos=4,
            sleep_fn=sleep_fn or (lambda _s: None),
            seed=182078,
        )
        self.orquestador_saga = AgenteOrquestadorCompensaciones(
            conn=self.conn,
            bitacora=self.bitacora,
            umbral_compensacion_seg=self.politicas_rnf.umbral_compensacion_saga_segundos,
        )
        self.detector_anomalias = AgenteDetectorAnomalias(seed=182078)
        self.agente_reabastecimiento = AgenteReabastecimiento()
        self.agente_riesgo_credito = AgenteRiesgoCredito()
        self.agente_conciliador = AgenteConciliador()

    def close(self) -> None:
        """Cierra limpiamente la conexión de base de datos."""
        self.conn.close()

    def crear_unit_of_work(
        self, nivel_aislamiento: NivelAislamiento = NivelAislamiento.SERIALIZABLE
    ) -> UnitOfWork:
        """Crea una instancia de UnitOfWork con el nivel de aislamiento indicado."""
        return UnitOfWork(self.conn, nivel_aislamiento=nivel_aislamiento, bitacora=self.bitacora)

    # ------------------------------------------------------------------------
    # Catálogos y configuración base con validaciones de dominio
    # ------------------------------------------------------------------------
    def abrir_periodo(self, periodo: str, fecha_inicio: str, fecha_fin: str, estatus: str = "ABIERTO") -> None:
        """Registra o actualiza un periodo contable (RN-03)."""
        with self.crear_unit_of_work():
            self.conn.execute(
                """
                INSERT INTO periodos_contables (periodo, fecha_inicio, fecha_fin, estatus)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(periodo) DO UPDATE SET estatus = excluded.estatus;
                """,
                (periodo, fecha_inicio, fecha_fin, estatus),
            )

    def registrar_proveedor(
        self, codigo: str, razon_social: str, rfc: str, tipo_persona: str = "MORAL"
    ) -> int:
        """Registra proveedor validando formato RFC de 12 o 13 caracteres."""
        rfc_valido = validar_rfc(rfc, tipo_persona)
        with self.crear_unit_of_work():
            cur = self.conn.execute(
                "INSERT INTO proveedores (codigo, razon_social, tipo_persona, rfc) VALUES (?, ?, ?, ?);",
                (codigo.strip().upper(), razon_social.strip(), tipo_persona.upper(), rfc_valido),
            )
            return int(cur.lastrowid)

    def registrar_cliente(
        self,
        codigo: str,
        razon_social: str,
        rfc: str,
        tipo_persona: str = "MORAL",
        limite_credito: Decimal | float = Decimal("100000.00"),
        saldo_pendiente: Decimal | float = Decimal("0.00"),
        saldo_vencido: Decimal | float = Decimal("0.00"),
        historial_pagos: float = 0.96,
        dias_mora_max: int = 0,
    ) -> int:
        """Registra cliente validando RFC 12/13 y parámetros crediticios (RN-05)."""
        rfc_valido = validar_rfc(rfc, tipo_persona)
        with self.crear_unit_of_work():
            cur = self.conn.execute(
                """
                INSERT INTO clientes (
                    codigo, razon_social, tipo_persona, rfc, limite_credito,
                    saldo_pendiente, saldo_vencido, historial_pagos, dias_mora_max
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    codigo.strip().upper(),
                    razon_social.strip(),
                    tipo_persona.upper(),
                    rfc_valido,
                    float(a_decimal(limite_credito)),
                    float(a_decimal(saldo_pendiente)),
                    float(a_decimal(saldo_vencido)),
                    float(historial_pagos),
                    int(dias_mora_max),
                ),
            )
            return int(cur.lastrowid)

    def registrar_producto(
        self,
        sku: str,
        nombre: str,
        precio_unitario: Decimal | float,
        costo_unitario: Decimal | float,
        existencia_inicial: int = 0,
        stock_minimo: int = 5,
        permitir_negativo: bool = False,
        version: int = 1,
        fecha: str = "2026-11-01",
        usuario: str = "admin",
    ) -> int:
        """Registra producto con restricciones CHECK > 0 y movimiento inicial conciliable."""
        precio = validar_monto_positivo(precio_unitario, "precio_unitario")
        costo = validar_monto_positivo(costo_unitario, "costo_unitario")
        with self.crear_unit_of_work():
            cur = self.conn.execute(
                """
                INSERT INTO productos (
                    sku, nombre, precio_unitario, costo_unitario, existencia_fisica,
                    existencia_apartada, stock_minimo, permitir_negativo, version
                ) VALUES (?, ?, ?, ?, ?, 0, ?, ?, ?);
                """,
                (
                    sku.strip().upper(),
                    nombre.strip(),
                    float(precio),
                    float(costo),
                    int(existencia_inicial),
                    int(stock_minimo),
                    1 if permitir_negativo else 0,
                    int(version),
                ),
            )
            pid = int(cur.lastrowid)
            if existencia_inicial > 0:
                self.conn.execute(
                    """
                    INSERT INTO movimientos_inventario (
                        producto_id, tipo_movimiento, cantidad_delta,
                        documento_tipo, documento_id, fecha, usuario
                    ) VALUES (?, 'AJUSTE', ?, 'ALTA_PRODUCTO', ?, ?, ?);
                    """,
                    (pid, int(existencia_inicial), pid, fecha, usuario),
                )
            return pid

    def registrar_cuenta_bancaria(
        self, codigo: str, banco: str, moneda: str = "MXN", saldo: Decimal | float = Decimal("0.00")
    ) -> int:
        with self.crear_unit_of_work():
            cur = self.conn.execute(
                "INSERT INTO cuentas_bancarias (codigo, banco, moneda, saldo) VALUES (?, ?, ?, ?);",
                (codigo.strip().upper(), banco.strip(), moneda.upper(), float(a_decimal(saldo))),
            )
            return int(cur.lastrowid)

    # ------------------------------------------------------------------------
    # Flujos de Negocio Coordinados End-to-End
    # ------------------------------------------------------------------------
    def registrar_recepcion_compra(
        self,
        recepcion: RecepcionCompra,
        direccion_ip: str = "127.0.0.1",
        simular_fallo_en_paso: str | None = None,
    ) -> dict[str, Any]:
        """RF-01 + RN-01 + RN-03 + RN-04: Recepción atómica multi-tabla con TC FIX y validación de póliza."""
        if recepcion.moneda.upper() != "MXN":
            recepcion.tipo_cambio = self.tipo_cambio_service.obtener_fix(recepcion.fecha, recepcion.moneda, "MXN")
        uow = self.crear_unit_of_work(NivelAislamiento.SERIALIZABLE)
        return uow.registrar_recepcion_compra(
            recepcion=recepcion,
            poliza_validator=self.validador_polizas,
            generar_poliza=True,
            direccion_ip=direccion_ip,
            simular_fallo_en_paso=simular_fallo_en_paso,
        )

    def confirmar_pedido_venta_completo(
        self,
        cliente_id: int,
        producto_id: int,
        cantidad: int,
        fecha: str,
        usuario: str = "vendedor",
        direccion_ip: str = "127.0.0.1",
        es_credito: bool = True,
        moneda: str = "MXN",
        rol_autorizador_credito: str | None = None,
        autorizado_negativo_gerente: bool = False,
        tasa_iva: Decimal = Decimal("0.16"),
    ) -> dict[str, Any]:
        """Ejecuta venta completa integrando RN-05 (C4.5), RN-02, RN-04, RN-01/RN-03 y RF-01/RF-03."""
        validar_cantidad_positiva(cantidad, "cantidad")
        tc = self.tipo_cambio_service.obtener_fix(fecha, moneda, "MXN")
        prod = self.conn.execute("SELECT * FROM productos WHERE id = ? AND activo = 1;", (producto_id,)).fetchone()
        if prod is None:
            raise ValueError(f"Producto #{producto_id} inexistente o inactivo")

        precio = a_decimal(prod["precio_unitario"])
        subtotal_orig = a_decimal(precio * cantidad)
        iva_orig = a_decimal(subtotal_orig * tasa_iva)
        total_orig = a_decimal(subtotal_orig + iva_orig)
        subtotal_mxn = a_decimal(subtotal_orig * tc)
        iva_mxn = a_decimal(iva_orig * tc)
        total_mxn = a_decimal(subtotal_mxn + iva_mxn)

        # 1. Validación RN-05 + Agente de Riesgo de Crédito C4.5
        eval_credito = None
        if es_credito:
            eval_credito = self.credito_service.validar_venta_credito(
                cliente_id=cliente_id,
                monto_nuevo_pedido=total_mxn,
                rol_autorizador=rol_autorizador_credito,
                agente_riesgo=self.agente_riesgo_credito,
            )

        # 2. Transacción atómica SERIALIZABLE (RF-01, RF-02, RN-01, RN-02, RN-03, RF-03)
        uow = self.crear_unit_of_work(NivelAislamiento.SERIALIZABLE)
        uow.begin()
        try:
            prod_lock = self.conn.execute(
                "SELECT existencia_fisica, existencia_apartada, permitir_negativo, version FROM productos WHERE id = ?;",
                (producto_id,),
            ).fetchone()
            fisica = int(prod_lock["existencia_fisica"])
            apartada = int(prod_lock["existencia_apartada"])
            permitir_neg = int(prod_lock["permitir_negativo"]) == 1
            ver = int(prod_lock["version"])

            if (fisica - apartada - cantidad) < 0 and not (permitir_neg and autorizado_negativo_gerente):
                raise ErrorExistenciaInsuficiente("Existencia insuficiente")

            folio_ped = self.stock_service.obtener_siguiente_folio("PEDIDO", conn=self.conn)
            folio_fac = self.stock_service.obtener_siguiente_folio("FACTURA", conn=self.conn)
            folio_cxc = self.stock_service.obtener_siguiente_folio("CXC", conn=self.conn)
            folio_pol = self.stock_service.obtener_siguiente_folio("POLIZA", conn=self.conn)

            cur_ped = uow.execute(
                """
                INSERT INTO pedidos_venta (
                    folio, cliente_id, fecha, moneda, tipo_cambio, es_credito, total, estatus,
                    autorizado_credito_por, autorizado_negativo_por, usuario
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'CONFIRMADO', ?, ?, ?);
                """,
                (
                    folio_ped,
                    cliente_id,
                    fecha,
                    moneda.upper(),
                    float(tc),
                    1 if es_credito else 0,
                    float(total_orig),
                    rol_autorizador_credito,
                    "Gerente" if autorizado_negativo_gerente else None,
                    usuario,
                ),
            )
            pedido_id = int(cur_ped.lastrowid)

            uow.execute(
                """
                INSERT INTO pedido_partidas (pedido_id, producto_id, cantidad, precio_unitario, subtotal)
                VALUES (?, ?, ?, ?, ?);
                """,
                (pedido_id, producto_id, cantidad, float(precio), float(subtotal_orig)),
            )

            cur_upd = uow.execute(
                "UPDATE productos SET existencia_fisica = existencia_fisica - ?, version = version + 1 WHERE id = ? AND version = ?;",
                (cantidad, producto_id, ver),
            )
            if cur_upd.rowcount != 1:
                raise ErrorExistenciaInsuficiente("Existencia insuficiente")

            uow.execute(
                """
                INSERT INTO movimientos_inventario (
                    producto_id, tipo_movimiento, cantidad_delta,
                    documento_tipo, documento_id, fecha, usuario
                ) VALUES (?, 'VENTA', ?, 'FACTURA', ?, ?, ?);
                """,
                (producto_id, -cantidad, pedido_id, fecha, usuario),
            )

            cur_fac = uow.execute(
                """
                INSERT INTO facturas_venta (
                    folio, pedido_id, cliente_id, fecha, moneda, tipo_cambio,
                    subtotal, iva, total, estatus
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'CONFIRMADA');
                """,
                (folio_fac, pedido_id, cliente_id, fecha, moneda.upper(), float(tc), float(subtotal_orig), float(iva_orig), float(total_orig)),
            )
            factura_id = int(cur_fac.lastrowid)

            if es_credito:
                uow.execute(
                    """
                    INSERT INTO cuentas_por_cobrar (
                        folio, factura_id, cliente_id, fecha_emision, moneda,
                        tipo_cambio_origen, monto_moneda_origen, monto_mxn,
                        saldo_pendiente_origen, estatus
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDIENTE');
                    """,
                    (folio_cxc, factura_id, cliente_id, fecha, moneda.upper(), float(tc), float(total_orig), float(total_mxn), float(total_orig)),
                )
                uow.execute(
                    "UPDATE clientes SET saldo_pendiente = saldo_pendiente + ? WHERE id = ?;",
                    (float(total_mxn), cliente_id),
                )

            cuenta_cargo = "1120-CLIENTES" if es_credito else "1010-BANCOS"
            poliza = PolizaContable(
                folio=folio_pol,
                fecha=fecha,
                modulo_origen="VENTAS",
                documento_origen_tipo="FACTURA",
                documento_origen_id=factura_id,
                concepto=f"Factura de venta {folio_fac}",
                usuario=usuario,
                partidas=[
                    PartidaPoliza(cuenta_cargo, cargo=total_mxn, abono=Decimal("0.00"), descripcion=folio_fac),
                    PartidaPoliza("4100-VENTAS", cargo=Decimal("0.00"), abono=subtotal_mxn, descripcion=folio_fac),
                    PartidaPoliza("2160-IVA-TRASLADADO", cargo=Decimal("0.00"), abono=iva_mxn, descripcion=folio_fac),
                ],
            )
            self.validador_polizas.Validar(poliza, conn=self.conn, raise_on_error=True)
            poliza_id = persistir_poliza_contable(self.conn, poliza)

            self.bitacora.registrar(
                conn=self.conn,
                usuario=usuario,
                direccion_ip=direccion_ip,
                modulo="VENTAS",
                accion="CONFIRMAR_VENTA",
                entidad="facturas_venta",
                entidad_id=factura_id,
                valores_antes={"existencia_fisica": fisica},
                valores_despues={"existencia_fisica": fisica - cantidad, "factura": folio_fac, "poliza_id": poliza_id},
                monto=total_mxn,
            )
            uow.Commit()
            return {
                "status": "CONFIRMADO",
                "pedido_id": pedido_id,
                "factura_id": factura_id,
                "folio_factura": folio_fac,
                "poliza_id": poliza_id,
                "total_mxn": str(total_mxn),
                "evaluacion_credito": eval_credito,
            }
        except BaseException:
            uow.Rollback()
            raise


def ejecutar_demostracion_completa() -> dict[str, Any]:
    """Ejecuta una demostración reproducible en memoria de todos los componentes y 8 agentes."""
    erp = SistemaIntegridadERP(":memory:")
    try:
        erp.abrir_periodo("2026-11", "2026-11-01", "2026-11-30", "ABIERTO")
        erp.abrir_periodo("2026-10", "2026-10-01", "2026-10-31", "CERRADO")
        erp.tipo_cambio_service.registrar_fix("2026-11-10", "USD", Decimal("20.00"))
        erp.tipo_cambio_service.registrar_fix("2026-11-15", "USD", Decimal("19.50"))

        prov_id = erp.registrar_proveedor("PROV-01", "Componentes Tech S.A. de C.V.", "CTE200101AB1", "MORAL")
        cli_id = erp.registrar_cliente("CLI-01", "Distribuidora MX S.A.", "DMX190505CD2", "MORAL", limite_credito=50000)
        prod_id = erp.registrar_producto("GPU-RTX", "Graphics Card RTX", 12000, 8000, existencia_inicial=10, stock_minimo=5)
        banco_id = erp.registrar_cuenta_bancaria("BANCO-01", "BBVA MX", "MXN", 500000)

        # 1. RF-01 Recepción atómica en USD (RN-04) + Validación de póliza (RN-01, RN-03)
        rec = erp.registrar_recepcion_compra(
            RecepcionCompra(
                folio="REC-DEMO-001",
                proveedor_id=prov_id,
                fecha="2026-11-10",
                moneda="USD",
                usuario="compras_user",
                partidas=[PartidaRecepcion(producto_id=prod_id, cantidad=5, costo_unitario=Decimal("400.00"))],
            )
        )

        # 2. RN-04 Pago en USD con utilidad cambiaria
        pago_fx = erp.tipo_cambio_service.registrar_pago_proveedor_moneda_extranjera(
            cxp_id=rec["cxp_id"],
            cuenta_bancaria_id=banco_id,
            fecha_pago="2026-11-15",
            usuario="tesoreria",
            poliza_validator=erp.validador_polizas,
        )

        # 3. Venta completa con C4.5 (RN-05) + Stock (RN-02) + Póliza (RN-01)
        venta = erp.confirmar_pedido_venta_completo(
            cliente_id=cli_id,
            producto_id=prod_id,
            cantidad=2,
            fecha="2026-11-15",
            usuario="ventas_user",
            es_credito=True,
        )

        # 4. RF-04 Timbrado CFDI idempotente (3 envíos misma clave -> 1 solo UUID)
        llamadas_pac = {"contador": 0}

        def _pac_simulado(_payload: dict[str, Any], _key: str) -> dict[str, Any]:
            llamadas_pac["contador"] += 1
            return {"cfdi_uuid": str(uuid.uuid5(uuid.NAMESPACE_DNS, f"sat-{_key}")), "estatus": "TIMBRADO"}

        r1 = erp.agente_reintentos.Enviar("IDEMP-DEMO-CFDI-1", "SAT_PAC", {"factura_id": venta["factura_id"]}, _pac_simulado)
        r2 = erp.agente_reintentos.Enviar("IDEMP-DEMO-CFDI-1", "SAT_PAC", {"factura_id": venta["factura_id"]}, _pac_simulado)
        r3 = erp.agente_reintentos.Enviar("IDEMP-DEMO-CFDI-1", "SAT_PAC", {"factura_id": venta["factura_id"]}, _pac_simulado)

        # 5. Agente de Reabastecimiento (Holt-Winters)
        sug_compra = erp.agente_reabastecimiento.evaluar_producto(
            producto_id=prod_id,
            sku="GPU-RTX",
            existencia_fisica=13,
            existencia_apartada=5,
            serie_demanda=[4, 6, 5, 8, 5, 7, 6, 9, 6, 8, 7, 10],
            horizonte_periodos=3,
            periodo_estacional=4,
            conn=erp.conn,
        )

        # 6. Agente Conciliador Nocturno (SHA-256)
        conciliacion = erp.agente_conciliador.conciliar_nocturno(erp.conn, "2026-11-30")

        # 7. Verificación de cadena criptográfica de bitácora (RF-03)
        bitacora_integra = erp.bitacora.verificar_cadena_integridad(erp.conn)

        return {
            "recepcion_atomica": rec,
            "pago_fx_banxico": pago_fx,
            "venta_confirmada": {k: v for k, v in venta.items() if k != "evaluacion_credito"},
            "riesgo_credito_c45": venta["evaluacion_credito"]["evaluacion_riesgo"].nivel_riesgo.value,
            "timbrado_idempotente": {
                "llamadas_pac_reales": llamadas_pac["contador"],
                "uuids_iguales": r1.cfdi_uuid == r2.cfdi_uuid == r3.cfdi_uuid,
                "cfdi_uuid": r1.cfdi_uuid,
            },
            "reabastecimiento_holt_winters": {
                "cantidad_sugerida": sug_compra.cantidad_sugerida if sug_compra else 0,
                "pronostico": sug_compra.pronostico_por_periodo if sug_compra else [],
            },
            "conciliacion_nocturna_sha256": {
                "conciliado_global": conciliacion["conciliado_global"],
                "lotes_evaluados": len(conciliacion["lotes"]),
            },
            "bitacora_cadena_sha256_valida": bitacora_integra,
        }
    finally:
        erp.close()


def _main() -> int:
    parser = argparse.ArgumentParser(
        description="Coordinador de Agentes IA para Integridad Transaccional ERP (182078)"
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Ejecuta una demostración end-to-end de todos los módulos y los 8 agentes de IA",
    )
    parser.add_argument(
        "--conciliar-comercial",
        metavar="RUTA_SQLITE",
        help="Ejecuta el Agente Conciliador SHA-256 sobre una base SQLite comercial (`commercial_*`)",
    )
    args = parser.parse_args()

    if args.conciliar_comercial:
        conn = abrir_conexion_sqlite(args.conciliar_comercial, solo_lectura=True)
        try:
            res = AgenteConciliador().conciliar_esquema_comercial_sqlite(conn)
            print(json.dumps(res, indent=2, ensure_ascii=False))
            return 0 if res["integridad_ok"] else 2
        finally:
            conn.close()

    resumen = ejecutar_demostracion_completa()
    print(json.dumps(resumen, indent=2, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
