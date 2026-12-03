from datetime import date


class OrdenCompra:

    ESTADOS = ["Planeada", "Liberada", "Recibida", "Cancelada"]

    def __init__(
        self,
        numero,
        proveedor,
        material,
        cantidad,
        fecha_requerida
    ):
        if not proveedor.es_valido_mrp():
            raise ValueError(
                f"El proveedor {proveedor.codigo} está inactivo o bloqueado"
            )

        if cantidad <= 0:
            raise ValueError("La cantidad debe ser mayor a 0")

        self.numero = numero
        self.proveedor = proveedor
        self.material = material
        self.cantidad = cantidad
        self.fecha_requerida = fecha_requerida
        self.fecha_pedido = proveedor.fecha_pedido(fecha_requerida)
        self.estado = "Planeada"

        # Condiciones heredadas del proveedor al crear la orden.
        # Se copian para que un cambio de precio posterior
        # no altere órdenes que ya existen.
        self.precio_unitario = proveedor.precio_unitario
        self.acuerdo_marco = proveedor.acuerdo_marco

    @classmethod
    def desde_necesidad(cls, numero, proveedor, material, necesidad_neta, fecha_requerida):
        """
        Convierte la necesidad neta del MRP en una orden,
        aplicando MOQ y múltiplo de lote del proveedor.
        Regresa None si no hay nada que comprar.
        """
        cantidad = proveedor.cantidad_a_ordenar(necesidad_neta)

        if cantidad == 0:
            return None

        return cls(numero, proveedor, material, cantidad, fecha_requerida)

    def total(self):
        return self.cantidad * self.precio_unitario

    def esta_atrasada(self, hoy=None):
        """
        Una orden planeada está atrasada si su fecha
        de pedido ya pasó y todavía no se libera.
        """
        hoy = hoy or date.today()
        return self.estado == "Planeada" and self.fecha_pedido < hoy

    def _cambiar_estado(self, nuevo, permitidos):
        if self.estado not in permitidos:
            raise ValueError(
                f"No se puede pasar de '{self.estado}' a '{nuevo}'"
            )
        self.estado = nuevo

    def liberar(self):
        # El bloqueo se revisa otra vez: el proveedor pudo
        # bloquearse después de que se planeó la orden.
        if not self.proveedor.es_valido_mrp():
            raise ValueError(
                f"El proveedor {self.proveedor.codigo} está inactivo o bloqueado"
            )
        self._cambiar_estado("Liberada", ["Planeada"])

    def recibir(self):
        self._cambiar_estado("Recibida", ["Liberada"])

    def cancelar(self):
        self._cambiar_estado("Cancelada", ["Planeada", "Liberada"])

    def mostrar(self):

        print("\n===== ORDEN DE COMPRA =====")
        print(f"Número: {self.numero}")
        print(f"Proveedor: {self.proveedor.codigo} - {self.proveedor.nombre}")
        print(f"Material: {self.material}")
        print(f"Cantidad: {self.cantidad}")
        print(f"Fecha de pedido: {self.fecha_pedido}")
        print(f"Fecha requerida: {self.fecha_requerida}")
        print(f"Acuerdo marco: {self.acuerdo_marco or 'Sin acuerdo'}")
        print(f"Estado: {self.estado}")
        print(f"Total: ${self.total():,.2f}")

    def generar_resumen(self):

        return {
            "Numero": self.numero,
            "Proveedor": self.proveedor.codigo,
            "Material": self.material,
            "Cantidad": self.cantidad,
            "FechaPedido": str(self.fecha_pedido),
            "FechaRequerida": str(self.fecha_requerida),
            "AcuerdoMarco": self.acuerdo_marco,
            "Total": self.total(),
            "Estado": self.estado
        }


def agrupar_por_proveedor(ordenes):
    """
    Agrupa las órdenes por código de proveedor,
    como pide el flujo antes de la revisión del planificador.
    """
    grupos = {}

    for orden in ordenes:
        grupos.setdefault(orden.proveedor.codigo, []).append(orden)

    return grupos
