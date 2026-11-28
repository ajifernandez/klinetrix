from fastapi import APIRouter

from app.api.admin import router as admin_router
from app.api.auth import router as auth_router
from app.api.memberships import router as memberships_router
from app.api.billing import router as billing_router
from app.api.consultations import router as consultations_router
from app.api.doctor import router as doctor_router
from app.api.financial import router as financial_router
from app.api.payments import router as payments_router
from app.api.rgpd import router as rgpd_router
from app.api.video import router as video_router
from app.api.templates import router as templates_router
from app.api.pdf_clinica import router as pdf_router
from app.api.monitoring import router as monitoring_router
from app.api.prescriptions import router as prescriptions_router
from app.api.waiting_room import public_router as waiting_room_public_router
from app.api.waiting_room import router as waiting_room_router
from app.api.impersonation import router as impersonation_router

from app.api.addons import router as addons_router
from app.api.clinic import router as clinic_router
from app.api.platform import router as platform_router
from app.api.agenda import router as agenda_router
from app.api.documents import router as documents_router
from app.api.portal import router as portal_router
from app.api.labs import router as labs_router
from app.api.leads import admin_router as leads_admin_router
from app.api.leads import public_router as leads_public_router
from app.api.signup import router as signup_router
from app.api.whatsapp_bulk import router as whatsapp_bulk_router
from app.api.imaging import router as imaging_router
from app.api.calendar_sync import router as calendar_sync_router
from app.api.fhir_export import router as fhir_export_router
from app.api.webhooks import router as webhooks_router
from app.api.support import router as support_router
from app.api.version import router as version_router
from app.core.permissions import require_addon
from fastapi import Depends

api_router = APIRouter()

api_router.include_router(version_router, tags=["version"])
api_router.include_router(auth_router, prefix="/auth", tags=["authentication"])
api_router.include_router(memberships_router, tags=["memberships"])
api_router.include_router(admin_router, prefix="/admin", tags=["admin"])
api_router.include_router(billing_router, prefix="/billing", tags=["billing"])
api_router.include_router(consultations_router, prefix="/consultations", tags=["consultations"])
api_router.include_router(doctor_router, prefix="/doctor", tags=["doctor"])
api_router.include_router(financial_router, prefix="/financial", tags=["financial"])
api_router.include_router(payments_router, prefix="/payments", tags=["payments"])
api_router.include_router(rgpd_router, prefix="/rgpd", tags=["rgpd"])
api_router.include_router(monitoring_router, prefix="/monitoring", tags=["monitoring"])
api_router.include_router(prescriptions_router, prefix="/prescriptions", tags=["prescriptions"])
# Add-on gated modules: waiting room and video (online booking is gated inside consultations.py)
api_router.include_router(waiting_room_router, tags=["waiting-room"],
                          dependencies=[Depends(require_addon("waiting_room"))])
api_router.include_router(waiting_room_public_router, tags=["waiting-room"])  # patient link token
api_router.include_router(video_router, prefix="/video", tags=["video"],
                          dependencies=[Depends(require_addon("video_consultation"))])
api_router.include_router(templates_router, prefix="/templates", tags=["templates"])
api_router.include_router(pdf_router, prefix="/pdf", tags=["pdf"])
api_router.include_router(impersonation_router, prefix="/impersonation", tags=["impersonation"])
api_router.include_router(clinic_router, prefix="/clinic", tags=["clinic"])
api_router.include_router(platform_router, prefix="/platform", tags=["platform"])
api_router.include_router(addons_router, prefix="/addons", tags=["addons"])
api_router.include_router(agenda_router, prefix="/agenda", tags=["agenda"])
api_router.include_router(documents_router, prefix="/documents", tags=["documents"])
# Portal link/verify routes are public and apply their own tenant add-on checks;
# authenticated patient-data routes gate the add-on in current_patient.
api_router.include_router(portal_router, prefix="/portal", tags=["patient-portal"])
api_router.include_router(labs_router, prefix="/labs", tags=["labs"])
api_router.include_router(imaging_router, prefix="/imaging", tags=["imaging"],
                          dependencies=[Depends(require_addon("medical_imaging"))])
api_router.include_router(signup_router, prefix="/public", tags=["public"])
api_router.include_router(leads_public_router, prefix="/public", tags=["public"])
api_router.include_router(leads_admin_router, prefix="/platform", tags=["platform"])
api_router.include_router(whatsapp_bulk_router, prefix="/addons", tags=["addons"],
                          dependencies=[Depends(require_addon("whatsapp_reminders"))])
api_router.include_router(calendar_sync_router, prefix="/calendar-sync", tags=["calendar-sync"])
api_router.include_router(fhir_export_router, prefix="/fhir-export", tags=["fhir-export"],
                          dependencies=[Depends(require_addon("fhir_export"))])
# Public webhooks — no JWT auth, each protected by its own secret/signature
api_router.include_router(webhooks_router, tags=["webhooks"])
api_router.include_router(support_router, tags=["support"])
