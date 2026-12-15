# Google OAuth (opcional)

Google OAuth es opcional y no modifica los flujos de contraseña del personal, invitación clínica ni enlace mágico del portal. Si no se configuran credenciales, la interfaz no muestra el botón y los accesos existentes siguen funcionando.

## Configuración en Google Cloud

1. Crea un cliente OAuth de tipo **Web application** y configura la pantalla de consentimiento conforme a la política de privacidad del despliegue.
2. Añade como URI de redirección autorizada el valor exacto de `GOOGLE_OAUTH_REDIRECT_URI`, normalmente `https://<dominio>/api/v1/auth/google/callback`.
3. En el gestor de secretos del despliegue, define `GOOGLE_OAUTH_CLIENT_ID`, `GOOGLE_OAUTH_CLIENT_SECRET` y `GOOGLE_OAUTH_REDIRECT_URI`. No añadas el secreto a `NEXT_PUBLIC_*`, al frontend ni al control de versiones.
4. Verifica que `PUBLIC_APP_URL` apunte al frontend público y que `REDIS_URL` esté disponible en producción: el estado OAuth de un solo uso debe compartirse entre réplicas.
5. Reinicia los servicios backend con la configuración nueva. Comprueba `GET /api/v1/auth/google/config` y `GET /api/v1/portal/google/config`; ambos deben devolver `enabled: true`.

El backend usa Authorization Code con PKCE, verifica el email de Google y consume cada `state` una sola vez. Los códigos se intercambian en servidor; el navegador recibe un ticket de vida corta que debe coincidir con el estado guardado en la misma pestaña.

## Vinculación y acceso

- El personal inicia sesión con su método actual y vincula Google en **Seguridad de la cuenta**. El portal requiere un enlace mágico válido antes de vincular Google en **Seguridad**.
- No se crean cuentas, roles, permisos ni membresías al recibir una identidad Google, y no se vincula automáticamente por coincidencia de correo.
- El login con Google solo funciona para identidades previamente vinculadas. Personal y portal tienen flujos y tickets separados; una identidad puede vincularse una vez a una cuenta de cada colectivo.
- Cada grupo puede desvincular Google desde sus ajustes. El cambio genera un registro de auditoría para la cuenta clínica o el paciente/tenant afectado.

## Verificación operativa

- Sin credenciales, los endpoints de configuración deben indicar que Google está desactivado; `/login` y `/portal` mantienen sus accesos habituales.
- En producción, el inicio falla cerrado si Redis no está conectado, para no aceptar estado OAuth almacenado solo en memoria de una réplica.
- Prueba personal: vincular, cerrar sesión, iniciar con Google, repetir el callback y comprobar que el segundo uso se rechaza.
- Prueba paciente: solicitar el enlace mágico, vincular, iniciar sesión con Google y confirmar que solo se recuperan fichas asociadas al mismo hash de email y elegibles para el portal.
- Prueba negativa: Google no vinculado, email no verificado, estado alterado/caducado, ticket repetido, cuenta desactivada y credenciales incompletas.

Los tests automatizados simulan las respuestas de Google; la verificación final contra el proveedor requiere credenciales de un proyecto OAuth de pruebas y una URI callback accesible.