# Modelo de datos (etapa 1)

Base PostgreSQL multiempresa. Sale de la lista de datos del [proceso actual](../procesos/README.md).

```mermaid
erDiagram
    EMPRESA ||--o{ USUARIO : tiene
    EMPRESA ||--o{ PROVEEDOR : tiene
    EMPRESA ||--o{ RUBRO : configura
    EMPRESA ||--o{ CUENTA_BANCARIA : tiene
    PROVEEDOR ||--o{ FACTURA : emite
    RUBRO |o--o{ FACTURA : clasifica
    FACTURA ||--o{ APROBACION : recibe
    USUARIO ||--o{ APROBACION : registra
    CUENTA_BANCARIA ||--o{ PAGO : "sale de"
    PAGO ||--|{ PAGO_APLICACION : "se aplica en"
    FACTURA ||--o{ PAGO_APLICACION : "se cancela con"
    CUENTA_BANCARIA ||--o{ MOVIMIENTO_BANCARIO : registra
    PAGO |o--o| MOVIMIENTO_BANCARIO : "se concilia con"

    EMPRESA {
        bigint id PK
        char cuit UK
        text razon_social
        text condicion_iva
        numeric limite_aprobacion
    }
    USUARIO {
        bigint id PK
        bigint empresa_id FK
        text email
        text rol "carga, aprueba, consulta"
    }
    PROVEEDOR {
        bigint id PK
        bigint empresa_id FK
        char cuit "único por empresa"
        text razon_social
        text estado_arca
    }
    RUBRO {
        bigint id PK
        bigint empresa_id FK
        text nombre
    }
    CUENTA_BANCARIA {
        bigint id PK
        bigint empresa_id FK
        text banco
        char cbu
    }
    FACTURA {
        bigint id PK
        bigint empresa_id FK
        bigint proveedor_id FK
        bigint rubro_id FK
        char tipo
        int punto_venta
        bigint numero
        date fecha_emision
        date fecha_vencimiento
        numeric importe_neto
        numeric importe_iva
        numeric importe_otros
        numeric importe_total
        text estado
    }
    APROBACION {
        bigint id PK
        bigint empresa_id FK
        bigint factura_id FK
        bigint usuario_id FK
        text decision
        timestamptz fecha
    }
    PAGO {
        bigint id PK
        bigint empresa_id FK
        bigint cuenta_bancaria_id FK
        date fecha
        numeric importe
        text medio
    }
    PAGO_APLICACION {
        bigint empresa_id PK
        bigint pago_id PK
        bigint factura_id PK
        numeric importe
    }
    MOVIMIENTO_BANCARIO {
        bigint id PK
        bigint empresa_id FK
        bigint cuenta_bancaria_id FK
        date fecha
        text descripcion
        numeric importe
        bigint pago_id FK "se completa al conciliar"
    }
```

## Decisiones de diseño
| Decisión | Por qué |
|---|---|
| `empresa_id` en todas las tablas y claves foráneas compuestas `(empresa_id, id)` | La base impide que una factura de una empresa apunte a un proveedor o pago de otra. No depende de que el código filtre bien. |
| Proveedor único por `(empresa_id, cuit)` | El mismo proveedor puede atender a dos empresas sin compartir datos. |
| Factura única por `(empresa_id, proveedor_id, tipo, punto_venta, numero)` | Meta "0 facturas duplicadas": la base rechaza la segunda carga. |
| `importe_total = neto + iva + otros` como restricción | Detecta montos mal tipeados al cargar. |
| Pago separado de `pago_aplicacion` | Una transferencia puede cancelar varias facturas y una factura puede pagarse en partes. |
| `movimiento_bancario.pago_id` | Marca qué movimiento del extracto corresponde a qué pago: es el resultado de la conciliación (etapa 2). |
| Rubros y límite de aprobación como datos de la empresa | Las diferencias entre clientes se resuelven con configuración. |
| Gasto = importe neto | Para un responsable inscripto el IVA y las percepciones son crédito fiscal. |
| Montos en `numeric(15,2)` | Nunca `float` para dinero: evita errores de redondeo. |

## Pendiente para etapas siguientes
- Retenciones al pagar (IVA, Ganancias, IIBB): depende del relevamiento.
- Formato de extracto por banco (etapa 2).
- Control de que lo aplicado a una factura no supere su total (trigger o validación en la carga).
- Row Level Security de PostgreSQL para reforzar el aislamiento por empresa.
- La variación mensual de `03_reporte_gastos.sql` usa `lag()`, que compara contra la fila anterior: si un rubro no tuvo gasto un mes, compara contra uno más viejo. Ejercicio: completar los meses faltantes con `generate_series` antes de calcularla.

## Pruebas de integridad
Probado en PostgreSQL 17.12. La base rechaza:

| Caso | Restricción |
|---|---|
| Misma factura cargada dos veces | `uq_factura_comprobante` |
| Total distinto de neto + IVA + otros | `ck_factura_total_suma` |
| Factura de una empresa con proveedor de otra | clave foránea compuesta |
| Pago aplicado a una factura de otra empresa | clave foránea compuesta |
| CUIT con formato inválido | `proveedor_cuit_check` |
| CUIT con dígito verificador incorrecto (etapa 2, `sql/08_validacion_cuit.sql`) | `ck_proveedor_cuit_digito`, `ck_empresa_cuit_digito` |
| Factura rechazada sin motivo | `ck_factura_rechazo_con_motivo` |
| Vencimiento anterior a la emisión | `ck_factura_vencimiento` |

Y acepta el mismo CUIT de proveedor en dos empresas distintas.

## Cómo crear la base
```bash
psql -U postgres -c "CREATE DATABASE cuentas_a_pagar"
psql -U postgres -d cuentas_a_pagar -f sql/01_esquema.sql -f sql/02_datos_prueba.sql -f sql/03_reporte_gastos.sql
```
