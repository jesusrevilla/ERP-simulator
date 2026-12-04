class Supplier:
    def __init__(self, name, lead_time, moq, preferred, active):
        self.name = name
        self.lead_time = lead_time
        self.moq = moq
        self.preferred = preferred
        self.active = active


def recommend_supplier(suppliers):
    """
    Selecciona el mejor proveedor considerando:
    1. Que esté activo.
    2. Que sea proveedor preferente.
    3. Menor Lead Time.
    4. Menor MOQ.
    """

    activos = [s for s in suppliers if s.active]

    if not activos:
        return None

    return sorted(
        activos,
        key=lambda s: (
            not s.preferred,
            s.lead_time,
            s.moq
        )
    )[0]


# Datos de ejemplo
supplier1 = Supplier(
    "Proveedor A",
    lead_time=10,
    moq=100,
    preferred=False,
    active=True
)

supplier2 = Supplier(
    "Proveedor B",
    lead_time=5,
    moq=50,
    preferred=True,
    active=True
)

supplier3 = Supplier(
    "Proveedor C",
    lead_time=3,
    moq=20,
    preferred=False,
    active=False
)


# Ejecutar agente
proveedor_recomendado = recommend_supplier(
    [supplier1, supplier2, supplier3]
)


# Resultado
if proveedor_recomendado:
    print("Proveedor recomendado:", proveedor_recomendado.name)
    print("Lead Time:", proveedor_recomendado.lead_time)
    print("MOQ:", proveedor_recomendado.moq)
    print("Proveedor Preferente:", proveedor_recomendado.preferred)
else:
    print("No existen proveedores activos.")
