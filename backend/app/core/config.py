import os
from functools import lru_cache


class Settings:
    """Centralized settings with validation. Fails fast if required secrets are missing."""

    # Environment
    ENV: str = os.getenv("ENV", "development")
    SELF_SIGNUP: bool = os.getenv("SELF_SIGNUP", "1") == "1"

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

    # Jitsi is the development fallback; production defaults to disabled unless configured.
    VIDEO_PROVIDER: str = "disabled" if os.getenv("ENV", "development") == "production" else "jitsi"
    LIVEKIT_INTERNAL_URL: str = "http://livekit:7880"
    LIVEKIT_PUBLIC_URL: str = ""
    LIVEKIT_API_KEY: str = ""
    LIVEKIT_API_SECRET: str = ""
    LIVEKIT_TOKEN_TTL_MINUTES: int = 5

    # Cloudflare Turnstile (required by the public beta Compose configuration)
    TURNSTILE_SITE_KEY: str = ""
    TURNSTILE_SECRET_KEY: str = ""
    TURNSTILE_REQUIRED: bool = False
    PAYMENTS_ENABLED: bool = True

    # CORS origins (comma-separated)
    CORS_ORIGINS: list

    def __init__(self):
        self.ENV = os.getenv("ENV", type(self).ENV).strip().lower()
        self.SELF_SIGNUP = os.getenv("SELF_SIGNUP", "1") == "1"
        self.SECRET_KEY = os.getenv("SECRET_KEY", "")
        self.ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY", "")
        self.REDIS_URL = os.getenv("REDIS_URL", "")
        video_default = "disabled" if self.ENV == "production" else "jitsi"
        self.VIDEO_PROVIDER = os.getenv("VIDEO_PROVIDER", video_default).strip().lower()
        self.LIVEKIT_INTERNAL_URL = os.getenv("LIVEKIT_INTERNAL_URL", "http://livekit:7880").rstrip("/")
        self.LIVEKIT_PUBLIC_URL = os.getenv("LIVEKIT_PUBLIC_URL", "").rstrip("/")
        self.LIVEKIT_API_KEY = os.getenv("LIVEKIT_API_KEY", "")
        self.LIVEKIT_API_SECRET = os.getenv("LIVEKIT_API_SECRET", "")
        self.LIVEKIT_TOKEN_TTL_MINUTES = int(os.getenv("LIVEKIT_TOKEN_TTL_MINUTES", "5"))
        self.TURNSTILE_SITE_KEY = os.getenv("TURNSTILE_SITE_KEY", "")
        self.TURNSTILE_SECRET_KEY = os.getenv("TURNSTILE_SECRET_KEY", "")
        self.TURNSTILE_REQUIRED = os.getenv("TURNSTILE_REQUIRED", "0") == "1"
        self.PAYMENTS_ENABLED = os.getenv("PAYMENTS_ENABLED", "1") == "1"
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
        if self.VIDEO_PROVIDER not in {"jitsi", "livekit", "disabled"}:
            errors.append("VIDEO_PROVIDER must be one of: jitsi, livekit, disabled.")
        if not 5 <= self.LIVEKIT_TOKEN_TTL_MINUTES <= 60:
            errors.append("LIVEKIT_TOKEN_TTL_MINUTES must be between 5 and 60.")
        if self.VIDEO_PROVIDER == "livekit":
            if not self.LIVEKIT_PUBLIC_URL.startswith("wss://"):
                errors.append("LIVEKIT_PUBLIC_URL must be a public wss:// URL when VIDEO_PROVIDER=livekit.")
            if (
                not self.LIVEKIT_API_KEY
                or not self.LIVEKIT_API_SECRET
                or "CHANGE_ME" in self.LIVEKIT_API_KEY
                or "CHANGE_ME" in self.LIVEKIT_API_SECRET
                or "your-secret" in self.LIVEKIT_API_SECRET.lower()
            ):
                errors.append("LIVEKIT_API_KEY and LIVEKIT_API_SECRET are required when VIDEO_PROVIDER=livekit.")
            elif len(self.LIVEKIT_API_SECRET) < 32:
                errors.append("LIVEKIT_API_SECRET must contain at least 32 characters when VIDEO_PROVIDER=livekit.")
            if not self.LIVEKIT_INTERNAL_URL.startswith(("http://", "https://")):
                errors.append("LIVEKIT_INTERNAL_URL must be an internal HTTP(S) URL.")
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
                errors.append("A real, explicitly selected email provider and a configured sender are required in production.")
            turnstile_placeholders = ("your_", "change_me", "placeholder", "example")
            site_key_configured = bool(self.TURNSTILE_SITE_KEY) and not any(
                value in self.TURNSTILE_SITE_KEY.lower() for value in turnstile_placeholders
            )
            secret_key_configured = bool(self.TURNSTILE_SECRET_KEY) and not any(
                value in self.TURNSTILE_SECRET_KEY.lower() for value in turnstile_placeholders
            )
            if self.SELF_SIGNUP:
                if not site_key_configured or not secret_key_configured:
                    errors.append("TURNSTILE_SITE_KEY and TURNSTILE_SECRET_KEY are required for public signup in production.")
            elif (self.TURNSTILE_SITE_KEY or self.TURNSTILE_SECRET_KEY) and not (
                site_key_configured and secret_key_configured
            ):
                errors.append("TURNSTILE_SITE_KEY and TURNSTILE_SECRET_KEY must be configured together.")
            key = os.getenv("STRIPE_SECRET_KEY", "")
            if self.PAYMENTS_ENABLED and (not key.startswith("sk_test_") or "placeholder" in key.lower()):
                errors.append("PAYMENTS_ENABLED requires a valid Stripe test-mode secret key (sk_test_...).")
            elif key.startswith("sk_live_"):
                errors.append("Live Stripe keys are prohibited in this beta deployment.")

        if errors:
            raise RuntimeError(
                "Missing or invalid required secrets:\n"
                + "\n".join(f"  - {e}" for e in errors)
            )


@lru_cache()
def get_settings() -> Settings:
    return Settings()
