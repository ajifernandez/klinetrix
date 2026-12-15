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
# 1. Clonar el repositorio privado (usa Git Credential Manager o GitHub CLI; no pongas PATs en la URL)
git clone https://github.com/ajifernandez/klinetrix.git
cd klinetrix

# 2. Generar secrets y archivo .env
make setup

# 3. Verificar requisitos del sistema
make check

# 4. Editar .env con tus API keys
nano .env
# Requeridos: STRIPE_SECRET_KEY, STRIPE_WEBHOOK_SECRET, SENDGRID_API_KEY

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

Si usas [Dockge](https://github.com/louislam/dockge) en tu servidor (TrueNAS, Ubuntu, etc.), puedes gestionar Klinetrix junto a tus otros servicios. El despliegue se hace directamente desde el repositorio GitHub privado.

### Paso 1: Configurar autenticación de lectura en Git

Usa Git Credential Manager, GitHub CLI o una deploy key de solo lectura configurada en el servidor. No incrustes un PAT en la URL de clonación, en scripts ni en el historial del shell:

1. Autentica Git Credential Manager o `gh auth login` con una cuenta autorizada.
2. Clona `https://github.com/ajifernandez/klinetrix.git` después de configurar la credencial.

### Paso 2: Clonar el repositorio en tu servidor

```bash
# SSH a tu servidor TrueNAS
ssh root@tu-servidor

# Clona el repositorio en la carpeta de stacks de Dockge
mkdir -p /mnt/pool/stacks/telemed
cd /mnt/pool/stacks/telemed
git clone https://github.com/ajifernandez/klinetrix.git .
```

### Paso 3: Configurar variables de entorno

Copia el archivo de ejemplo y edítalo con tus claves:

```bash
cp .env.dockge.example .env  # y rellena los secretos (make setup los genera)
nano .env
```

Las variables **obligatorias** son:

| Variable | Descripción |
|----------|-------------|
| `SECRET_KEY` | Clave secreta para JWT (genera con `python -c "import secrets; print(secrets.token_hex(32))"`) |
| `ENCRYPTION_KEY` | Clave Fernet para campos PII (genera con `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`) |
| `POSTGRES_PASSWORD` | Contraseña de la base de datos |
| `STRIPE_SECRET_KEY` | API key de Stripe |
| `STRIPE_PUBLISHABLE_KEY` | API key pública de Stripe |
| `JITSI_DOMAIN` | Opcional: dominio del servidor Jitsi para pruebas internas de soporte |

El resto de variables tienen valores por defecto en `.env.dockge`. Consulta ese archivo para ver todas las opciones.

### Paso 4: Arrancar desde Dockge

1. Abre la UI de Dockge: `http://tu-servidor:5001`
2. El stack técnico `telemed` aparecerá automáticamente (Dockge detecta `compose.yaml`)
3. Haz clic en **Compose Again** para arrancar todos los servicios
4. Espera a que los contenedores se construyan (primera vez tarda ~5 min)

### Acceder a la plataforma

- **Frontend + API**: `http://tu-servidor:8080`
- **Jitsi (pruebas internas de soporte)**: `http://tu-servidor:8888`
- **Dockge UI**: `http://tu-servidor:5001`

> **Puertos necesarios:** 8080 (web). Los puertos de Jitsi solo son necesarios si el equipo interno habilita pruebas de video.

### Actualizar a la última versión

Despliega solo cambios integrados en `main`. Sigue [`DEPLOY.md`](DEPLOY.md), que incluye revisión del checkout de Dockge, backup previo a migraciones y actualización del backend, schedulers, workers de eventos/notificaciones y RabbitMQ. No uses `git pull` ni `update-dockge.sh` para el despliegue: el checkout puede contener configuración local y el script puede sobrescribirla.

> **Nota:** Los datos de la base de datos (`postgres_data`), Redis (`redis_data`), RabbitMQ (`rabbitmq_data`) y la configuración de Jitsi (`prosody_config`) se conservan entre actualizaciones.
>
> **Importante:** Después de actualizar, haz un **hard refresh** en el navegador (Ctrl+Shift+R o Ctrl+F5) para limpiar la caché del frontend antiguo. Si ves errores CORS después de actualizar, reconstruye el frontend sin caché:
>
> ```bash
> cd /mnt/pool/stacks/telemed
> sudo docker compose build --no-cache frontend
> sudo docker compose up -d frontend
> ```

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
cd /mnt/pool/stacks/telemed
# Reconstruye el frontend sin caché
sudo docker compose build --no-cache frontend
sudo docker compose up -d frontend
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
