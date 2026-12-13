from dataclasses import dataclass
from typing import Any, Literal


NotificationChannel = Literal["email", "whatsapp"]


@dataclass(frozen=True)
class DeliveryCommand:
    channel: NotificationChannel
    recipient: dict[str, str]
    template_key: str
    payload: dict[str, Any]


@dataclass(frozen=True)
class DeliveryReceipt:
    provider: str
    provider_message_id: str | None = None
    sender: dict[str, Any] | None = None


class DeliveryError(RuntimeError):
    def __init__(self, error_code: str, *, retryable: bool):
        super().__init__(error_code)
        self.error_code = error_code[:64]
        self.retryable = retryable