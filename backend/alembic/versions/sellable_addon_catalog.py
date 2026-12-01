"""Align existing add-on rows with the released commercial catalog.

Revision ID: sellable_addon_catalog
Revises: add_support_access_audit
Create Date: 2026-12-01
"""
from alembic import op
import sqlalchemy as sa


revision = "sellable_addon_catalog"
down_revision = "add_support_access_audit"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())
    if "addons" not in tables:
        return

    addons = sa.table(
        "addons",
        sa.column("code", sa.String()),
        sa.column("name", sa.String()),
        sa.column("description", sa.Text()),
        sa.column("pricing_model", sa.String()),
        sa.column("is_active", sa.Boolean()),
        sa.column("released", sa.Boolean()),
    )
    catalog = {
        "whatsapp_reminders": (
            "Recordatorios por WhatsApp",
            "Recordatorios automatizados desde una cuenta vinculada por QR. Usa automatización de WhatsApp Web, no la API oficial de Meta; incluye un bono mensual de mensajes.",
            None,
        ),
        "video_consultation": (
            "Videoconsulta",
            "Videollamadas integradas con Jitsi. Disponible para venta y prueba solo después de validar audio, vídeo y reconexión desde redes externas.",
            False,
        ),
        "lab_integration": (
            "Resultados de laboratorio",
            "Carga manual de resultados y recepción mediante API por clave de clínica. No incluye conectores preconfigurados con laboratorios.",
            None,
        ),
        "medical_imaging": (
            "Adjuntos de imagen clínica",
            "Almacenamiento y visualización básica de imágenes PNG, JPG y WebP de hasta 4 MB. No es un PACS ni un visor DICOM.",
            None,
        ),
        "calendar_sync": (
            "Calendario iCal privado",
            "Feed iCal privado y unidireccional de la agenda del profesional. No sincroniza cambios desde Google Calendar.",
            None,
        ),
        "e_signature": (
            "Firma electrónica (en desarrollo)",
            "Pendiente de implementación y revisión jurídica. No se ofrece como firma cualificada ni se garantiza validez legal.",
            False,
        ),
        "fhir_export": (
            "Exportación FHIR R4",
            "Exportación unidireccional de datos clínicos en un Bundle FHIR R4. La compatibilidad con un sistema receptor concreto no está garantizada.",
            None,
        ),
    }
    for code, (name, description, released) in catalog.items():
        values = {"name": name, "description": description}
        if code == "calendar_sync":
            values["pricing_model"] = "flat"
        if released is not None:
            values["released"] = released
        bind.execute(sa.update(addons).where(addons.c.code == code).values(**values))

    retired = ("insurer_gateway", "signature_pad", "patient_invoicing")
    bind.execute(
        sa.update(addons)
        .where(addons.c.code.in_(retired))
        .values(is_active=False, released=False)
    )

    if "clinic_addons" in tables:
        clinic_addons = sa.table(
            "clinic_addons",
            sa.column("addon_code", sa.String()),
            sa.column("enabled", sa.Boolean()),
        )
        bind.execute(
            sa.update(clinic_addons)
            .where(clinic_addons.c.addon_code.in_((*retired, "video_consultation")))
            .values(enabled=False)
        )


def downgrade() -> None:
    # Catalog retirement and copy corrections are intentional data changes;
    # restoring old claims or enabling unsupported products would be unsafe.
    pass