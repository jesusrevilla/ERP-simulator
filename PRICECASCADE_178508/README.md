
# PRICECASCADE & VALUATION OPTIMIZER

**Autor:** Bryhan Eduardo Guzman Martinez  
**Matrícula:** 178508  
**Proyecto:** ERP Simulator - Item Master

## 1. Descripción

Agente inteligente enfocado en optimizar precios, márgenes de utilidad y descuentos comerciales de los artículos registrados en el Item Master del ERP.

Su finalidad es mantener la rentabilidad mediante modelos matemáticos y validaciones financieras.

## 2. Objetivos

- Analizar costos estándar y costos de valoración.
- Calcular márgenes de rentabilidad.
- Recomendar nuevos precios de lista.
- Optimizar descuentos comerciales.
- Detectar precios inferiores al costo.
- Validar políticas financieras.
- Generar alertas y recomendaciones.

## 3. Arquitectura

El agente está compuesto por dos módulos:

### 3.1 Optimizador de Márgenes y Tarifas

Utiliza Programación Lineal para determinar precios que maximicen la contribución ponderada, respetando el margen mínimo y el límite competitivo.

### 3.2 Validador de Políticas Comerciales

Evalúa los precios y descuentos propuestos para comprobar que cumplan las restricciones financieras y comerciales.

## 4. Algoritmos

### Programación Lineal

Función objetivo:

Maximizar:

Z = SUMA (Demanda_i * (Precio_i - Costo_i))

Restricciones:

- Precio_i >= Costo_i / (1 - MargenMinimo_i)
- Precio_i <= PrecioMaximoMercado_i
- Precio_i >= 0

La implementación utiliza PuLP y CBC cuando están disponibles.

### Enfriamiento Simulado

Explora diferentes combinaciones de descuentos mediante:

- Generación de una solución inicial.
- Modificación aleatoria de descuentos.
- Evaluación de la función objetivo.
- Aceptación de soluciones según temperatura.
- Reducción progresiva de temperatura.
- Conservación de la mejor solución encontrada.

## 5. Métodos de valoración

- STANDARD: costo estándar.
- MOVING_AVERAGE: costo promedio móvil.
- FIFO: utiliza costo estándar como respaldo demostrativo.

Nota: FIFO requiere integrar las capas de inventario para obtener una valoración real.

## 6. Estados del agente

- APROBADO: cumple las restricciones.
- REQUIERE_AUTORIZACION: supera el descuento autorizado.
- RECHAZADO: incumple las restricciones financieras.

## 7. Tecnologías

- Python
- PuLP
- CBC
- Pytest
- PostgreSQL
- Neo4j
- Cypher
- GitHub Actions

## 8. Ejecución

Instalar dependencias:

```bash
python -m pip install -r PRICECASCADE_178508/requirements.txt
```

Ejecutar pruebas:

```bash
python -m pytest PRICECASCADE_178508/tests -v
```

Ejecutar el agente:

```bash
python -m PRICECASCADE_178508.agent
```

## 9. Datos de demostración

El agente utiliza tres artículos de ejemplo:

- CPU-R7
- RAM-DDR5
- SSD-1TB

Los datos son sintéticos y permiten evaluar diferentes escenarios de costos, precios y métodos de valoración.

## 10. Consideraciones

El agente genera recomendaciones y no modifica directamente los precios productivos del ERP.

Las propuestas requieren aprobación humana antes de su aplicación en un entorno real.

La integración con PostgreSQL y Neo4j se contempla como parte de la arquitectura de extensión del proyecto.
