# Diagrama BPMN — Ciclo Demanda, Abastecimiento (OC) y Producción (OP)

Modelado interdepartamental con carriles (*Swimlanes*) que muestra la interacción entre **Planeación y Producción**, el **Sistema MRP** y el **Departamento de Compras**.

```mermaid
flowchart TD
    subgraph Produccion [Planeación y Producción]
        E_Inicio((Inicio: Ingreso de Demanda o Pronóstico))
        T_AprobarProd[Revisar y Aprobar Órdenes de Producción]
        E_Fin((Fin: Órdenes Liberadas para Ejecución))
    end

    subgraph Sistema [Sistema MRP - TechAssembly]
        T_Consumo[Ejecutar Consumo de Pronóstico - Forecast Consumption]
        T_Explosion[Ejecutar Explosión de Lista de Materiales - BOM]
        T_Calculo[Evaluar Inventario Disponible y Requerimientos Netos]
        G_Materiales{¿Disponible menor al Punto de Reorden?}
        T_GenCompra[Generar Propuestas de Órdenes de Compra]
        T_GenProd[Generar Propuestas de Órdenes de Producción]
    end

    subgraph Compras [Departamento de Compras]
        T_AprobarCompra[Revisar y Autorizar Órdenes de Compra]
    end

    E_Inicio --> T_Consumo
    T_Consumo --> T_Explosion
    T_Explosion --> T_Calculo
    T_Calculo --> G_Materiales

    G_Materiales -- Sí --> T_GenCompra
    G_Materiales -- No --> T_GenProd

    T_GenCompra --> T_AprobarCompra
    T_AprobarCompra --> T_GenProd
    T_GenProd --> T_AprobarProd
    T_AprobarProd --> E_Fin

    classDef eventoInicio fill:#d4edda,stroke:#28a745,stroke-width:2px;
    classDef eventoFin fill:#f8d7da,stroke:#dc3545,stroke-width:3px;
    classDef compuerta fill:#fff3cd,stroke:#ffc107,stroke-width:2px,shape:diamond;
    classDef tarea fill:#e2e3e5,stroke:#6c757d,stroke-width:1px,rx:5px,ry:5px;

    class E_Inicio eventoInicio;
    class E_Fin eventoFin;
    class G_Materiales compuerta;
    class T_Consumo,T_AprobarProd,T_Explosion,T_Calculo,T_GenCompra,T_GenProd,T_AprobarCompra tarea;
