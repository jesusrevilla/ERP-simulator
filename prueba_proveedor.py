from proveedor import Proveedor, elegir_proveedor

# Proveedores de componentes para la Gaming PC de TechAssembly
proveedor1 = Proveedor("V001", "Kingston México", True, False, 7, 100, 50, 1450.00, True, "AM-2026-01")
proveedor2 = Proveedor("V002", "ADATA Distribución", True, False, 4, 50, 10, 1390.00)
proveedor3 = Proveedor("V003", "Memorias del Bajío", True, True, 2, 10, 1, 1300.00)

proveedor1.mostrar()

print("\n¿Válido para MRP?")
print(proveedor1.es_valido_mrp())

print("\nCantidad a ordenar por necesidad neta:")
for necesidad in [0, 40, 130, 500]:
    print(f"  Necesidad {necesidad} -> ordenar {proveedor1.cantidad_a_ordenar(necesidad)}")

print("\nProveedor asignado para RAM 16GB DDR5:")
elegido = elegir_proveedor([proveedor1, proveedor2, proveedor3])
print(f"  {elegido.codigo} - {elegido.nombre}")

print("\nResumen:")
print(proveedor1.generar_resumen())
