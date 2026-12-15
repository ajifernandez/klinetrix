from datetime import date, datetime
from decimal import Decimal

from app.core.localization import (
    format_currency,
    format_date,
    format_datetime,
    format_number,
    normalize_language,
)
from app.services.email_templates import booking_verification, patient_invoice


def test_language_normalization_and_locale_aware_formats():
    assert normalize_language("en") == "en"
    assert normalize_language("fr") == "es"
    assert format_date(date(2026, 12, 15), "en") == "15 December 2026"
    assert format_datetime(datetime(2026, 12, 15, 9, 30), "en") == "15 December 2026 at 09:30"
    assert format_number(Decimal("1234.50"), "en") == "1,234.5"
    assert format_number(Decimal("1234.50"), "es") == "1.234,5"
    assert format_currency(Decimal("1234.50"), "EUR", "en") == "€1,234.50"
    assert format_currency(Decimal("1234.50"), "EUR", "es") == "1.234,50 €"


def test_patient_email_templates_render_english_or_default_spanish():
    english = booking_verification(
        "Demo Clinic",
        "Alex Patient",
        "General medicine",
        "15 December 2026 at 09:30",
        "https://example.test/confirm",
        language="en",
    )
    spanish = booking_verification(
        "Clínica Demo",
        "Paciente de prueba",
        "Medicina general",
        "15 de diciembre de 2026 a las 09:30",
        "https://example.test/confirm",
    )
    invoice = patient_invoice(
        "Demo Clinic", "Alex Patient", "INV-1", 1234.5, language="en"
    )

    assert '<html lang="en">' in english
    assert "Confirm your appointment" in english
    assert "Appointment confirmation" not in english
    assert '<html lang="es">' in spanish
    assert "Confirma tu cita" in spanish
    assert "€1,234.50" in invoice
    assert "Invoice INV-1" in invoice