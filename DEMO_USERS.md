# Usuarios de Demo

Todos los usuarios usan la contraseña **`Demo123!`**. Se entra por `/login`: el sistema redirige según el rol y
**el menú lateral se construye con los permisos del rol** (todas las pantallas comparten el mismo layout).

## Plataforma (nosotros)

| Email | Rol | Home | Qué ve |
|-------|-----|------|--------|
| `agustinjf87@gmail.com` | **superadmin** | `/superadmin` | Resumen y MRR por clínica, Facturación a clínicas, Catálogo de add-ons, Emulación. Activa add-ons y planes por clínica en `/superadmin/clinics/{id}`. |

## Demo Clínica — Administración

| Email | Rol | Home | Qué ve |
|-------|-----|------|--------|
| `owner.demo@telemed.es` | **owner** | `/admin` | Todo: agenda, pacientes, historial, equipo, datos de clínica, suscripción, auditoría, monitorización, perfiles por especialidad |
| `admin.demo@telemed.es` | **medical_admin** | `/admin` | Agenda, pacientes, historial, equipo, auditoría, monitorización, aseguradoras/tarifas |
| `recepcion.demo@telemed.es` | **reception** | `/admin` | Agenda de la clínica y pacientes |

Rol **administration** (no sembrado): facturación, cobros, aseguradoras, tarifas y liquidaciones; sin acceso clínico.

## Demo Clínica — Especialistas

Cada especialista ve un **formulario de nota clínica adaptado a su especialidad** (configurable por el owner en `/admin/specialty-profiles`). Si no hay perfil configurado, se usa el layout por defecto.

| Email | Rol | Especialidad | Home |
|-------|-----|-------------|------|
| `beatrizjc87@gmail.com` | **specialist** | Medicina de familia | `/doctor` |
| `carlos.demo@telemed.es` | **specialist** | Medicina de familia | `/doctor` |
| `pediatria1.demo@telemed.es` | **specialist** | Pediatría | `/doctor` |
| `pediatria2.demo@telemed.es` | **specialist** | Pediatría | `/doctor` |
| `gine1.demo@telemed.es` | **specialist** | Ginecología | `/doctor` |
| `logo1.demo@telemed.es` | **specialist** | Logopedia | `/doctor` |
| `logo2.demo@telemed.es` | **specialist** | Logopedia | `/doctor` |
| `logo3.demo@telemed.es` | **specialist** | Logopedia | `/doctor` |
| `cardio1.demo@telemed.es` | **specialist** | Cardiología | `/doctor` |
| `uro1.demo@telemed.es` | **specialist** | Urología | `/doctor` |
| `derma1.demo@telemed.es` | **specialist** | Dermatología | `/doctor` |
| `trauma1.demo@telemed.es` | **specialist** | Traumatología | `/doctor` |
| `psico1.demo@telemed.es` | **specialist** | Psicología | `/doctor` |

### Qué ve un especialista

- **Mi agenda** (`/doctor/agenda`) — Solo sus citas (no las de otros médicos)
- **Pacientes** (`/doctor/patients`) — Buscar y abrir ficha de pacientes
- **Plantillas clínicas** (`/doctor/templates`) — Crear, editar y aplicar plantillas
- **Ficha del paciente** (`/doctor/patients/{id}`) — Resumen adaptado a su especialidad + crear notas clínicas con los campos de su perfil

### Perfiles por especialidad

El owner puede personalizar la ficha del paciente para cada especialidad desde `/admin/specialty-profiles`:

- **Resumen**: qué secciones mostrar (alertas, antecedentes, alergias, medicación, signos vitales)
- **Formulario de nota clínica**: qué campos incluir, su orden, etiquetas y si son obligatorios

Si no hay perfil configurado para una especialidad, se usa el layout por defecto con:
- Resumen: alertas, antecedentes clínicos, alergias, medicación actual
- Nota clínica: motivo de consulta, signos vitales, antecedentes, valoración, plan, alergias, medicación

## Matriz de permisos

Definida en `backend/app/core/permissions.py` (única fuente de verdad; `/auth/me` la devuelve al frontend).

| Permiso | owner | medical_admin | administration | reception | specialist |
|---|:-:|:-:|:-:|:-:|:-:|
| patients.read / write | ✓ | ✓ | ✓ | ✓ | read |
| clinical.read / write (historia clínica) | ✓ | ✓ | – | – | ✓ |
| consultations.manage (agenda de la clínica) | ✓ | ✓ | ✓ | ✓ | – |
| consultations.own (su agenda) | ✓ | ✓ | – | – | ✓ |
| billing.view / manage *(add-on, desactivado)* | ✓ | view | ✓ | – | – |
| settlements.view (liquidación a médicos) | ✓ | – | ✓ | – | – |
| insurance.manage / services.manage | ✓ | ✓ | ✓ | – | – |
| staff.manage | ✓ | ✓ | – | – | – |
| settings.manage (configuración, perfiles especialidad) | ✓ | ✓ | – | – | – |
| subscription.view (ver plan/suscripción) | ✓ | – | – | – | – |
| audit.view / monitoring.view | ✓ | ✓ | – | – | – |

Aislamiento: toda consulta se filtra por `clinic_id` del usuario; acceder por id al dato de otra clínica devuelve 404.

## Precios de la suscripción (qué se cobra a la clínica)

* **Pacientes y consultas ilimitados** en todos los planes: no hay límites ni cargos por consulta.
* **Licencia de facultativo** (usuarios con acceso a historia clínica: especialistas, admin médico, cualquier profesional marcado): plan base incluye *N* (`doctors_limit`); cada uno extra se cobra (`excess_doctor_price`).
* **Usuarios administrativos** (recepción, administración, propietarios adicionales): **el propietario + 2 administrativos son gratis**; el resto, `excess_user_price`/mes.
* **Add-ons** con 4 modelos de precio: fijo por clínica · por usuario administrativo · por unidad/licencia (p. ej. tabletas de firma) · **por consumo** (precio mensual con bono incluido + exceso: WhatsApp 300 mensajes y vídeo 600 minutos de serie).
* El consumo se mide solo (mensajes enviados, minutos de videoconsulta) y aparece en la factura como línea de exceso.

## Agenda

`/admin/agenda` (recepción/administración: todos los médicos, filtro por médico) y `/doctor/agenda` (solo la suya): semana completa o día, horas en vertical,
clic en un hueco = nueva cita, arrastrar = mover, avisos de solape (409), línea de "ahora", color por médico. Horas y tamaño de hueco se configuran en
*Datos de la clínica*. Cobro siempre en la clínica (efectivo o tarjeta) desde la propia cita ("Facturar").

## Add-ons (solo para las clínicas que indiquemos)

1. `/superadmin/addons` → catálogo (código, precio, fijo por clínica o por usuario). Para vender uno nuevo basta una fila nueva.
2. `/superadmin/clinics/{id}` → interruptor por clínica (+ precio pactado opcional).
3. Código gated con `require_addon("codigo")` (backend) y `addon` en `lib/nav.ts` (menú). Sin el add-on: API 402 y sin menú.
4. Catálogo sembrado (`main.py → ADDON_CATALOG`; los marcados *próximamente* se pueden activar y facturar igual):

| Código | Qué desbloquea | Estado |
|---|---|---|
| `whatsapp_reminders` | Interruptor 💬 por cita en la agenda + "Enviar ahora"; solo se avisa a los pacientes marcados | disponible |
| `online_booking` | Reserva online con huecos libres (`/booking?clinic=slug`) | disponible |
| `waiting_room` | Sala de espera virtual (cola, posición, tiempo estimado) | disponible |
| `patient_portal` | Portal del paciente (`/portal`): acceso por enlace de email, sus citas (puede anular con >2 h), recetas, documentos en PDF y facturas | disponible |
| `video_consultation` | Citas de tipo vídeo con sala Jitsi | disponible |
| `lab_integration` | Pestaña *Analíticas*: tendencias por parámetro, alta manual y recepción de resultados del laboratorio (`POST /api/v1/labs/import` con clave de API) | disponible |
| `medical_imaging` | Pestaña *Imágenes*: subir y ver radiografías, ecografías, fotos (PNG/JPG ≤ 4 MB, accesos auditados) | disponible |
| `calendar_sync` | Enlace iCal privado de la agenda (Google/Apple/Outlook), revocable | disponible |
| `fhir_export` | Exportar paciente como Bundle FHIR R4 (Patient, Encounter, MedicationRequest, Consent) | disponible |
| `insurer_gateway` | Pasarela de aseguradoras: validar tarjeta y facturar automáticamente | 59€/mes (próximamente) |
| `signature_pad` | Firma biométrica: licencia por tableta de firma en recepción | 9€/mes por tableta (próximamente) |
| `e_signature` | Firma electrónica con validez legal | 19€/mes (próximamente) |
| `patient_invoicing` | Facturación al paciente con VeriFactu | Incluido (funcionalidad base) |

## Facturación (dos niveles)

* **La clínica → aseguradoras/médicos:** `/admin/insurers` (liquidación por mutua), `/admin/settlements` (% de cada médico, CSV).
* **La clínica → médicos (autofacturas):** `/admin/self-invoices`: una por profesional y mes con lo cobrado × su %, IRPF configurable (datos fiscales en Equipo), PDF con logo.
* **Nosotros → clínica (modelo Plytix, solo tarjeta):** plan base + asientos + extras + add-ons, + IVA. Factura registrada con nº correlativo (`TM-2026-000001`), datos de emisor/cliente congelados, email, cobro off-session con la tarjeta guardada en Stripe (Checkout en modo `setup`), 3 reintentos diarios, vencimiento → morosidad → suspensión, abonos (reembolso + nota de crédito), recibo en PDF. Superadmin: `/superadmin/billing` (ejecutar, cobrar, abonar, intentos) y `/superadmin/issuer` (datos fiscales nuestros). Clínica: `/admin/subscription` (tarjeta, datos fiscales, facturas, pagar ahora). Sin `STRIPE_SECRET_KEY` real usa un gateway simulado. El cron diario se activa con `SAAS_BILLING_AUTO=1`; mientras tanto se lanza a mano.

## Facturación al paciente *(funcionalidad base)*

Incluida sin coste. Permite emitir facturas a pacientes privados con número fiscal, cadena hash VeriFactu y envío por email.

* **Facturar y cobrar** — En el modal de cada cita, el botón "Facturar y cobrar" genera la factura y registra el cobro en un paso. Método: efectivo, tarjeta o transferencia.
* **Facturación a aseguradoras** — Siempre disponible sin add-on. Se factura desde la cita o manualmente.
* **Cobros** (`/admin/payments`) — Dinero que entra: efectivo, tarjeta, transferencia.
* **Facturas** (`/admin/invoices`) — Documentos fiscales emitidos a aseguradoras o pacientes.

* **Bonos de sesiones**: en la ficha del paciente → *Vender bono* (p. ej. 5 sesiones por 90 €). Se factura una vez; al facturar cada consulta se descuenta una sesión (no sale otra factura) y el médico cobra su comisión por el valor de cada sesión. Caducan a los 12 meses; pueden limitarse a un servicio.
* **Primera consulta**: en cada tarifa, «% de descuento en la primera consulta» (100 = gratis). Se aplica sola una vez por paciente; una visita gratuita se emite numerada y saldada (0 €).
* **Factura por email**: botón *Enviar por email* (PDF adjunto) o automático para todas con la opción de *Datos de la clínica*. PDF propio de cada factura.
* **Página pública** de la clínica en `/c/{slug}`: servicios y tarifas, equipo, contacto y botones de reserva/portal si tiene esos add-ons.

## Plan gratuito y alta autoservicio

* `/signup` («Probar gratis» en la home y el login): el prospecto crea su clínica en el plan **Free** y entra directamente, con **datos de ejemplo** (4 pacientes y citas ficticios, tarifas, una doctora demo). Sin tarjeta, sin facturas.
* Free tiene **topes duros**: 2 facultativos y 2 usuarios administrativos (al intentar más: «Mejora tu plan»). El propietario ve un aviso con *Ver planes*.
* Mejora autoservicio en *Facturación y tarjeta → Planes*: para un plan de pago exige tarjeta; bajar a Free exige encajar en los topes.
* Antiabuso: honeypot, 5 altas/hora por IP, email único. `SELF_SIGNUP=0` desactiva el registro.
* Planes editables en `/superadmin/plans` (precio, facultativos incluidos, precios extra, marcar como gratuito).

## Ofertas y condiciones especiales por clínica (superadmin → ficha de la clínica)

* **Plan a medida**: precio, facultativos incluidos, administrativos gratis y precios extra propios de esa clínica (ej.: un «Pro» con 8 facultativos a 199 €). Lo vacío sigue el plan estándar.
* **Líneas de factura** (como el «Invoice set up» del backoffice de Plytix): por clínica se añaden líneas de tipo **Descuento** (% o € fijos) o **Cargo extra** (€ fijos: alta, formación, servicio a medida), **puntuales** (1 factura) o **recurrentes** (N facturas o sin límite), con concepto que sale en la factura. Un mes gratis = descuento 100 % puntual (factura de 0 €). Los descuentos se aplican sobre el total incluidos los cargos.
* **Factura ya emitida y sin pagar**: *Facturación → Descontar* emite una nota de crédito sin mover dinero; baja el importe pendiente y, si queda a 0, se salda y se desbloquea la clínica. En una ya pagada, *Abonar* reembolsa a la tarjeta.
* **Previsualizar factura** muestra el efecto antes de generar nada. Todo queda en el **historial de cambios**.

## Tarjeta de la clínica (único método de pago)

El **owner** añade la tarjeta en *Facturación y tarjeta* (`/admin/subscription`): Stripe aloja el formulario, nosotros solo guardamos marca, últimos 4 dígitos y caducidad. Es la tarjeta con la que cobramos cada mes.

* Mientras falte, el owner ve un aviso permanente en toda la aplicación (con los días de prueba que le quedan) y una lista de **puesta en marcha** en su inicio (tarjeta, datos fiscales, logo, médicos, tarifas).
* Fin de la prueba: con tarjeta pasa a *activa*; sin tarjeta tiene 7 días de gracia y después se **bloquea**.
* Una clínica bloqueada solo puede entrar a *Facturación y tarjeta*: ve el motivo, añade/cambia la tarjeta y paga; al pagar se desbloquea sola. El resto del personal ve que la cuenta está suspendida y que debe avisar al owner.
* Si Stripe no está configurado en el servidor, la pantalla avisa de que el cobro está en **modo simulado**.

## Cobro fallido, bloqueo y copias

* Tarjeta rechazada → email "no hemos podido cobrar" y reintento diario; **al 3.er fallo la factura pasa a *impagada* y la clínica se bloquea** (email de bloqueo). Al pagar (tarjeta nueva + "Pagar ahora") se desbloquea sola.
* Facturas de la clínica a pacientes encadenadas con hash SHA-256 (base de VeriFactu): *Facturas → Verificar integridad* detecta cualquier alteración o borrado. **No** envía a la AEAT (requiere certificado y alta como software de facturación).
* Servicio `backup` en el compose: pg_dump diario (7 diarios, 4 semanales, 6 mensuales) en `./backups`; restauración en `docs/MAINTENANCE.md`.
* Bloqueos de agenda (comida, guardia, vacaciones) por médico o de toda la clínica; no se pueden reservar ni salen como hueco libre.
* Las recetas se gestionan en papel por ahora (add-on `prescriptions` no planificado).
* Páginas `/privacidad` y `/terminos` y aviso de cookies técnicas.

## Historial y vista previa (superadmin)

En `/superadmin/clinics/{id}`: **historial de cambios** (plan asignado, add-ons activados/desactivados con precio pactado, suspensiones, quién y cuándo) y **Previsualizar factura** (líneas, IVA y total del mes sin crear documento).

## RGPD y firma

Ficha del paciente → *Seguro y consentimientos*: registrar consentimientos con **firma en pantalla** opcional, descargar todos los datos del paciente (JSON) y **derecho al olvido** con confirmación escrita. Los documentos clínicos también admiten la firma del paciente. `/doctor/documents`: listado de documentos emitidos y editor de plantillas.

## Documentos clínicos y logo

Pestaña **Documentos** de la historia: parte de baja, certificado de asistencia, informe (plantillas editables con variables) → PDF con el logo de la clínica y firma. El logo se sube en *Datos de la clínica* y se usa en la app, facturas y documentos.

## Notas

- Usuarios nuevos: `/admin/personal` (devuelve contraseña temporal; cambio obligatorio en el primer acceso en `/change-password`).
- El superadmin puede emular cualquier usuario o clínica desde `/superadmin/impersonate`.
- Reservas públicas por clínica: `/booking?clinic=<slug>`.
