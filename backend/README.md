# Klinetrix — Backend para gestión clínica presencial

## Development Setup

### Prerequisites
- Python 3.11+
- uv (Python package manager)
- PostgreSQL (running in Docker)

### Quick Start

```bash
# 1. Create virtual environment
make venv

# 2. Activate virtual environment
source .venv/bin/activate

# 3. Install dependencies
make requirements

# 4. Install test dependencies
make requirements-test

# 5. Run linting
make lint

# 6. Run tests
make unit-tests
```

### One-Command Setup

```bash
# Run these commands from the repository root
make setup
make requirements
make requirements-frontend
make requirements-test
```

## Development Commands

```bash
# Virtual environment
make venv                    # Create .venv with uv
make requirements           # Install dependencies
make requirements-test      # Install test dependencies

# Code quality
make lint                   # Run flake8, black, isort
make unit-tests            # Run pytest with coverage

# Database
alembic upgrade head        # Run migrations
alembic revision --autogenerate -m "description"  # Create migration
```

## Project Structure

```
backend/
├── app/
│   ├── api/               # API endpoints
│   │   ├── auth.py        # Authentication endpoints
│   │   ├── payments.py    # Stripe webhooks
│   │   ├── video.py       # Internal-only video testing (support access)
│   │   └── api_v1.py      # API router
│   ├── core/              # Security and config
│   │   ├── config.py      # Settings
│   │   └── security.py    # JWT, password hashing
│   ├── db/                # Database session
│   │   └── session.py     # SQLAlchemy session
│   ├── models/            # SQLAlchemy models
│   │   ├── user.py        # User model
│   │   └── consultation.py # Consultation, Payment models
│   ├── schemas/           # Pydantic schemas
│   │   ├── user.py        # User schemas
│   │   └── consultation.py # Consultation schemas
│   ├── services/          # Business logic
│   │   └── email.py       # SendGrid service
│   └── main.py            # FastAPI app
├── tests/                 # Test files
├── alembic/               # Database migrations
├── pyproject.toml         # Project configuration
└── requirements.txt        # Legacy requirements
```

## Environment Variables

```bash
# Database
DATABASE_URL=postgresql://user:pass@localhost/db

# Security
SECRET_KEY=your-secret-key
ENCRYPTION_KEY=your-encryption-key

# Stripe
STRIPE_SECRET_KEY=sk_test_...
STRIPE_WEBHOOK_SECRET=whsec_...

# SendGrid
SENDGRID_API_KEY=SG....
APP_BRAND_NAME=Klinetrix
APP_PUBLIC_DOMAIN=https://klinetrix.es
PUBLIC_APP_URL=https://klinetrix.es
APP_LEGAL_NAME=Agustín Jiménez Fernández
APP_LEGAL_TAX_ID=74719636L
APP_LEGAL_ADDRESS=Calle Plasencia 1, 4A
APP_LEGAL_POSTAL_CODE=18600
APP_LEGAL_CITY=Motril
APP_LEGAL_EMAIL=facturacion@klinetrix.es
PLATFORM_INFO_EMAIL=noreply@klinetrix.es
PLATFORM_BILLING_EMAIL=facturacion@klinetrix.es
FROM_NAME=Klinetrix
SENDGRID_FROM_EMAIL=facturacion@klinetrix.es

# Jitsi provider for internal support testing only; not available to clinics/patients
JITSI_DOMAIN=meet.yourdomain.com
```

## Running Locally

```bash
# Run from the repository root. Infrastructure ports are bound to 127.0.0.1.
make pfw
make run
```

`make run` starts the backend and frontend in hot-reload mode. Local debugging uses a development email provider, disables payments, and refuses live Stripe keys; use `make debug` to attach a debugger to the backend, or set `WAIT_FOR_DEBUGGER=1` to wait for the IDE. `make pfw` publishes PostgreSQL, Redis, and RabbitMQ only on loopback; configure `.env` first with `make setup`.

## Testing

```bash
# Run unit tests without external services
make unit-tests

# Run integrations with a disposable RabbitMQ container and Stripe sandbox
# Requires Docker and STRIPE_SECRET_KEY=sk_test_... in .env
make integration-tests

# Run specific test file
uv run pytest tests/test_auth.py -v

# Run with coverage
uv run pytest tests/ --cov=app --cov-report=html

# Run type checking
uv run mypy app/
```

## Code Quality

The project uses several tools to maintain code quality:

- **Black**: Code formatting
- **isort**: Import sorting
- **flake8**: Linting
- **mypy**: Type checking
- **pytest**: Testing framework

### Pre-commit Hooks

```bash
# Install pre-commit hooks
uv run pre-commit install

# Run pre-commit on all files
uv run pre-commit run --all-files
```

## API Documentation

When running locally:
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## Database Migrations

`alembic/versions/schema_v1_initial_schema.py` is the current full-schema baseline for an empty database. The former migration history has been squashed; do not run it against an existing database whose `alembic_version` points to a removed revision. Existing installations must be reset or explicitly reconciled first. Keep this baseline stable after deployment and add future schema changes as new revisions.

```bash
# Create new migration
alembic revision --autogenerate -m "Describe schema change"

# Apply migrations
alembic upgrade head

# Reset a disposable database only (schema_v1 drops the full application schema)
alembic downgrade base
```

## Deployment

The backend is deployed using Docker. See the main README for deployment instructions.
