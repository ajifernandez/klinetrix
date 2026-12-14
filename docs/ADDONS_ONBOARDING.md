# Puesta en marcha y aceptación de add-ons

Esta guía describe cómo activar y comprobar de extremo a extremo los cuatro add-ons publicados. Los importes son mensuales y antes de IVA; consulta [`ADDONS_CATALOG.md`](./ADDONS_CATALOG.md) para las condiciones comerciales vigentes.

## Antes de activar un add-on

1. En **Administración → Suscripción**, confirma que el add-on está habilitado para la clínica. Si no aparece activo, solicita su activación a soporte; no se puede activar desde el portal público de contratación.
2. Completa los datos de la clínica, su slug público, el equipo y los horarios de agenda. Los profesionales que deban aparecer en reserva tienen que estar activos y pertenecer a la clínica.
3. La reserva online y el portal dependen del correo saliente. El operador de Klinetrix debe comprobar que el proveedor de email funciona y que `PUBLIC_APP_URL` y `FRONTEND_BASE_URL` apuntan al dominio público HTTPS correcto. No añadas claves de proveedor a documentos, tickets o repositorios.
4. Realiza primero las comprobaciones con una cuenta de prueba y datos ficticios. No uses pacientes reales para validar una compra, una exportación o el primer envío de WhatsApp.

## Reserva online — `online_booking`

**Requisitos:** addon activo; al menos un profesional activo; agenda y horario configurados; entrega de emails operativa.

1. En **Clínica → Datos de la clínica**, copia el slug. Comparte la página pública `/c/<slug>` o el enlace directo `/booking?clinic=<slug>`.
2. En la página, el paciente elige profesional, día y hueco, introduce su nombre y email y acepta el tratamiento de datos para gestionar la consulta.
3. La reserva queda **pendiente**. El paciente debe abrir el email de verificación y confirmar en un máximo de 30 minutos; si no confirma, el hueco se libera. Solo después se confirma la cita y se envían los emails de confirmación.
4. Comprueba en Agenda que la cita queda confirmada. Si el email de verificación no se pudo enviar, el sistema cancela la reserva y no retiene el hueco; no se debe comunicar como una cita reservada.

**Prueba de aceptación:** abre el enlace con el slug correcto, verifica profesional y huecos, solicita una cita con un buzón de prueba, pulsa el enlace recibido y confirma que la cita aparece en Agenda. Comprueba también que un enlace caducado ofrece volver a reservar en la misma clínica.

**Si falla:** un 404 suele indicar slug incorrecto, clínica suspendida o addon inactivo; si no aparecen profesionales, revisa su estado y pertenencia a la clínica. Si se muestra que no llegó el email, revisa entrega/spam con el operador antes de volver a probar.

## Portal del paciente — `patient_portal`

**Requisitos:** add-on activo en cada clínica que se quiera mostrar; paciente ya registrado con el mismo email en esas clínicas; correo saliente operativo.

1. Dirige al paciente a `/portal` o a **Mi portal** en la página pública de cualquiera de sus clínicas.
2. El paciente introduce el email asociado a sus fichas. La respuesta es deliberadamente genérica para no revelar si ese email pertenece a un paciente.
3. El enlace genérico enviado por email caduca a los 30 minutos y solo se puede usar una vez. Al abrirlo, inicia una sesión de portal de 12 horas; no requiere contraseña.
4. El portal reúne las fichas que usan ese mismo email en clínicas activas con el add-on habilitado y separa citas, documentos y facturas por clínica. El portal muestra las citas presenciales de las clínicas. La anulación solo está disponible para las citas elegibles con más de dos horas de antelación; en otro caso debe contactar con la clínica.

**Privacidad:** el email es el criterio de agrupación entre clínicas. Si un buzón compartido figura en fichas de personas distintas, esas fichas se mostrarán juntas; usa un email personal y contacta con las clínicas si las fichas no corresponden a la misma persona.

**Prueba de aceptación:** crea o usa un paciente ficticio con el mismo email en dos clínicas con el add-on activo, una cita futura y, si se quiere comprobar esas pestañas, un documento emitido y una factura en cada clínica. Solicita el enlace una sola vez, ábrelo desde el buzón de prueba, comprueba que los datos aparecen separados por clínica, descarga un PDF si existe y confirma que no aparecen registros de pacientes con otro email.

**Si falla:** la respuesta genérica de la pantalla no confirma que se haya enviado un email. Verifica que el add-on está activo en las clínicas deseadas, el email exacto y la entrega del proveedor; el operador debe comprobar que `FRONTEND_BASE_URL` coincide con el dominio desde el que el paciente abre el enlace.

## Recordatorios por WhatsApp — `whatsapp_reminders`

**Requisitos:** addon activo; usuario propietario o con `settings.manage`; servicio WhatsApp de Klinetrix disponible; teléfono remitente bajo control de la clínica. El servicio es interno: la clínica no configura IP, URL, API key ni una aplicación en el PC de recepción.

1. Abre **Administración → Recordatorios por WhatsApp → Vincular WhatsApp** y escanea el QR desde el teléfono remitente en **WhatsApp → Ajustes → Dispositivos vinculados → Vincular un dispositivo**.
2. Espera al estado **Conectado**. La sesión se guarda en el servidor; puede aparecer en pausa tras un periodo sin trabajo y reanudarse cuando se envía el siguiente mensaje.
3. Guarda la plantilla y usa **Enviar mensaje de prueba** solo con un número controlado por la clínica. Comprueba la recepción real en ese teléfono antes de habilitar recordatorios a pacientes.
4. Para automatizar avisos, el paciente debe tener teléfono y la cita debe tener activada la opción de recordatorio WhatsApp. Los avisos automáticos se encolan para citas elegibles; también se pueden revisar destinatarios y encolar avisos por turno desde la página del addon.
5. Revisa **Actividad reciente del servidor** y **Últimos envíos**. Distingue entre en cola, en proceso, entregado y fallido; que un mensaje se haya encolado no demuestra que WhatsApp lo haya entregado.

**Prueba de aceptación:** vincula el número, manda un mensaje de prueba a un teléfono propio, confirma que llega y revisa el estado del servicio y de la cola. Después prueba con una única cita ficticia con teléfono y recordatorio marcado; no empieces con un envío masivo.

**Operación y límites:** usa automatización de WhatsApp Web, no la API oficial de Meta. WhatsApp puede cerrar sesiones o limitar cuentas; los envíos fallidos se reintentan y existe una posibilidad excepcional de duplicado si el proceso se interrumpe tras la aceptación del mensaje. No se garantiza entrega exactamente una vez. En despliegues, el operador debe mantener activo el servicio interno, conservar sus volúmenes y la misma `ENCRYPTION_KEY`; no expongas el puerto interno 3000. No compartas QR ni credenciales.

**Si falla:** si no se puede consultar el estado, el operador debe revisar el contenedor `telemed_whatsapp`, la conectividad interna y la clave de servicio sin publicarla. Si el test falla, no habilites envíos a pacientes; vuelve a vincular la cuenta o abre un ticket con hora del error y estado visible, sin teléfonos ni mensajes clínicos.

## Exportación FHIR R4 — `fhir_export`

**Requisitos:** addon activo y usuario con permiso `clinical.read` en la clínica del paciente.

1. Abre la ficha del paciente y la tarjeta **Protección de datos (RGPD)**.
2. Pulsa **Exportar FHIR**. El navegador descarga `paciente_<id>_fhir.json`; la API registra la acción de exportación en la auditoría.
3. Comprueba que el fichero contiene un `Bundle` FHIR R4 con los recursos implementados `Patient`, `Encounter` y `Consent` cuando hay datos de esos tipos.

**Prueba de aceptación:** usa un paciente ficticio con una consulta y consentimiento; exporta y valida el JSON antes de entregarlo a un receptor. Comprueba que el fichero no contiene datos de otra clínica.

**Alcance:** es una descarga unidireccional. No transmite datos automáticamente a hospitales o sistemas externos; no incluye prescripciones, no convierte adjuntos en recursos interoperables y no garantiza conformidad con un perfil o receptor concreto. El receptor debe validar su compatibilidad antes del uso asistencial.

**Si falla:** revisa que el usuario tenga `clinical.read`, que esté en la clínica del paciente y que el addon siga activo. Un addon visible no sustituye los permisos clínicos.

## Comprobación técnica del operador

La guía de aceptación de la clínica valida el flujo, pero no sustituye pruebas de despliegue. Antes de ofrecer un addon en un entorno nuevo, el operador debe revisar los errores del backend, confirmar el estado del proveedor de email y comprobar los servicios de cola/WhatsApp cuando aplique. Las pruebas automatizadas no deben enviar emails ni mensajes a pacientes reales.

Las pruebas Cypress de recorridos de navegador usan respuestas simuladas para evitar enviar datos y mensajes externos. Las pruebas backend de reserva, portal, permisos, aislamiento y cola comprueban las rutas contra una base de pruebas; la conexión real de email y WhatsApp se valida con la prueba de aceptación controlada descrita arriba.