# Diagramas de flujos para ingeniería

Este documento describe los flujos principales tal como están implementados. Los diagramas son Mermaid para que el equipo pueda revisarlos y modificarlos en GitHub junto al código. No representan microservicios desplegados: la aplicación sigue siendo un monolito modular, aunque algunos workers y schedulers se ejecutan como procesos separados. Ver [límites de features](FEATURE_BOUNDARIES.md) y [arquitectura y resiliencia](ARQUITECTURA_Y_RESILIENCIA.md).

## Alcance y mantenimiento

- **Fuente de verdad:** estos diagramas y las reglas descritas en el código enlazado; actualizar ambos cuando cambie un flujo.
- **Privacidad:** no incluir nombres, identificadores ni datos clínicos reales en diagramas, capturas o ejemplos.
- **Archify:** es útil para generar vistas HTML interactivas y explorar dependencias con referencias al código. Se recomienda como complemento para ingeniería, no como dependencia de ejecución de Klinetrix. Mantener Mermaid en este documento como versión revisable en Git; publicar una exportación interactiva solo cuando se haya validado contra el código.
- La Skill de Archify no está disponible en este entorno de trabajo, por lo que aquí se entregan las fuentes Mermaid, no una exportación HTML de Archify. Proyecto: [tt-a1i/archify](https://github.com/tt-a1i/archify).

## 1. Identidad, backoffice y límites de clínica

El superadmin opera la plataforma desde el backoffice. Los demás miembros seleccionan una membresía activa; cada petición autenticada vuelve a validar los permisos y el tenant en el backend.

```mermaid
flowchart TD
    U[Usuario] --> L[Autenticarse]
    L --> S{¿Superadmin?}
    S -->|Sí| BO[Backoffice de plataforma<br/>clínicas, planes, add-ons, soporte y billing SaaS]
    S -->|No| M[Resolver membresías activas]
    M --> N{¿Una clínica o varias?}
    N -->|Una| C[Seleccionar su membresía activa]
    N -->|Varias| PICK[Elegir clínica en el selector]
    PICK --> V{¿Membresía pertenece al usuario<br/>y sigue activa?}
    V -->|No| DENY[Denegar el cambio de contexto]
    V -->|Sí| C
    C --> TOK[Sesión ligada a membership_id y clinic_id<br/>reservar puesto según el límite contratado]
    TOK --> R[Petición a la API]
    R --> P[Validar membresía, permiso y tenant]
    P --> D{¿Permiso para la acción?}
    D -->|No| DENY
    D -->|Sí| Q[Consultar o modificar datos<br/>de esa clínica únicamente]
    P -.->|Recepción: agenda, pacientes y billing autorizado| RC[Operaciones de recepción]
    P -.->|Profesional: agenda y acceso clínico autorizado| DR[Atención profesional]
```

**Límites importantes:** el selector no constituye autorización por sí solo; el backend vuelve a comprobar la membresía. Una cuenta puede pertenecer a varias clínicas sin compartir sus datos clínicos. Recepción no obtiene acceso a la historia clínica por tener acceso a pacientes o facturación.

## 2. Reserva, agenda y atención clínica

La reserva pública y la creación interna de una cita tienen estados iniciales distintos. La reserva pública requiere el add-on de reserva online y consentimiento; la cita creada por personal autorizado se confirma directamente.

```mermaid
flowchart TD
    subgraph PUBLICA[Reserva pública de paciente]
        PAT[Paciente] --> INFO[Consultar clínica, profesionales y disponibilidad]
        INFO --> ADDON{¿Add-on online_booking activo?}
        ADDON -->|No| STOP[Reserva no disponible]
        ADDON -->|Sí| CONS{¿Aceptó tratamiento de datos?}
        CONS -->|No| STOP
        CONS -->|Sí| FREE[Comprobar hueco y límites de solicitudes]
        FREE --> CREATE[Crear paciente si hace falta<br/>y cita PENDING]
        CREATE --> OUT1[Guardar evento BookingVerificationRequested<br/>en Outbox dentro de la transacción]
        OUT1 --> MAIL[Notificaciones envía enlace de verificación]
        MAIL --> CLICK[Paciente confirma con enlace temporal]
        CLICK --> VALID{¿Token válido y reserva no caducada?}
        VALID -->|No| STOP
        VALID -->|Sí| CONF[Marcar cita CONFIRMED]
        CONF --> OUT2[Outbox: confirmar al paciente<br/>y notificar al profesional]
        CREATE -.->|Pendiente sin confirmar al vencer| EXP[Cancelar y liberar el hueco]
    end

    subgraph INTERNA[Agenda de la clínica]
        REC[Recepción o usuario con permiso] --> CREATE2[Crear cita con paciente y profesional<br/>dentro de su clínica]
        CREATE2 --> CONF2[Guardar cita CONFIRMED]
        CONF2 --> AGENDA[Visible en la agenda autorizada]
    end

    CONF --> AGENDA
    CONF2 --> DOC[Profesional consulta agenda y resumen del paciente]
    AGENDA --> DOC
    DOC --> CHECK[Validar permiso clínico<br/>y pertenencia al mismo tenant]
    CHECK --> CONSENT{¿Consentimiento activo<br/>de tratamiento de datos?}
    CONSENT -->|No| BLOCK[No crear nota; solicitar consentimiento]
    CONSENT -->|Sí| NOTE[Crear nota clínica inmutable<br/>y registrar acceso/auditoría]
    NOTE --> PORTAL{¿Portal del paciente activo?}
    PORTAL -->|Sí| PORTALVIEW[Paciente consulta solo sus datos<br/>mediante el portal autorizado]
    PORTAL -->|No| END[Continuar gestión clínica interna]
```

La ruta interna de creación no usa el paso de confirmación por correo de la reserva pública. El portal del paciente es un flujo separado y requiere su add-on. La historia clínica no se puede crear sin consentimiento activo; las correcciones se añaden como notas enlazadas, no sobrescribiendo la nota original.

## 3. Entrega durable de notificaciones

Las notificaciones de flujos clínicos y SaaS no dependen de que el proveedor de email/WhatsApp responda dentro de la petición web.

```mermaid
flowchart LR
    API[Productor de dominio<br/>cita, recordatorio u operación SaaS] --> TX[Una transacción PostgreSQL]
    TX --> DATA[(Datos de negocio)]
    TX --> OB[(Outbox event)]
    OB --> RELAY[outbox-relay<br/>publisher confirms]
    RELAY --> MQ[(RabbitMQ privado)]
    MQ --> WORKER[notifications-worker<br/>validar contrato y deduplicar]
    WORKER --> DELIVERY[(Estado de entrega cifrado)]
    WORKER --> PROVIDER[Adaptador de email o WhatsApp]
    PROVIDER --> RESULT[Resultado de entrega]
    RESULT --> MQ
    MQ --> CONSUMER[Consumidor de resultados]
    CONSUMER --> OWNER[Actualizar estado/uso<br/>en el contexto propietario]
```

RabbitMQ transporta eventos durables; Redis se reserva para estado auxiliar, no para sustituir el Outbox. Los workers procesan payloads mínimos y no consultan directamente modelos de pacientes o citas.

## 4. Facturación y cobros de la clínica

Las facturas de paciente/aseguradora y los pagos a Klinetrix son procesos diferentes. En facturación de clínica, la aplicación registra las cantidades y cobros reales; no representa que Klinetrix liquide automáticamente el dinero de los pacientes.

```mermaid
flowchart TD
    CITA[Consulta de la clínica] --> INVOICE[Usuario con billing.manage<br/>factura la consulta]
    INVOICE --> PACKAGE{¿Consulta cubierta por bono?}
    PACKAGE -->|Sí| USE[Consumir sesión del bono<br/>y registrar el valor para liquidación]
    PACKAGE -->|No| POLICY{¿Póliza activa vinculada<br/>a una aseguradora?}
    POLICY -->|No| PATINV[Crear factura del paciente]
    POLICY -->|Sí| SPLIT[Calcular copago/paciente<br/>y cobertura/aseguradora]
    SPLIT --> PATPART[Emitir factura del paciente<br/>si hay copago]
    SPLIT --> INSINV[Emitir factura de aseguradora<br/>si hay cobertura]
    PATINV --> PAY[Registrar cobro en clínica<br/>método y referencia]
    PATPART --> PAY
    PAY --> SYNC[Marcar factura pagada<br/>y sincronizar Payment de la consulta]
    INSINV --> INSREAL[Registrar el cobro real recibido<br/>desde Cobros de aseguradoras]
    INSREAL --> BAL[Actualizar importe cobrado<br/>y saldo pendiente de la factura]
    SYNC --> SUMMARY[Resumen de facturación<br/>y liquidaciones del profesional]
    BAL --> SUMMARY

    CITA -.->|Cobro externo opcional; PAYMENTS_ENABLED=1| STRIPE[Checkout/Payment Link de consulta]
    STRIPE --> WEBHOOK[Webhook de pagos paciente-clínica<br/>verifica firma y actualiza Payment]
```

**Notas de operación:** `PAYMENTS_ENABLED=0` es el valor indicado para la beta pública; el flujo Stripe de pagos paciente→clínica está desactivado salvo habilitación explícita. Las facturas a aseguradoras se concilian registrando el ingreso real contra la factura pendiente; no se consideran pagadas por el mero hecho de emitirlas. Las facturas de clínica admiten verificación de cadena de integridad.

## 5. Suscripción y facturación SaaS del backoffice

Este flujo representa el cobro de la plataforma a cada clínica. La API y el scheduler comparten el servicio de billing; las facturas, reintentos y cambios de acceso se mantienen en el dominio SaaS.

```mermaid
flowchart TD
    SIGNUP[Alta autoservicio] --> TRIAL[Crear clínica en plan Professional<br/>trial de 14 días sin tarjeta obligatoria]
    TRIAL --> EXPIRE[Finaliza el trial]
    EXPIRE --> CARD{¿Hay método de pago?}
    CARD -->|Sí| ACTIVE[Activar clínica]
    CARD -->|No| GRACE[Ventana de gracia de 7 días]
    GRACE --> ADDED{¿Se añade tarjeta?}
    ADDED -->|Sí| ACTIVE
    ADDED -->|No| SUSPEND[Suspender clínica]

    ACTIVE --> SCHED[Scheduler o ejecución manual<br/>run_billing(mes)]
    SCHED --> CALC[Calcular plan, add-ons<br/>y cargos aplicables]
    CALC --> BILL[Crear y registrar factura mensual<br/>de forma idempotente]
    BILL --> CHARGE[Intentar cobro con la tarjeta guardada]
    CHARGE --> OK{¿Cobro aceptado?}
    OK -->|Sí| PAID[Marcar factura pagada<br/>y limpiar deuda resuelta]
    OK -->|No| ATTEMPT[Registrar intento y error]
    ATTEMPT --> RETRY{¿Quedan intentos<br/>y se abrió la ventana de reintento?}
    RETRY -->|Sí| CHARGE
    RETRY -->|No| LOST[Marcar deuda perdida<br/>y aplicar 48 h de solo lectura]
    LOST --> ACCESS[Aplicar política de acceso<br/>y suspensión si corresponde]
    STRIPE[Webhook Stripe SaaS] --> VERIFY[Verificar firma e idempotencia]
    VERIFY --> EVENT{Tipo de evento}
    EVENT -->|Pago confirmado| UPDATEOK[Actualizar factura local<br/>y restaurar acceso si no queda deuda]
    UPDATEOK --> PAID
    EVENT -->|Pago fallido| UPDATEFAIL[Registrar el error del proveedor<br/>y dejar los reintentos al scheduler]
    UPDATEFAIL -.-> RETRY
    EVENT -->|Checkout completado| SAVED[Confirmar método de pago guardado]
    SAVED --> CARD
```

El webhook Stripe es una entrada de eventos, no una segunda fuente para reintentar pagos: la política local del scheduler sigue siendo autoritativa. Las acciones de superadmin sobre clínicas, planes, facturas, add-ons y soporte pertenecen al backoffice; no dan acceso por defecto a las historias clínicas.

## Código y documentación de referencia

- Identidad y membresías: [`AUTHENTICATION.md`](AUTHENTICATION.md), [`MULTI_CLINIC_MEMBERSHIPS.md`](MULTI_CLINIC_MEMBERSHIPS.md), `backend/app/features/identity/`.
- Alta de clínica y trial: `backend/app/api/signup.py`, `backend/app/services/saas_billing.py`.
- Reservas, agenda e historia clínica: `backend/app/api/consultations.py`, `backend/app/api/agenda.py`, `backend/app/api/doctor.py`.
- Portal y límites de add-ons: `backend/app/api/portal.py`, `backend/app/core/permissions.py`, [`ADDONS_CATALOG.md`](ADDONS_CATALOG.md).
- Notificaciones: `backend/app/messaging/`, `backend/app/features/notifications/`, [`FEATURE_BOUNDARIES.md`](FEATURE_BOUNDARIES.md).
- Facturación de clínica: `backend/app/api/clinic.py`, `backend/app/api/payments.py`, `backend/app/features/clinic_operations/api/financial.py`.
- Facturación SaaS de plataforma: `backend/app/api/billing.py`, `backend/app/api/webhooks.py`, `backend/app/services/saas_billing.py`.