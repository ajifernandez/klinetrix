from typing import Protocol

from app.features.notifications.domain.delivery import DeliveryReceipt


class DeliveryProvider(Protocol):
    def send(
        self,
        *,
        tenant_id: str,
        recipient: dict[str, str],
        template_key: str,
        payload: dict,
    ) -> DeliveryReceipt: ...


class SmsProvider(Protocol):
    """Port for a future SMS provider; no provider is enabled by this feature."""

    def send(self, *, phone: str, message: str) -> DeliveryReceipt: ...