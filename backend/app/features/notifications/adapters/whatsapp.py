import json
import os
import urllib.error
import urllib.request

from app.features.notifications.domain.delivery import DeliveryError, DeliveryReceipt


class WhatsAppServiceError(RuntimeError):
    def __init__(self, message: str, status_code: int = 503):
        super().__init__(message)
        self.status_code = status_code


_WHATSAPP_OPERATIONS = {
    "connect": ("connect", "POST"),
    "status": ("status", "GET"),
    "session": ("session", "DELETE"),
    "send": ("send", "POST"),
}


def whatsapp_service_request(
    clinic_id: int,
    operation: str,
    method: str | None = None,
    payload: dict | None = None,
    timeout: int = 5,
) -> dict:
    """Call the internal manager using the clinic ID from the trusted envelope."""
    if not isinstance(clinic_id, int) or clinic_id <= 0:
        raise WhatsAppServiceError("Clínica no válida", 400)
    if operation not in _WHATSAPP_OPERATIONS:
        raise WhatsAppServiceError("Operación WhatsApp no válida", 400)

    route, expected_method = _WHATSAPP_OPERATIONS[operation]
    method = method or expected_method
    if method != expected_method:
        raise WhatsAppServiceError("Método WhatsApp no válido", 405)
    api_key = os.getenv("WHATSAPP_API_KEY", "")
    if not api_key:
        raise WhatsAppServiceError("WhatsApp API key no configurada", 503)

    internal_url = os.getenv(
        "WHATSAPP_REMINDER_URL", "http://whatsapp-reminder:3000"
    ).rstrip("/")
    body = json.dumps(payload).encode() if payload is not None else None
    headers = {"X-API-Key": api_key}
    if body is not None:
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(
        f"{internal_url}/api/clinics/{clinic_id}/{route}",
        data=body,
        headers=headers,
        method=method,
    )
    try:
        response = urllib.request.urlopen(request, timeout=timeout)
        try:
            data = json.loads(response.read().decode())
        finally:
            response.close()
        return data if isinstance(data, dict) else {}
    except urllib.error.HTTPError as error:
        try:
            details = json.loads(error.read().decode())
        except Exception:
            details = {}
        message = details.get("error") or "El servicio de WhatsApp rechazó la operación"
        raise WhatsAppServiceError(message, error.code) from error
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise WhatsAppServiceError("Servicio de WhatsApp no disponible", 503) from error
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise WhatsAppServiceError("Respuesta inválida del servicio de WhatsApp", 502) from error


def send_whatsapp_result(clinic_id: int, phone: str, text: str) -> dict:
    """Send using the internal WhatsApp manager and return provider diagnostics."""
    if not phone:
        return {"ok": False, "error": "El paciente no tiene teléfono.", "status_code": 422}
    digits = "".join(character for character in phone if character.isdigit())
    if len(digits) == 9:
        digits = "34" + digits
    try:
        response = whatsapp_service_request(
            clinic_id,
            "send",
            payload={"telefono": digits, "texto": text},
            timeout=120,
        )
        if response.get("ok") is True:
            return {"ok": True, "sender": response.get("sender")}
        return {"ok": False, "error": "WhatsApp no confirmó el envío.", "status_code": 502}
    except WhatsAppServiceError as error:
        return {"ok": False, "error": str(error), "status_code": error.status_code}


def send_whatsapp(clinic_id: int, phone: str, text: str) -> bool:
    return send_whatsapp_result(clinic_id, phone, text).get("ok") is True


class WhatsAppDeliveryAdapter:
    def send(
        self,
        *,
        tenant_id: str,
        recipient: dict[str, str],
        template_key: str,
        payload: dict,
    ) -> DeliveryReceipt:
        del template_key
        phone = recipient.get("phone")
        message = payload.get("message")
        try:
            clinic_id = int(tenant_id)
        except (TypeError, ValueError) as error:
            raise DeliveryError("tenant_id_invalid", retryable=False) from error
        if not phone or not message:
            raise DeliveryError("delivery_payload_invalid", retryable=False)

        result = send_whatsapp_result(clinic_id, phone, message)
        if result.get("ok") is not True:
            status_code = int(result.get("status_code") or 502)
            retryable = status_code in (408, 409, 425, 429) or status_code >= 500
            raise DeliveryError(f"whatsapp_http_{status_code}", retryable=retryable)
        return DeliveryReceipt(provider="whatsapp", sender=result.get("sender"))