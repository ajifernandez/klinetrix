# Guía de Onboarding — Telemed

Bienvenido a Telemed. Esta guía te llevará paso a paso desde el registro hasta tener tu clínica funcionando.

---

## Paso 1: Registro y activación

1. Ve a la página de registro de Telemed y rellena el formulario.
2. Completa la verificación de correo si se solicita.
3. Inicia sesión con el email y contraseña que configuraste al registrarte.

**Tu clínica viene con:**
- 14 días de prueba gratuita con el plan Professional
- Datos sintéticos solo si el entorno de demo los tiene habilitados
- 3 puestos simultáneos incluidos
- Hasta 6 profesionales con cuenta nominativa incluidos
- El propietario y 2 usuarios administrativos incluidos

---

## Paso 2: Configura tu clínica

Ve a **Clínica → Datos de la clínica** y rellena:

- **Nombre de la clínica** — cómo aparecerá en documentos y la web
- **Razón social y CIF** — para las facturas
- **Dirección, teléfono y email** — datos de contacto
- **Logo** — sube el logo de tu clínica (PNG, JPG o WebP, máx 500 KB)
- **Horario de agenda** — hora de inicio, fin y duración de las citas

---

## Paso 3: Invita a tu equipo

Ve a **Clínica → Equipo** y haz clic en "Invitar usuario":

1. Introduce el email del nuevo miembro.
2. Selecciona el rol:
   - **Médico/Especialista** — acceso a historia clínica, agenda, recetas
   - **Administrativo** — acceso a agenda, facturación, pacientes
   - **Owner** — acceso total (solo uno por clínica)
3. El invitado recibirá un email con un enlace para crear su cuenta.

**Nota:** Cada profesional clínico debe tener una cuenta individual; no compartas credenciales. Professional incluye 6 profesionales y 3 puestos simultáneos. Los puestos contratados se limitan técnicamente por sesiones de navegador activas; si todos están en uso, el siguiente inicio de sesión recibe «Todos los puestos están en uso» hasta que se cierre una sesión o caduque por inactividad. Excedentes en Professional: 6€/mes por profesional, 14€/mes por puesto y 5€/mes por administrativo.

---

## Paso 4: Importa tus pacientes

Si ya tienes pacientes en otro sistema, puedes importarlos desde CSV:

1. Ve a **Clínica → Importar datos (CSV)**
2. Descarga la plantilla de pacientes
3. Rellena la plantilla con tus datos:
   - `nombre` (obligatorio)
   - `email`, `telefono`, `dni`, `direccion` (opcionales)
4. Sube el archivo CSV

**Importante:** Importa los pacientes ANTES de las consultas, ya que las consultas necesitan que el paciente exista.

---

## Paso 5: Importa tus consultas (opcional)

1. Ve a **Clínica → Importar datos (CSV)** y selecciona "Consultas"
2. Descarga la plantilla de consultas
3. Rellena la plantilla:
   - `email_paciente` — debe coincidir con un paciente importado
   - `doctor` — email o nombre del médico de la clínica
   - `fecha` — formato YYYY-MM-DD o YYYY-MM-DD HH:MM
   - `tipo` — presencial; el valor `video` solo conserva el tipo de una consulta histórica y no habilita una llamada
   - `motivo` y `observaciones` — opcionales
4. Sube el archivo CSV

---

## Paso 6: Configura tus servicios y tarifas

Ve a **Clínica → Servicios** y añade los servicios que ofreces:

- Nombre del servicio (ej. "Consulta general", "Revisión HTA")
- Precio y si está sujeto a IVA
- Especialidad asociada (opcional)

---

## Paso 7: Configura la tarjeta de pago

Para continuar después de los 14 días de prueba:

1. Ve a **Clínica → Facturación y tarjeta**
2. Haz clic en "Añadir tarjeta"
3. Rellena los datos en el formulario seguro de Stripe

**Recuerda:**
- Sin tarjeta, la clínica se suspenderá 7 días después de que expire el trial
- Recibirás emails de recordatorio a los días 10, 12 y 14 del trial
- Puedes cambiar de plan en cualquier momento con prorrateo automático

---

## Paso 8: Crea tu primera cita

1. Ve a **Agenda**
2. Haz clic en "Nueva cita"
3. Selecciona paciente, médico, fecha, hora y tipo presencial
4. Guarda la cita

El paciente recibirá un email de confirmación con los detalles de la cita.

---

## Paso 9: Explora las funciones

| Función | Dónde | Descripción |
|---------|-------|-------------|
| **Historia clínica** | Pacientes → [nombre] → Historia | Registra notas, diagnósticos, alergias |
| **Recetas/documentos** | Pacientes → [nombre] → Recetas | Genera documentos de receta disponibles; no es una integración homologada con un servicio oficial |
| **Videoconsultas** | — | No disponible en esta beta hasta validar llamadas desde redes externas |
| **Portal del paciente** | Pacientes → [nombre] → Portal | Enlace temporal para que el paciente vea sus datos |
| **Facturación** | Pacientes → [nombre] → Facturar | Genera factura y envíala por email |
| **Documentos** | Pacientes → [nombre] → Documentos | Informes clínicos, certificados, bajas |
| **Analytics** | Clínica → Analytics | Métricas de rendimiento de tu clínica |

---

## Paso 10: Configura los add-ons (opcional)

Telemed ofrece funciones extra que puedes activar contactando a soporte o desde el panel de administración:

- **WhatsApp** — recordatorios de citas por WhatsApp
- **Portal del paciente** — acceso web para que los pacientes vean sus datos
- **Resultados de laboratorio** — carga manual y recepción por API con clave de clínica; no hay conectores preconfigurados
- **Adjuntos de imagen clínica** — PNG/JPG/WebP de hasta 4 MB; no es PACS ni visor DICOM
- **Calendario iCal privado** — feed de agenda unidireccional y revocable; no importa cambios desde Google Calendar/Outlook
- **Exportación FHIR R4** — exportación unidireccional; no se garantiza compatibilidad con un receptor concreto
- **Videoconsulta** — no disponible comercialmente mientras se completan pruebas externas

No ofrecemos pasarela de conexión directa con aseguradoras ni hardware/tabletas de firma. La facturación a pacientes es funcionalidad base, no un add-on. La firma electrónica continúa en desarrollo y no se ofrece como firma con validez legal.

**Nota:** Durante el trial de 14 días solo están disponibles sin coste los add-ons publicados; no se cobran excesos de consumo. Al finalizar, cada complemento requiere contratación para seguir activo. Consulta el [catálogo comercial](./ADDONS_CATALOG.md).

---

## Soporte

Si necesitas ayuda en cualquier momento:

- **Tickets integrados:** Ve a **Clínica → Soporte** para crear un ticket directamente desde la app.
- **Email:** soporte@telemed.es (te respondemos lo antes posible; sin plazo garantizado por ahora)

Puedes consultar el **estado del sistema** en [telemed.es/status](/status) para ver si hay incidencias activas.

---

## Preguntas frecuentes

**¿Puedo cambiar de plan?**
Sí. Ve a Facturación y elige otro plan. El prorrateo se calcula automáticamente.

**¿Qué pasa si necesito más puestos o profesionales?**
Se aplican los precios de exceso del plan vigente. Los puestos se configuran en la ficha comercial de la clínica; cada profesional conserva su cuenta propia. Puedes solicitar el desglose en Facturación.

**¿Mis datos están seguros?**
Algunos campos de pacientes se cifran con Fernet; Telemed incluye controles de acceso, consentimiento y opciones de exportación. La clínica debe revisar la política de privacidad y el acuerdo de tratamiento; estas funciones no equivalen a una certificación legal.

**¿Puedo migrar desde otro sistema?**
Sí. Usa la función de importación CSV (Paso 4 y 5) para migrar pacientes y consultas.
