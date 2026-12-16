import os
from functools import lru_cache


DEFAULT_APP_BRAND_NAME = "Klinetrix"
DEFAULT_APP_PUBLIC_DOMAIN = "https://klinetrix.es"
DEFAULT_APP_LEGAL_NAME = "Agustín Jiménez Fernández"
DEFAULT_APP_LEGAL_TAX_ID = "74719636L"
DEFAULT_APP_LEGAL_ADDRESS = "Calle Plasencia 1, 4A"
DEFAULT_APP_LEGAL_POSTAL_CODE = "18600"
DEFAULT_APP_LEGAL_CITY = "Motril"
DEFAULT_PLATFORM_INFO_EMAIL = "noreply@klinetrix.es"
DEFAULT_PLATFORM_BILLING_EMAIL = "facturacion@klinetrix.es"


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
    APP_BRAND_NAME: str = DEFAULT_APP_BRAND_NAME
    APP_PUBLIC_DOMAIN: str = DEFAULT_APP_PUBLIC_DOMAIN
    APP_LEGAL_NAME: str = DEFAULT_APP_LEGAL_NAME
    APP_LEGAL_TAX_ID: str = DEFAULT_APP_LEGAL_TAX_ID
    APP_LEGAL_ADDRESS: str = DEFAULT_APP_LEGAL_ADDRESS
    APP_LEGAL_POSTAL_CODE: str = DEFAULT_APP_LEGAL_POSTAL_CODE
    APP_LEGAL_CITY: str = DEFAULT_APP_LEGAL_CITY
    APP_LEGAL_EMAIL: str = DEFAULT_PLATFORM_BILLING_EMAIL
    PUBLIC_APP_URL: str = os.getenv(
        "PUBLIC_APP_URL", os.getenv("FRONTEND_BASE_URL", DEFAULT_APP_PUBLIC_DOMAIN)
    ).rstrip("/")
    PLATFORM_INFO_EMAIL: str = DEFAULT_PLATFORM_INFO_EMAIL
    PLATFORM_BILLING_EMAIL: str = DEFAULT_PLATFORM_BILLING_EMAIL

    # Redis (optional — for rate limiting, webhook idempotency, RGPD tokens)
    REDIS_URL: str = ""
    GOOGLE_OAUTH_CLIENT_ID: str = ""
    GOOGLE_OAUTH_CLIENT_SECRET: str = ""
    GOOGLE_OAUTH_REDIRECT_URI: str = ""
    POSTMARK_WEBHOOK_USERNAME: str = ""
    POSTMARK_WEBHOOK_PASSWORD: str = ""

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
        self.APP_BRAND_NAME = os.getenv("APP_BRAND_NAME", DEFAULT_APP_BRAND_NAME).strip() or DEFAULT_APP_BRAND_NAME
        self.APP_PUBLIC_DOMAIN = os.getenv("APP_PUBLIC_DOMAIN", DEFAULT_APP_PUBLIC_DOMAIN).strip().rstrip("/")
        self.APP_LEGAL_NAME = os.getenv("APP_LEGAL_NAME", DEFAULT_APP_LEGAL_NAME).strip() or DEFAULT_APP_LEGAL_NAME
        self.APP_LEGAL_TAX_ID = os.getenv("APP_LEGAL_TAX_ID", DEFAULT_APP_LEGAL_TAX_ID).strip() or DEFAULT_APP_LEGAL_TAX_ID
        self.APP_LEGAL_ADDRESS = os.getenv("APP_LEGAL_ADDRESS", DEFAULT_APP_LEGAL_ADDRESS).strip() or DEFAULT_APP_LEGAL_ADDRESS
        self.APP_LEGAL_POSTAL_CODE = os.getenv("APP_LEGAL_POSTAL_CODE", DEFAULT_APP_LEGAL_POSTAL_CODE).strip() or DEFAULT_APP_LEGAL_POSTAL_CODE
        self.APP_LEGAL_CITY = os.getenv("APP_LEGAL_CITY", DEFAULT_APP_LEGAL_CITY).strip() or DEFAULT_APP_LEGAL_CITY
        self.PUBLIC_APP_URL = os.getenv(
            "PUBLIC_APP_URL", os.getenv("FRONTEND_BASE_URL", self.APP_PUBLIC_DOMAIN)
        ).strip().rstrip("/")
        self.PLATFORM_INFO_EMAIL = os.getenv("PLATFORM_INFO_EMAIL", DEFAULT_PLATFORM_INFO_EMAIL).strip()
        self.PLATFORM_BILLING_EMAIL = os.getenv(
            "PLATFORM_BILLING_EMAIL", DEFAULT_PLATFORM_BILLING_EMAIL
        ).strip()
        self.APP_LEGAL_EMAIL = os.getenv("APP_LEGAL_EMAIL", self.PLATFORM_BILLING_EMAIL).strip()
        self.REDIS_URL = os.getenv("REDIS_URL", "")
        self.GOOGLE_OAUTH_CLIENT_ID = os.getenv("GOOGLE_OAUTH_CLIENT_ID", "").strip()
        self.GOOGLE_OAUTH_CLIENT_SECRET = os.getenv("GOOGLE_OAUTH_CLIENT_SECRET", "").strip()
        self.GOOGLE_OAUTH_REDIRECT_URI = os.getenv("GOOGLE_OAUTH_REDIRECT_URI", "").strip()
        self.POSTMARK_WEBHOOK_USERNAME = os.getenv("POSTMARK_WEBHOOK_USERNAME", "").strip()
        self.POSTMARK_WEBHOOK_PASSWORD = os.getenv("POSTMARK_WEBHOOK_PASSWORD", "").strip()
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
            f"http://192.168.1.136:8080,http://192.168.1.136,{DEFAULT_APP_PUBLIC_DOMAIN}"
        )
        self.CORS_ORIGINS = [o.strip() for o in cors_raw.split(",") if o.strip()]
        self._validate_required()

    def _validate_required(self):
        """Fail fast if required secrets are missing or look like defaults."""
        errors = []
        if bool(self.GOOGLE_OAUTH_CLIENT_ID) != bool(self.GOOGLE_OAUTH_CLIENT_SECRET):
            errors.append("GOOGLE_OAUTH_CLIENT_ID and GOOGLE_OAUTH_CLIENT_SECRET must be configured together.")
        if bool(self.POSTMARK_WEBHOOK_USERNAME) != bool(self.POSTMARK_WEBHOOK_PASSWORD):
            errors.append("POSTMARK_WEBHOOK_USERNAME and POSTMARK_WEBHOOK_PASSWORD must be configured together.")
        postmark_enabled = bool(os.getenv("POSTMARK_SERVER_TOKEN", "").strip()) or os.getenv(
            "EMAIL_PROVIDER", ""
        ).strip().lower() == "postmark"
        if self.ENV == "production" and postmark_enabled:
            if not self.POSTMARK_WEBHOOK_USERNAME or not self.POSTMARK_WEBHOOK_PASSWORD:
                errors.append("Postmark Basic Auth credentials are required when Postmark is enabled in production.")
            elif len(self.POSTMARK_WEBHOOK_PASSWORD) < 32 or self.POSTMARK_WEBHOOK_PASSWORD.lower().startswith("change_me"):
                errors.append("POSTMARK_WEBHOOK_PASSWORD must be a high-entropy secret of at least 32 characters.")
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
