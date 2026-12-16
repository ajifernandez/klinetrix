# Webhooks de entrega de Postmark

El backend recibe eventos de Postmark en `POST /api/v1/webhooks/postmark`. Configura esa URL por HTTPS en la consola de Postmark y activa los eventos **Delivery**, **Bounce** y **Spam Complaint**.

## Autenticación

Configura `POSTMARK_WEBHOOK_USERNAME` y `POSTMARK_WEBHOOK_PASSWORD` como secretos del backend y usa el mismo par en la autenticación Basic de la suscripción de webhook. En producción, el webhook exige Basic Auth si está configurado un token global de Postmark; el header heredado `X-Postmark-Secret` solo se acepta fuera de producción. No incluyas credenciales en la URL ni en el frontend.

Cada clínica puede guardar su propio Server API Token, remitente y Reply-To en **Admin → Ajustes → Remitente de correo**. El token se cifra en base de datos y la API solo devuelve si está configurado; no se vuelve a presentar en la interfaz. La firma de remitente o dominio se verifica en la cuenta Postmark de la clínica; Klinetrix no verifica la titularidad/DNS automáticamente.

## Correlación y tratamiento

- Los correos a pacientes llevan `recipient_type=patient`, `clinic_id` y un hash del email; las facturas añaden `patient_id`. Los destinatarios `account` o `external` (por ejemplo, aseguradoras) nunca actualizan fichas de paciente. La correlación exige tenant/paciente o el hash de email y no almacena la dirección recibida en el recibo del webhook.
- Las respuestas de Postmark y bounces no se escriben en logs con direcciones ni descripción libre del proveedor. Los recibos guardan un hash de evento, MessageID, tipo, trace ID y hora para descartar reintentos duplicados.
- `Delivery` actualiza la última entrega; `Bounce` registra tipo y fecha. Un hard bounce suprime envíos a ese hash, y `Spam Complaint` marca la queja y suprime el email actual. Un soft bounce no activa supresión permanente.
- Recepción puede corregir el email en la ficha administrativa del paciente. Cuando cambia el email, el backend regenera su hash y limpia el estado de entrega/supresión del email anterior; no se mezcla con otro paciente de la misma clínica.
- Si la metadata corresponde a una factura, también se actualiza su estado de email y se guarda un error técnico breve sin copiar datos personales de la respuesta de Postmark.

## Operación y pruebas

La respuesta `duplicate` indica que el evento ya se procesó. El test `backend/tests/test_postmark_webhooks.py` cubre entrega, hard/soft bounce, quejas, reintentos, autenticación Basic y modificación de email. En local, el backend usa `DevEmailService`; una prueba real requiere credenciales sandbox de Postmark y un endpoint HTTPS accesible.