"""Calendar sync add-on: private iCal feed per user.

Gated at router level — returns 402 immediately if the clinic hasn't
purchased the add-on, without executing any endpoint logic.
"""
import secrets

from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.features.identity.dependencies import get_current_user
from app.core.permissions import clinic_has_addon, require_addon, require_perm
from app.db.session import get_db
from app.models.consultation import Consultation
from app.models.membership import ClinicMembership
from app.models.user import User

router = APIRouter()
ADDON = "calendar_sync"

INACTIVE = {"cancelled", "no_show"}


def _end(c) -> datetime:
    if c.ended_at:
        return c.ended_at
    return c.scheduled_at + timedelta(minutes=c.duration_minutes or 30)


# ─── Authenticated endpoints ────────────────────────────────────────────────


@router.get("/ical-link")
def ical_link(user=Depends(require_addon(ADDON)), db: Session = Depends(get_db)):
    """Return the secret iCal URL for the current user. Creates the token on first call."""
    if not user.ical_token:
        user.ical_token = secrets.token_urlsafe(24)
        db.commit()
    return {"path": f"/api/v1/calendar-sync/ical/{user.ical_token}.ics"}


@router.post("/ical-link/reset")
def ical_reset(user=Depends(require_addon(ADDON)), db: Session = Depends(get_db)):
    """Rotate the secret URL (revokes every calendar already subscribed)."""
    user.ical_token = None
    db.commit()
    return ical_link(user, db)


# ─── Public-by-token endpoint (calendar apps cannot send auth headers) ───────


@router.get("/ical/{token}.ics")
def ical_feed(token: str, db: Session = Depends(get_db)):
    """Public by secret token: own appointments, -30d .. +180d."""
    membership = (
        db.query(ClinicMembership)
        .join(User, User.id == ClinicMembership.user_id)
        .filter(
            ClinicMembership.ical_token == token,
            ClinicMembership.status == "active",
            User.is_active.is_(True),
        )
        .first()
        if len(token) >= 20 else None
    )
    if not membership or not clinic_has_addon(db, membership.clinic_id, ADDON):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    now = datetime.utcnow()
    q = db.query(Consultation).options(joinedload(Consultation.patient)).filter(
        Consultation.clinic_id == membership.clinic_id,
        Consultation.scheduled_at >= now - timedelta(days=30),
        Consultation.scheduled_at <= now + timedelta(days=180),
        Consultation.status.notin_(INACTIVE),
        Consultation.doctor_id == membership.user_id,
        Consultation.consultation_type != "video",
    )
    esc = lambda s: (s or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")  # noqa: E731
    f = lambda d: d.strftime("%Y%m%dT%H%M%SZ")  # noqa: E731
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:-//{get_settings().APP_BRAND_NAME}//Agenda//ES",
        "CALSCALE:GREGORIAN",
        f"X-WR-CALNAME:Agenda {get_settings().APP_BRAND_NAME}",
    ]
    for c in q.order_by(Consultation.scheduled_at).all():
        lines += [
            "BEGIN:VEVENT",
            f"UID:consulta-{c.id}@telemed",
            f"DTSTAMP:{f(now)}",
            f"DTSTART:{f(c.scheduled_at)}",
            f"DTEND:{f(_end(c))}",
            f"SUMMARY:{esc((c.patient.full_name if c.patient else 'Paciente'))} — {esc(c.specialty)}",
            f"DESCRIPTION:{esc(c.reason_for_visit)}",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return Response("\r\n".join(lines) + "\r\n", media_type="text/calendar; charset=utf-8")
