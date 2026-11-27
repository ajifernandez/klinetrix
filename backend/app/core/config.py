import os
from functools import lru_cache


class Settings:
    """Centralized settings with validation. Fails fast if required secrets are missing."""

    # Environment
    ENV: str = os.getenv("ENV", "development")

    # Database
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL", "postgresql://telemed_user:password@localhost:5432/telemed_db"
    )

    # Security - REQUIRED in production
    SECRET_KEY: str
    ENCRYPTION_KEY: str

    # JWT
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))
    REFRESH_TOKEN_EXPIRE_DAYS: int = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))

    # Auto create tables on startup (safe, unlike RESET_DB)
    AUTO_CREATE_TABLES: bool = os.getenv("AUTO_CREATE_TABLES", "1") == "1"

    # Demo seed
    SEED_DEMO_DATA: bool = os.getenv("SEED_DEMO_DATA", "0") == "1"
    PUBLIC_APP_URL: str = os.getenv(
        "PUBLIC_APP_URL", os.getenv("FRONTEND_BASE_URL", "http://localhost:3000")
    ).rstrip("/")

    # Redis (optional — for rate limiting, webhook idempotency, RGPD tokens)
    REDIS_URL: str = ""

    # Cloudflare Turnstile (optional — CAPTCHA invisible para signup)
    TURNSTILE_SITE_KEY: str = ""
    TURNSTILE_SECRET_KEY: str = ""

    # CORS origins (comma-separated)
    CORS_ORIGINS: list

    def __init__(self):
        self.SECRET_KEY = os.getenv("SECRET_KEY", "")
        self.ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY", "")
        self.REDIS_URL = os.getenv("REDIS_URL", "")
        self.TURNSTILE_SITE_KEY = os.getenv("TURNSTILE_SITE_KEY", "")
        self.TURNSTILE_SECRET_KEY = os.getenv("TURNSTILE_SECRET_KEY", "")
        cors_raw = os.getenv(
            "CORS_ORIGINS",
            "http://localhost,http://localhost:3000,http://localhost:8080,"
            "http://192.168.1.136:8080,http://192.168.1.136,https://yourdomain.com"
        )
        self.CORS_ORIGINS = [o.strip() for o in cors_raw.split(",") if o.strip()]
        self._validate_required()

    def _validate_required(self):
        """Fail fast if required secrets are missing or look like defaults."""
        errors = []
        if not self.SECRET_KEY:
            errors.append("SECRET_KEY is not set. Generate one with: openssl rand -hex 32")
        elif "your-secret-key" in self.SECRET_KEY or "CHANGE_ME" in self.SECRET_KEY:
            errors.append("SECRET_KEY has a default/placeholder value. Set a real secret.")

        if not self.ENCRYPTION_KEY:
            errors.append(
                "ENCRYPTION_KEY is not set. Generate one with: "
                "python3 -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'"
            )
        elif "CHANGE_ME" in self.ENCRYPTION_KEY:
            errors.append("ENCRYPTION_KEY has a placeholder value. Set a real key.")

        if self.ENV == "production":
            if self.SECRET_KEY and len(self.SECRET_KEY) < 32:
                errors.append("SECRET_KEY must be at least 32 characters in production (openssl rand -hex 32).")
            # fail closed: no silent fallback to dev email (tokens in logs) or the fake Stripe gateway
            from app.services.email import email_provider_ready

            if not email_provider_ready():
                errors.append("No real email provider configured (EMAIL_PROVIDER + POSTMARK_SERVER_TOKEN / SMTP_* / SENDGRID_API_KEY).")
            key = os.getenv("STRIPE_SECRET_KEY", "")
            if not key.startswith(("sk_live_", "sk_test_")) or "placeholder" in key.lower():
                errors.append("STRIPE_SECRET_KEY is missing or a placeholder; payments would be simulated.")

        if errors:
            raise RuntimeError(
                "Missing or invalid required secrets:\n"
                + "\n".join(f"  - {e}" for e in errors)
            )


@lru_cache()
def get_settings() -> Settings:
    return Settings()
