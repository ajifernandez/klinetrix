"""Monitoring, health check, and status page API for system observability."""
import json
import os
import urllib.error
import urllib.request
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, text
from sqlalchemy.orm import Session

from app.features.identity.dependencies import get_current_user
from app.core.permissions import clinic_scoped, has_perm
from app.db.session import get_db
from app.features.notifications.domain.models import NotificationDelivery
from app.messaging.heartbeat import read_process_heartbeat
from app.models.consultation import Consultation, ConsultationStatus
from app.models.user import User, Patient
from app.models.clinic import Clinic
from app.models.extras import StatusIncident, WhatsappMessageJob
from app.features.identity.memberships import clinical_membership_filter

router = APIRouter()


def _check_service(name: str, check_fn) -> dict:
    """Run a health check and return a status dict."""
    try:
        ok, detail = check_fn()
        return {"name": name, "status": "operational" if ok else "degraded", "detail": detail}
    except Exception as e:
        return {"name": name, "status": "error", "detail": str(e)}


def _check_whatsapp_service() -> dict:
    """Check the private WhatsApp service without exposing its key or response errors."""
    api_key = os.getenv("WHATSAPP_API_KEY", "").strip()
    if not api_key:
        return {
            "status": "degraded",
            "detail": "No está configurada la credencial interna del servicio WhatsApp.",
        }

    base_url = os.getenv(
        "WHATSAPP_REMINDER_URL", "http://whatsapp-reminder:3000"
    ).rstrip("/")
    request = urllib.request.Request(
        f"{base_url}/api/health",
        headers={"X-API-Key": api_key},
    )
    try:
        with urllib.request.urlopen(request, timeout=3) as response:
            payload = json.loads(response.read().decode())
        if payload.get("status") != "operational":
            return {
                "status": "degraded",
                "detail": "El servicio responde, pero su gestor de sesiones no está listo.",
            }
        return {
            "status": "operational",
            "detail": "Servicio disponible en la red interna.",
        }
    except urllib.error.HTTPError as exc:
        if exc.code == 503:
            return {
                "status": "degraded",
                "detail": "El servicio responde, pero su gestor de sesiones no está listo.",
            }
        return {
            "status": "error",
            "detail": "No se pudo validar la salud del servicio WhatsApp.",
        }
    except Exception:
        return {
            "status": "error",
            "detail": "No se pudo contactar con el servicio WhatsApp.",
        }


@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    """Public health check endpoint."""
    db_healthy = False
    try:
        db.execute(text("SELECT 1"))
        db_healthy = True
    except Exception:
        pass

    return {
        "status": "healthy" if db_healthy else "degraded",
        "timestamp": datetime.utcnow().isoformat(),
        "database": "connected" if db_healthy else "disconnected",
    }


@router.get("/status")
def get_system_status(db: Session = Depends(get_db)):
    """Detailed public status page data — checks all services."""
    services = []

    # Database
    db_ok = False
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        pass
    services.append({"name": "Base de datos", "status": "operational" if db_ok else "error"})

    # Backend (if we're here, it's running)
    services.append({"name": "Backend API", "status": "operational"})

    # Redis
    try:
        from app.services.redis_store import store

        services.append({"name": "Redis", **store.health_status()})
    except Exception:
        services.append({
            "name": "Redis",
            "status": "degraded",
            "detail": "No se pudo comprobar el estado de Redis.",
            "recommendation": "Revisa los registros del backend y la configuración del servicio.",
        })

    # Email (check if provider is configured)
    from app.services.email import email_provider_ready

    email_configured = email_provider_ready()
    services.append({"name": "Email", "status": "operational" if email_configured else "degraded"})

    # Stripe
    stripe_key = os.getenv("STRIPE_SECRET_KEY", "").strip()
    payments_enabled = os.getenv("PAYMENTS_ENABLED", "1").strip() == "1"
    if not payments_enabled:
        stripe_service = {
            "status": "disabled",
            "detail": "Los pagos están desactivados intencionadamente en esta beta; Stripe no procesa cargos.",
            "recommendation": "Para probar pagos, habilita PAYMENTS_ENABLED con una clave de Stripe de prueba.",
        }
    elif not stripe_key:
        stripe_service = {
            "status": "degraded",
            "detail": "Los pagos están activados, pero no hay una clave de Stripe configurada.",
            "recommendation": "Configura una clave de prueba o mantén los pagos desactivados.",
        }
    elif stripe_key.startswith("sk_test_") and "placeholder" not in stripe_key.lower():
        stripe_service = {
            "status": "operational",
            "detail": "Clave de prueba configurada; no se realizan cobros reales. La conectividad no se comprueba aquí.",
        }
    else:
        stripe_service = {
            "status": "degraded",
            "detail": "La configuración de Stripe no es válida para el entorno de pruebas de esta beta.",
            "recommendation": "Usa una clave Stripe de prueba o desactiva los pagos.",
        }
    services.append({"name": "Pagos (Stripe)", **stripe_service})

    # Active incidents (non-resolved)
    active_incidents = db.query(StatusIncident).filter(
        StatusIncident.status != "resolved"
    ).order_by(StatusIncident.started_at.desc()).limit(10).all()

    # Overall status
    has_error = any(s["status"] == "error" for s in services)
    has_active_incident = len(active_incidents) > 0
    if has_error:
        overall = "major_outage"
    elif has_active_incident:
        overall = "degraded"
    else:
        has_degraded = any(s["status"] == "degraded" for s in services)
        overall = "partial_outage" if has_degraded else "operational"

    # Uptime calculation (last 30 days)
    now = datetime.utcnow()
    thirty_days_ago = now - timedelta(days=30)
    total_incidents = db.query(StatusIncident).filter(
        StatusIncident.started_at >= thirty_days_ago,
        StatusIncident.status == "resolved"
    ).all()

    total_downtime_minutes = 0
    for inc in total_incidents:
        if inc.resolved_at:
            total_downtime_minutes += (inc.resolved_at - inc.started_at).total_seconds() / 60

    total_minutes_30d = 30 * 24 * 60
    uptime_pct = round(((total_minutes_30d - total_downtime_minutes) / total_minutes_30d) * 100, 2)
    if uptime_pct < 0:
        uptime_pct = 0.0

    return {
        "overall_status": overall,
        "timestamp": now.isoformat(),
        "services": services,
        "active_incidents": [
            {
                "id": inc.id,
                "title": inc.title,
                "description": inc.description,
                "service": inc.service,
                "severity": inc.severity,
                "status": inc.status,
                "started_at": inc.started_at.isoformat(),
                "updated_at": inc.updated_at.isoformat(),
            }
            for inc in active_incidents
        ],
        "uptime_30d": uptime_pct,
    }


@router.get("/status/whatsapp")
def get_whatsapp_operations_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return global WhatsApp service and queue diagnostics to platform superadmins only."""
    if not current_user.is_superuser:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    from app.services.whatsapp_queue import worker_health_status

    now = datetime.utcnow()
    legacy_counts = dict(
        db.query(WhatsappMessageJob.status, func.count(WhatsappMessageJob.id))
        .group_by(WhatsappMessageJob.status)
        .all()
    )
    delivery_counts = dict(
        db.query(
            NotificationDelivery.status,
            func.count(NotificationDelivery.id),
        )
        .filter(NotificationDelivery.channel == "whatsapp")
        .group_by(NotificationDelivery.status)
        .all()
    )
    legacy_last_success = db.query(func.max(WhatsappMessageJob.sent_at)).scalar()
    delivery_last_success = (
        db.query(func.max(NotificationDelivery.sent_at))
        .filter(
            NotificationDelivery.channel == "whatsapp",
            NotificationDelivery.status == "sent",
        )
        .scalar()
    )
    legacy_last_failure = (
        db.query(func.max(WhatsappMessageJob.updated_at))
        .filter(WhatsappMessageJob.status == "failed")
        .scalar()
    )
    delivery_last_failure = (
        db.query(func.max(NotificationDelivery.updated_at))
        .filter(
            NotificationDelivery.channel == "whatsapp",
            NotificationDelivery.status == "failed",
        )
        .scalar()
    )
    sent_last_24h = (
        db.query(func.count(WhatsappMessageJob.id))
        .filter(
            WhatsappMessageJob.status == "sent",
            WhatsappMessageJob.sent_at >= now - timedelta(hours=24),
        )
        .scalar()
    )
    delivery_sent_last_24h = (
        db.query(func.count(NotificationDelivery.id))
        .filter(
            NotificationDelivery.channel == "whatsapp",
            NotificationDelivery.status == "sent",
            NotificationDelivery.sent_at >= now - timedelta(hours=24),
        )
        .scalar()
    )
    failed_last_24h = (
        db.query(func.count(WhatsappMessageJob.id))
        .filter(
            WhatsappMessageJob.status == "failed",
            WhatsappMessageJob.updated_at >= now - timedelta(hours=24),
        )
        .scalar()
    )
    delivery_failed_last_24h = (
        db.query(func.count(NotificationDelivery.id))
        .filter(
            NotificationDelivery.channel == "whatsapp",
            NotificationDelivery.status == "failed",
            NotificationDelivery.updated_at >= now - timedelta(hours=24),
        )
        .scalar()
    )

    legacy_worker = worker_health_status()
    redis_url = os.getenv("REDIS_URL") or None
    heartbeats = {
        name: read_process_heartbeat(name, redis_url=redis_url)
        for name in (
            "notifications-worker",
            "notification-outcome-consumer",
            "whatsapp-legacy-drainer",
        )
    }
    heartbeat_times = [
        heartbeat.get("last_heartbeat_at")
        for heartbeat in heartbeats.values()
        if heartbeat and heartbeat.get("last_heartbeat_at")
    ]
    active_process = False
    for heartbeat in heartbeats.values():
        if not heartbeat or not heartbeat.get("last_heartbeat_at"):
            continue
        try:
            heartbeat_at = datetime.fromisoformat(
                heartbeat["last_heartbeat_at"].replace("Z", "+00:00")
            ).replace(tzinfo=None)
            if now - heartbeat_at <= timedelta(seconds=120):
                active_process = True
        except (TypeError, ValueError):
            continue
    worker = {
        **legacy_worker,
        "active": active_process or bool(legacy_worker.get("active")),
        "state": "active"
        if active_process or legacy_worker.get("active")
        else "stale",
        "last_heartbeat_at": max(heartbeat_times, default=None)
        or legacy_worker.get("last_heartbeat_at"),
        "processes": {
            name: bool(
                heartbeat
                and heartbeat.get("last_heartbeat_at")
            )
            for name, heartbeat in heartbeats.items()
        },
    }
    last_success_candidates = [
        value for value in (legacy_last_success, delivery_last_success) if value
    ]
    last_failure_candidates = [
        value for value in (legacy_last_failure, delivery_last_failure) if value
    ]
    last_success_at = max(last_success_candidates) if last_success_candidates else None
    last_failure_at = max(last_failure_candidates) if last_failure_candidates else None

    return {
        "service": _check_whatsapp_service(),
        "worker": worker,
        "queue": {
            "queued": legacy_counts.get("queued", 0)
            + delivery_counts.get("queued", 0),
            "processing": legacy_counts.get("processing", 0)
            + delivery_counts.get("processing", 0),
            "failed_last_24h": (failed_last_24h or 0)
            + (delivery_failed_last_24h or 0),
            "sent_last_24h": (sent_last_24h or 0)
            + (delivery_sent_last_24h or 0),
        },
        "last_success_at": last_success_at.isoformat() if last_success_at else None,
        "last_failure_at": last_failure_at.isoformat() if last_failure_at else None,
        "checked_at": now.isoformat(),
    }


@router.get("/status/incidents")
def get_incidents(
    limit: int = 20,
    db: Session = Depends(get_db),
):
    """Public endpoint: list recent incidents (including resolved)."""
    incidents = db.query(StatusIncident).order_by(
        StatusIncident.started_at.desc()
    ).limit(limit).all()

    return [
        {
            "id": inc.id,
            "title": inc.title,
            "description": inc.description,
            "service": inc.service,
            "severity": inc.severity,
            "status": inc.status,
            "started_at": inc.started_at.isoformat(),
            "updated_at": inc.updated_at.isoformat(),
            "resolved_at": inc.resolved_at.isoformat() if inc.resolved_at else None,
        }
        for inc in incidents
    ]


@router.post("/status/incidents")
def create_incident(
    data: dict,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a status incident. Only IT admin / superuser."""
    if current_user.role not in ("it_admin", "superuser"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    inc = StatusIncident(
        title=data.get("title", "Incidente"),
        description=data.get("description", ""),
        service=data.get("service", "all"),
        severity=data.get("severity", "minor"),
        status=data.get("status", "investigating"),
        created_by_id=current_user.id,
    )
    db.add(inc)
    db.commit()
    db.refresh(inc)
    return {"id": inc.id, "message": "Incidente creado"}


@router.patch("/status/incidents/{incident_id}")
def update_incident(
    incident_id: int,
    data: dict,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update a status incident. Only IT admin / superuser."""
    if current_user.role not in ("it_admin", "superuser"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    inc = db.query(StatusIncident).filter(StatusIncident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incidente no encontrado")

    if "status" in data:
        inc.status = data["status"]
    if "description" in data:
        inc.description = data["description"]
    if "severity" in data:
        inc.severity = data["severity"]
    if "title" in data:
        inc.title = data["title"]
    inc.updated_at = datetime.utcnow()

    if data.get("status") == "resolved" and not inc.resolved_at:
        inc.resolved_at = datetime.utcnow()

    db.commit()
    db.refresh(inc)
    return {"id": inc.id, "message": "Incidente actualizado"}


@router.get("/metrics")
def get_metrics(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get system metrics. Admin only."""
    if not has_perm(current_user, "monitoring.view"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    now = datetime.utcnow()
    today = now.date()
    yesterday = today - timedelta(days=1)
    week_ago = today - timedelta(days=7)

    def C():
        return clinic_scoped(db.query(Consultation), Consultation, current_user)

    # Consultation metrics
    consultations_today = C().filter(
        Consultation.scheduled_at >= today
    ).count()

    consultations_completed_today = C().filter(
        Consultation.status == ConsultationStatus.COMPLETED,
        Consultation.ended_at >= today,
    ).count()

    consultations_this_week = C().filter(
        Consultation.scheduled_at >= week_ago
    ).count()

    # Average consultation duration (in minutes) for completed consultations this week
    completed = (
        C()
        .filter(
            Consultation.status == ConsultationStatus.COMPLETED,
            Consultation.started_at >= week_ago,
            Consultation.ended_at.isnot(None),
            Consultation.started_at.isnot(None),
        )
        .all()
    )
    avg_duration = 0
    if completed:
        total_minutes = sum(
            (c.ended_at - c.started_at).total_seconds() / 60
            for c in completed
        )
        avg_duration = round(total_minutes / len(completed), 1)

    # User counts
    from app.models.membership import ClinicMembership

    total_doctors = (
        db.query(ClinicMembership.id)
        .join(User, User.id == ClinicMembership.user_id)
        .filter(
            ClinicMembership.clinic_id == current_user.clinic_id,
            ClinicMembership.status == "active",
            clinical_membership_filter(),
            User.is_active.is_(True),
        )
        .count()
    )

    total_patients = clinic_scoped(db.query(Patient), Patient, current_user).count()

    clinic_query = db.query(Clinic)
    if not current_user.is_superuser:
        clinic_query = clinic_query.filter(Clinic.id == current_user.clinic_id)
    total_clinics = clinic_query.count()
    active_clinics = clinic_query.filter(Clinic.status == "active").count()

    return {
        "timestamp": now.isoformat(),
        "consultations": {
            "today": consultations_today,
            "completed_today": consultations_completed_today,
            "this_week": consultations_this_week,
            "avg_duration_minutes": avg_duration,
        },
        "users": {
            "doctors": total_doctors,
            "patients": total_patients,
        },
        "clinics": {
            "total": total_clinics,
            "active": active_clinics,
        },
    }


@router.get("/usage/summary")
def get_usage_summary(
    days: int = 30,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get usage summary for the last N days. Admin only."""
    if not has_perm(current_user, "monitoring.view"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    since = datetime.utcnow() - timedelta(days=days)

    # Status breakdown
    status_counts = {}
    for s in ConsultationStatus:
        count = clinic_scoped(db.query(Consultation), Consultation, current_user).filter(
            Consultation.scheduled_at >= since,
            Consultation.status == s.value,
        ).count()
        if count > 0:
            status_counts[s.value] = count

    # Specialty breakdown
    specialty_counts = {}
    results = (
        clinic_scoped(db.query(Consultation.specialty, func.count(Consultation.id)), Consultation, current_user)
        .filter(Consultation.scheduled_at >= since)
        .group_by(Consultation.specialty)
        .all()
    )
    for specialty, count in results:
        specialty_counts[specialty or "General"] = count

    return {
        "period_days": days,
        "since": since.isoformat(),
        "status_breakdown": status_counts,
        "specialty_breakdown": specialty_counts,
    }
