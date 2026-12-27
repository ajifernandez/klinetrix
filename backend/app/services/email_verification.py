import hashlib
import logging
import secrets


EMAIL_VERIFICATION_TOKEN_EXPIRE_HOURS = 24


def generate_email_verification_token() -> str:
    return secrets.token_urlsafe(32)


def hash_email_verification_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def send_email_verification_email(
    user_id: int,
    email: str,
    name: str,
    token: str,
    language: str = "es",
) -> None:
    try:
        from app.services.email import get_email_service

        service = get_email_service()
        if hasattr(service, "send_email_verification_email"):
            service.send_email_verification_email(email, name, token, language=language)
        else:
            logging.getLogger(__name__).warning(
                "Email service cannot send verification emails; verification for user %s not delivered",
                user_id,
            )
    except Exception:  # noqa: BLE001
        logging.getLogger(__name__).exception("Email verification message failed for user %s", user_id)