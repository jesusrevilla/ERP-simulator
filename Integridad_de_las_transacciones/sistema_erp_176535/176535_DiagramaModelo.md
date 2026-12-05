flowchart TD
    A((Inicio)) --> B[Solicitar fabricación de Gaming PC]
    B --> C[Consultar componentes del producto]
    C --> D[Consultar inventario]
    D --> E[Ejecutar cálculo MRP]
    E --> F{¿Materiales suficientes?}
    F -->|No| G[Registrar faltantes de materiales]
    G --> H[Rechazar orden de producción]
    F -->|Sí| I[Iniciar transacción]
    I --> J[Registrar orden de producción]
    J --> K[Actualizar inventario]
    K --> L[Validar integridad de los datos]
    L --> M{¿Transacción válida?}
    M -->|Sí| N[Confirmar transacción COMMIT]
    M -->|No| O[Revertir transacción ROLLBACK]
    O --> P[Registrar error]
    N --> Q[Confirmar orden de producción]
    Q --> R((Fin exitoso))
    P --> S((Fin rechazado))
    H --> S

    style A fill:#dcfce7,stroke:#16a34a,color:#14532d
    style R fill:#dcfce7,stroke:#16a34a,color:#14532d
    style S fill:#fee2e2,stroke:#dc2626,color:#7f1d1d
    style F fill:#fef3c7,stroke:#d97706,color:#78350f
    style M fill:#fef3c7,stroke:#d97706,color:#78350f
    style N fill:#dcfce7,stroke:#16a34a,color:#14532d
    style O fill:#fee2e2,stroke:#dc2626,color:#7f1d1d
