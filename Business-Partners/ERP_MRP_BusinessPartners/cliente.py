class Cliente:

    def __init__(
        self,
        codigo,
        nombre,
        activo,
        bloqueado,
        sales_orders,
        forecast
    ):
        self.codigo = codigo
        self.nombre = nombre
        self.activo = activo
        self.bloqueado = bloqueado
        self.sales_orders = sales_orders
        self.forecast = forecast

    def es_valido_mrp(self):
        """
        Valida si el socio de negocio puede
        participar en el proceso MRP.
        """
        return self.activo and not self.bloqueado

    def demanda_bruta(self):
        """
        Consolidación de demanda:
        Sales Orders + Forecast
        """
        return self.sales_orders + self.forecast

    def mostrar(self):

        print("\n===== CLIENTE =====")
        print(f"Código: {self.codigo}")
        print(f"Nombre: {self.nombre}")
        print(f"Activo: {self.activo}")
        print(f"Bloqueado: {self.bloqueado}")
        print(f"Sales Orders: {self.sales_orders}")
        print(f"Forecast: {self.forecast}")
        print(f"Demanda Bruta: {self.demanda_bruta()}")

    def generar_resumen(self):

        estado = "Válido para MRP"

        if not self.es_valido_mrp():
            estado = "Excluido del MRP"

        return {
            "Codigo": self.codigo,
            "Nombre": self.nombre,
            "Demanda": self.demanda_bruta(),
            "Estado": estado
        }
