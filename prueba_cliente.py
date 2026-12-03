from cliente import Cliente

cliente1 = Cliente(
    "C001",
    "Bosch",
    True,
    False,
    500,
    200
)

cliente1.mostrar()

print("\n¿Válido para MRP?")
print(cliente1.es_valido_mrp())

print("\nResumen:")
print(cliente1.generar_resumen())