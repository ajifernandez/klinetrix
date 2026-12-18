# Klinetrix — Software de gestión integral para clínicas presenciales

Plataforma SaaS multi-especialidad para odontología, medicina general, fisioterapia, estética, psicología, podología, oftalmología y policlínicas. Gestiona agendas, historias clínicas, consentimientos y facturación, e incluye herramientas de privacidad que no constituyen por sí mismas una certificación de cumplimiento.

## Características Principales

✅ **Sistema Multi-Rol** - IT Admin, Admin Médico y Doctor con paneles dedicados  
✅ **Autenticación Segura** - JWT con refresh tokens, contraseñas temporales, RBAC  
✅ **Historial Clínico** - Registros médicos con plantillas reutilizables  
✅ **Panel de Ganancias** - Resumen financiero con filtros y exportación CSV  
✅ **Cifrado de datos** - Algunos campos PII se cifran con Fernet en base de datos
✅ **Multi-tenencia** - Modelo Clinic para servir múltiples clínicas  
✅ **Pagos con Stripe** - Checkout, webhooks y gestión de pagos  
✅ **Emails transaccionales** - Postmark/SMTP con modo de desarrollo
✅ **Tests Automatizados** - Pruebas de seguridad, auth y negocio
✅ **Docker Compose** - Despliegue simple con un comando  
✅ **Auto-alojado** - Control total sobre datos e infraestructura

## Planes y tarifas

Precios mensuales en euros, antes de IVA. Cada paquete combina accesos simultáneos contratados con cuentas profesionales nominativas; cada persona debe usar sus propias credenciales.

| Plan | Base | Puestos incluidos | Profesionales incluidos | Puesto extra | Profesional extra |
|------|-----:|------------------:|-----------------------:|-------------:|------------------:|
| Starter | 29€ | 1 | 2 | 15€/mes | 8€/mes |
| Professional | 59€ | 3 | 6 | 14€/mes | 6€/mes |
| Business | 119€ | 6 | 12 | 13€/mes | 5€/mes |

El propietario y dos usuarios administrativos están incluidos; administrativo adicional: 5€/mes. El portal y otros add-ons publicados se cobran aparte. Los puestos se configuran por clínica y se limitan técnicamente por concurrencia (409 `WORKSTATION_LIMIT` cuando están todos en uso). No hay descuento anual publicado.

## Stack Tecnológico

| Capa | Tecnología |
|------|------------|
| **Backend** | FastAPI, Python 3.11+, SQLAlchemy, Alembic |
| **Frontend** | Next.js 14 (App Router), TypeScript, Tailwind CSS |
| **Base de datos** | PostgreSQL 15 con cifrado Fernet de campos PII seleccionados |
| **Proxy** | Nginx con TLS (Certbot) |
| **Pagos** | Stripe (checkout + webhooks) |
| **Email** | Postmark/SMTP |
| **Tests** | pytest, httpx, factory-boy |
| **Infra** | Docker Compose, Dockge compatible |

## Compatibilidad de despliegues existentes

La marca del producto es Klinetrix. Los nombres técnicos `telemed_*` de bases de datos, contenedores, redes, colas, prefijos Redis, almacenamiento local del navegador y rutas de despliegues existentes se conservan para no romper instalaciones ni migraciones; no deben tratarse como copy de marca ni renombrarse sin una migración operativa específica.

Para los límites de features, el estado real de acoplamiento y la ruta gradual hacia microservicios, consulta [Límites de features y preparación para microservicios](docs/FEATURE_BOUNDARIES.md). La arquitectura propuesta no implica que existan microservicios desplegados.

## Inicio Rápido

### Prerrequisitos
- Docker & Docker Compose
- Python 3.11+ (para desarrollo local)
- Node.js 18+ (para desarrollo frontend)
- Nombre de dominio con DNS configurado (para producción)
- Puertos 80 y 443 redirigidos (para producción)

### Instalación

```bash
# 1. Clonar el repositorio privado (requiere acceso SSH autorizado a GitHub)
git clone git@github.com:ajifernandez/klinetrix.git
cd klinetrix

# 2. Generar secrets y archivo .env
make setup

# 3. Verificar requisitos del sistema
make check

# 4. Editar .env con las claves de los servicios que uses
nano .env
# Para pagos: usa únicamente claves Stripe de prueba (sk_test_...)

# 5. Desplegar la plataforma
make deploy
```

### Acceder a la Plataforma
- **Página Principal**: http://localhost:8080 (Landing page y acceso)
- **Panel IT**: http://localhost:8080/it/medical-professionals (Gestión de profesionales)
- **Panel Admin**: http://localhost:8080/admin (Gestión de pacientes y consultas)
- **Panel Doctor**: http://localhost:8080/doctor (Dashboard médico)
- **Panel de Ganancias**: http://localhost:8080/doctor/ganancias (Resumen financiero)
- **Reserva de Citas**: http://localhost:8080/reserva o http://localhost:8080/booking
- **API Docs**: http://localhost:8080/api/docs

## Estructura del Proyecto

```
.
├── backend/           # Aplicación FastAPI
│   ├── app/
│   │   ├── api/       # Endpoints API
│   │   │   ├── auth.py          # Autenticación, login, refresh tokens
│   │   │   ├── admin.py         # Gestión administrativa
│   │   │   ├── doctor.py        # Endpoints para doctores
│   │   │   ├── consultations.py # Gestión de consultas
│   │   │   ├── financial.py     # Resumen financiero y exportación CSV
│   │   │   ├── payments.py      # Integración Stripe
│   │   │   ├── video.py         # Pruebas internas con acceso de soporte
│   │   │   ├── templates.py     # Plantillas clínicas
│   │   │   ├── pdf_clinica.py   # Generación de PDFs
│   │   │   └── pdf.py           # PDFs alternativos
│   │   ├── core/      # Seguridad, configuración, cifrado
│   │   │   ├── config.py        # Settings con validación de claves
│   │   │   ├── security.py      # JWT, bcrypt, Fernet encryption
│   │   │   └── encrypted_type.py # TypeDecorator para PII fields
│   │   ├── db/        # Sesión de base de datos
│   │   ├── models/    # Modelos SQLAlchemy
│   │   │   ├── user.py          # Usuarios y pacientes (con PII cifrado)
│   │   │   ├── clinic.py        # Multi-tenencia por clínica
│   │   │   ├── consultation.py  # Consultas y pagos
│   │   │   ├── history.py      # Historial clínico
│   │   │   └── template.py     # Plantillas clínicas
│   │   ├── schemas/   # Schemas Pydantic
│   │   ├── services/  # Servicio de email
│   │   └── main.py    # App FastAPI
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/          # Aplicación Next.js
│   ├── app/
│   │   ├── page.tsx           # Landing page
│   │   ├── login/             # Login unificado
│   │   ├── reserva/           # Reserva de citas
│   │   ├── booking/           # Sistema de reservas alternativo
│   │   ├── admin/             # Panel administrativo
│   │   ├── doctor/            # Panel médico
│   │   │   ├── page.tsx       # Dashboard principal
│   │   │   ├── pacientes/     # Gestión de pacientes
│   │   │   ├── consultations/ # Gestión de consultas
│   │   │   ├── agenda/        # Agenda médica
│   │   │   ├── templates/     # Plantillas clínicas
│   │   │   ├── payments/      # Pagos recibidos
│   │   │   └── ganancias/     # Panel de resumen financiero
│   │   ├── it/                # Panel IT
│   │   │   └── medical-professionals/ # Gestión de profesionales
│   │   ├── dashboard/         # Dashboard alternativo
│   │   └── video-room/         # Sala interna de pruebas (solo soporte)
│   ├── Dockerfile
│   └── package.json
├── infra/             # Infraestructura
│   ├── docker-compose.yml
│   └── nginx/         # Configuración reverse proxy
├── docs/              # Documentación
│   ├── AUTHENTICATION.md
│   ├── SYSTEM_OVERVIEW.md
│   ├── MAINTENANCE.md
│   └── LEGAL_RGPD.md
└── Makefile           # Comandos de automatización
```

## Comandos Makefile

```bash
# Comandos de despliegue
make setup           # Generar .env y claves de cifrado
make check           # Verificar requisitos y configuración
make deploy          # Iniciar todos los servicios
make down            # Detener todos los servicios
make logs            # Ver logs
make backup          # Crear backup cifrado de base de datos

# Comandos de desarrollo
make venv            # Crear entorno virtual con uv
make requirements    # Instalar dependencias backend
make requirements-frontend # Instalar dependencias frontend
make requirements-test # Instalar dependencias de test
make lint            # Ejecutar linting de código
make unit-tests      # Ejecutar tests unitarios
make debug           # Ejecutar backend con debugpy
make debug-frontend  # Ejecutar frontend en modo desarrollo
make debug-db        # Iniciar solo la base de datos
make multidebug      # Iniciar db + backend debug + frontend dev
```

## Seguridad

### Claves obligatorias
La aplicación **no inicia** sin `SECRET_KEY` y `ENCRYPTION_KEY` configuradas correctamente. Los valores por defecto o placeholder son rechazados.

### Cifrado en reposo
- Campos PII seleccionados de pacientes (`full_name`, `email`, `phone`) cifrados con Fernet
- `EncryptedString` TypeDecorator para cifrado/descifrado transparente en SQLAlchemy
- Clave de cifrado gestionada vía variable de entorno

### Cifrado en tránsito
- HTTPS/TLS para todo el tráfico web (Nginx + Certbot)

### JWT con refresh tokens
- Access tokens de corta duración (30 min por defecto)
- Refresh tokens de larga duración (7 días)
- Endpoint `/api/v1/auth/refresh` para renovar sin re-autenticar

### Control de acceso (RBAC)
- `it_admin`: Administrador IT (gestión de profesionales)
- `medical_admin` / `admin`: Administrador médico (pacientes y consultas)
- `specialist` / `doctor`: Profesional médico (consultas propias)

### Multi-tenencia
- Modelo `Clinic` para servir múltiples clínicas desde un solo despliegue
- Campo `clinic_id` en User, Patient y Consultation
- Preparado para detección por subdominio en el futuro

## Características Adicionales

### Historial Clínico
- Registros médicos completos (motivo de consulta, antecedentes, evaluación, plan)
- Gestión de alergias y medicamentos
- Historial por paciente con múltiples registros
- Exportación a PDF

### Plantillas Clínicas
- Creación y gestión de plantillas reutilizables
- Plantillas personalizadas por médico
- Uso rápido en consultas

### Generación de PDFs
- Exportación de historiales clínicos
- Exportación de consultas completas
- Formato profesional para archivo

### Sistema de Reservas
- Reserva pública de citas sin autenticación
- Selección de médico y especialidad
- Integración con sistema de pagos

## Documentación

- **[Descripción del Sistema](docs/SYSTEM_OVERVIEW.md)** - Documentación completa del sistema
- **[Guía de Autenticación](docs/AUTHENTICATION.md)** - Flujo de autenticación de profesionales médicos
- **[Guía de Mantenimiento](docs/MAINTENANCE.md)** - Backups, rotación de claves, actualizaciones
- **[Cumplimiento RGPD](docs/LEGAL_RGPD.md)** - Resumen técnico RGPD
- **[Integración Jitsi interna](docs/JITSI_INTEGRATION.md)** - Configuración para pruebas de soporte; no disponible en clínicas
- **[Onboarding](docs/ONBOARDING.md)** - Guía para clínicas
- **[Recordatorios WhatsApp](docs/WHATSAPP_REMINDER.md)** - Configuración del proyecto de recordatorios

## Configuración

### Variables de Entorno (.env)

```bash
# Base de datos
POSTGRES_USER=telemed_user
POSTGRES_PASSWORD=<generado>
POSTGRES_DB=telemed_db

# Seguridad Backend
SECRET_KEY=<generado>
ENCRYPTION_KEY=<generado>

# Integración Stripe
STRIPE_SECRET_KEY=sk_test_...
STRIPE_WEBHOOK_SECRET=whsec_...
STRIPE_PUBLISHABLE_KEY=pk_test_...

# Integración SendGrid
SENDGRID_API_KEY=SG....
SENDGRID_FROM_EMAIL=facturacion@klinetrix.es

# Identidad comercial pública
APP_BRAND_NAME=Klinetrix
APP_PUBLIC_DOMAIN=https://klinetrix.es
APP_LEGAL_NAME=Agustín Jiménez Fernández
APP_LEGAL_TAX_ID=74719636L
APP_LEGAL_ADDRESS=Calle Plasencia 1, 4A
APP_LEGAL_POSTAL_CODE=18600
APP_LEGAL_CITY=Motril
APP_LEGAL_EMAIL=facturacion@klinetrix.es
PUBLIC_APP_URL=https://klinetrix.es
NEXT_PUBLIC_APP_BRAND_NAME=Klinetrix
NEXT_PUBLIC_APP_URL=https://klinetrix.es
NEXT_PUBLIC_APP_LEGAL_NAME=Agustín Jiménez Fernández
NEXT_PUBLIC_APP_LEGAL_TAX_ID=74719636L
NEXT_PUBLIC_APP_LEGAL_ADDRESS=Calle Plasencia 1, 4A
NEXT_PUBLIC_APP_LEGAL_POSTAL_CODE=18600
NEXT_PUBLIC_APP_LEGAL_CITY=Motril
NEXT_PUBLIC_APP_LEGAL_EMAIL=facturacion@klinetrix.es
NEXT_PUBLIC_SUPPORT_EMAIL=soporte@klinetrix.es
NEXT_PUBLIC_PRIVACY_EMAIL=privacidad@klinetrix.es

# Opcional: Jitsi para pruebas internas desde el backoffice con acceso de soporte
JITSI_DOMAIN=meet.yourdomain.com

# Usuario IT Admin (opcional, se crea automáticamente)
IT_ADMIN_EMAIL=it@yourdomain.com
IT_ADMIN_PASSWORD=password_segura
IT_ADMIN_FULL_NAME=IT Administrator

# Frontend
# Opcional en desarrollo local con Next.js; por defecto usa /api/v1 relativo a través de Nginx.
NEXT_PUBLIC_API_BASE=http://localhost:8000/api/v1
# Opcional: Jitsi para pruebas internas de soporte, no para clínicas/pacientes
NEXT_PUBLIC_JITSI_DOMAIN=meet.yourdomain.com
NEXT_PUBLIC_STRIPE_PUBLISHABLE_KEY=pk_test_...
```

## Despliegue con Dockge

Dockge administra archivos Compose que ya están dentro de su directorio de stacks; no clona repositorios Git desde la interfaz. Para el repositorio privado, configura en TrueNAS una deploy key SSH de solo lectura y clona el código directamente en la carpeta de stacks. La clave privada se guarda fuera del clon y nunca en Git; Dockge solo necesita leer el `compose.yaml` raíz.

### Instalación limpia en TrueNAS

En la Shell de TrueNAS, crea una clave dedicada fuera del clon y muestra únicamente la clave pública:

```sh
KEY_DIR=/mnt/pool/stacks/.klinetrix-credentials
KEY_FILE="$KEY_DIR/klinetrix-deploy"
mkdir -p "$KEY_DIR"
chmod 700 "$KEY_DIR"
test ! -e "$KEY_FILE" || { echo 'La clave ya existe; no se sobrescribió.'; exit 1; }
ssh-keygen -t ed25519 -C 'truenas-dockge-klinetrix-readonly' -f "$KEY_FILE" -N ''
chmod 600 "$KEY_FILE"
cat "$KEY_FILE.pub"
```

En GitHub, abre `ajifernandez/telemed` → **Settings → Deploy keys → Add deploy key**, pega la clave pública y deja desactivado el permiso de escritura. Verifica la huella de `github.com` con la documentación oficial antes de aceptar su primera clave de host.

Después clona el repositorio desde TrueNAS:

```sh
KEY_FILE=/mnt/pool/stacks/.credentials/klinetrix-deploy
STACK_DIR=/mnt/pool/stacks/klinetrix
test ! -e "$STACK_DIR" || { echo 'La carpeta ya existe; revísala antes de continuar.'; exit 1; }
GIT_SSH_COMMAND="ssh -i $KEY_FILE -o IdentitiesOnly=yes" git clone --depth 1 --branch main git@github.com:ajifernandez/klinetrix.git "$STACK_DIR"
cd "$STACK_DIR"
cp .env.dockge.example .env
chmod 600 .env
```

Edita `/mnt/pool/stacks/klinetrix/.env` y completa los secretos requeridos antes de arrancar: `POSTGRES_PASSWORD`, `RABBITMQ_PASSWORD`, `SECRET_KEY`, `ENCRYPTION_KEY`, `WHATSAPP_API_KEY`, credenciales de Basic Auth de Postmark y las claves de Turnstile si el registro público está habilitado. Configura también el token de Postmark si se enviará correo. Genera secretos nuevos; no reutilices valores que hayan quedado expuestos ni los guardes en Git.

```sh
openssl rand -hex 32
python3 -c 'import base64, secrets; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())'
```

El primer comando sirve para `SECRET_KEY`, contraseñas y claves compartidas; el segundo genera una clave Fernet válida para `ENCRYPTION_KEY`. Conserva de forma segura las claves generadas: cambiar `ENCRYPTION_KEY` después de crear datos impide descifrar los campos clínicos existentes.

Valida la configuración y construye las imágenes desde el clon nuevo (esto evita reutilizar imágenes antiguas que pudieran seguir en Docker):

```sh
docker compose --env-file .env config --quiet
docker compose --env-file .env build
```

### Arrancar

1. En Dockge, pulsa **Scan Stacks Folder** para que detecte `/mnt/pool/stacks/klinetrix`.
2. Abre el stack `klinetrix`, comprueba la configuración y pulsa **Compose Again**.
3. Espera a que termine el primer build y verifica `/api/health` en el puerto configurado (`8080` por defecto).

No edites `compose.yaml` desde Dockge: deja la configuración versionada en Git y usa `.env` para valores locales. Para actualizar, ejecuta `GIT_SSH_COMMAND="ssh -i /mnt/pool/stacks/.klinetrix-credentials/klinetrix-deploy -o IdentitiesOnly=yes" git -C /mnt/pool/stacks/klinetrix pull --ff-only origin main` y vuelve a desplegar desde Dockge; antes de una actualización que incluya migraciones, sigue [`DEPLOY.md`](DEPLOY.md). No uses `docker compose down -v` salvo que quieras borrar deliberadamente los datos persistentes.

## Desarrollo

### Backend (con uv)
```bash
cd backend
make venv              # Crear entorno virtual
make requirements      # Instalar dependencias
make unit-tests        # Ejecutar tests
make debug             # Ejecutar con debugpy (puerto 5678)
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

### Desarrollo completo (db + backend + frontend)
```bash
make multidebug        # Inicia PostgreSQL, backend debugger y Next.js dev
```

## Backup y Recuperación

### Crear Backup
```bash
make backup
```

### Restaurar Backup
```bash
openssl enc -d -aes-256-cbc -in backups/db_backup_*.sql.gz.enc \
  -pass pass:YOUR_SECRET_KEY | gunzip > restore.sql

docker exec -i telemed_db psql -U telemed_user telemed_db < restore.sql
```

## Solución de Problemas

### Errores CORS después de actualizar

Si después de actualizar ves errores CORS en la consola del navegador (`ERR_CONNECTION_REFUSED` o `No 'Access-Control-Allow-Origin' header`), el frontend está usando código antiguo compilado en caché:

```bash
cd /mnt/pool/stacks/klinetrix
# Reconstruye el frontend sin caché
docker compose --env-file .env build --no-cache frontend
docker compose --env-file .env up -d frontend
# Haz hard refresh en el navegador (Ctrl+Shift+R)
```

### Backend no inicia
```bash
docker logs telemed_backend
```

### Problemas de conexión a base de datos
```bash
docker exec telemed_db pg_isready
```

### Frontend build falla
```bash
docker-compose -f infra/docker-compose.yml up --build frontend
```

### Stripe webhook no funciona
```bash
# Verificar webhook secret en .env
grep STRIPE_WEBHOOK_SECRET .env

# Probar webhook localmente
stripe listen --forward-to localhost:8080/api/v1/payments/webhook
```

### Emails no se envían
```bash
# Verificar API key de SendGrid
grep SENDGRID_API_KEY .env

# Probar servicio de email
curl -X POST http://localhost:8080/api/v1/auth/reset-password \
  -H "Content-Type: application/json" \
  -d '{"email": "test@example.com"}'
```

## Licencia

MIT License - Ver archivo LICENSE para detalles

## Soporte

Para problemas y preguntas:
- **Email**: soporte@klinetrix.es
- **Documentación**: [docs/](docs/)

---

**Construido con ❤️ para profesionales de la salud**
