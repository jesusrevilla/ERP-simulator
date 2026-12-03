from datetime import date

from cliente import Cliente
from proveedor import Proveedor, elegir_proveedor
from orden_compra import OrdenCompra, agrupar_por_proveedor

cliente1 = Cliente("C001", "Bosch", True, False, 500, 200)

proveedores_ram = [
    Proveedor("V001", "Kingston México", True, False, 7, 100, 50, 1450.00, True, "AM-2026-01"),
    Proveedor("V002", "ADATA Distribución", True, False, 4, 50, 10, 1390.00),
]

# Demanda del cliente menos el inventario disponible = necesidad neta
inventario = 120
necesidad_neta = cliente1.demanda_bruta() - inventario

proveedor = elegir_proveedor(proveedores_ram)

orden1 = OrdenCompra.desde_necesidad(
    "OC-0001",
    proveedor,
    "RAM 16GB DDR5",
    necesidad_neta,
    date(2026, 12, 15)
)

orden1.mostrar()

print("\nFlujo de estados:")
orden1.liberar()
print(f"  {orden1.estado}")
orden1.recibir()
print(f"  {orden1.estado}")

print("\nResumen:")
print(orden1.generar_resumen())

print("\nAgrupadas por proveedor:")
orden2 = OrdenCompra("OC-0002", proveedores_ram[1], "SSD 1TB NVMe", 60, date(2026, 12, 20))
for codigo, ordenes in agrupar_por_proveedor([orden1, orden2]).items():
    print(f"  {codigo}: {[o.numero for o in ordenes]}")

print("\nProveedor bloqueado:")
bloqueado = Proveedor("V003", "Memorias del Bajío", True, True, 2, 10, 1, 1300.00)
try:
    OrdenCompra("OC-0003", bloqueado, "RAM 16GB DDR5", 100, date(2026, 12, 15))
except ValueError as e:
    print(f"  Error: {e}")
