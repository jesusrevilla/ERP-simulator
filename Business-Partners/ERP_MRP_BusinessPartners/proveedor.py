import math
from datetime import timedelta


class Proveedor:

    def __init__(
        self,
        codigo,
        nombre,
        activo,
        bloqueado,
        lead_time,
        moq,
        multiplo_lote,
        precio_unitario,
        preferente=False,
        acuerdo_marco=None
    ):
        self.codigo = codigo                    # CardCode del socio (V)
        self.nombre = nombre
        self.activo = activo
        self.bloqueado = bloqueado
        self.lead_time = lead_time              # LeadTimeDays
        self.moq = moq                          # MOQ
        self.multiplo_lote = multiplo_lote      # OrderMultiple
        self.precio_unitario = precio_unitario
        self.preferente = preferente            # PreferredVendorFlag
        self.acuerdo_marco = acuerdo_marco      # agreement_ref

    def es_valido_mrp(self):
        """
        Valida si el socio de negocio puede
        recibir órdenes de compra del MRP.
        """
        return self.activo and not self.bloqueado

    def cantidad_a_ordenar(self, necesidad_neta):
        """
        Lot sizing del proveedor:
        1. Si no hay necesidad, no se ordena.
        2. Se respeta la cantidad mínima (MOQ).
        3. Se redondea hacia arriba al múltiplo de lote.
        """
        if necesidad_neta <= 0:
            return 0

        cantidad = max(necesidad_neta, self.moq)

        if self.multiplo_lote > 1:
            cantidad = math.ceil(cantidad / self.multiplo_lote) * self.multiplo_lote

        return cantidad

    def fecha_pedido(self, fecha_requerida):
        """
        Lead time offsetting:
        fecha en que hay que liberar el pedido
        para que llegue en la fecha requerida.
        """
        return fecha_requerida - timedelta(days=self.lead_time)

    def costo(self, cantidad):
        return cantidad * self.precio_unitario

    def mostrar(self):

        print("\n===== PROVEEDOR =====")
        print(f"Código: {self.codigo}")
        print(f"Nombre: {self.nombre}")
        print(f"Activo: {self.activo}")
        print(f"Bloqueado: {self.bloqueado}")
        print(f"Preferente: {self.preferente}")
        print(f"Lead Time: {self.lead_time} días")
        print(f"MOQ: {self.moq}")
        print(f"Múltiplo de lote: {self.multiplo_lote}")
        print(f"Precio unitario: ${self.precio_unitario:,.2f}")
        print(f"Acuerdo marco: {self.acuerdo_marco or 'Sin acuerdo'}")

    def generar_resumen(self):

        estado = "Válido para MRP"

        if not self.es_valido_mrp():
            estado = "Excluido del MRP"

        return {
            "Codigo": self.codigo,
            "Nombre": self.nombre,
            "Preferente": self.preferente,
            "LeadTime": self.lead_time,
            "MOQ": self.moq,
            "Estado": estado
        }


def elegir_proveedor(proveedores):
    """
    Asignación de proveedor para el MRP:
    1. Se descartan los inactivos o bloqueados.
    2. Gana el preferente.
    3. Si no hay preferente (o hay varios), gana el de menor lead time.
    Regresa None si ningún proveedor es válido.
    """
    validos = [p for p in proveedores if p.es_valido_mrp()]

    if not validos:
        return None

    return min(validos, key=lambda p: (not p.preferente, p.lead_time))
