"""Create isolated local role fixtures without sending any external email."""
import json
import re
import sys

from app.main import app  # noqa: F401 - register every model in Base.metadata
from app.core.security import get_password_hash
from app.db.session import SessionLocal
from app.models.clinic import Clinic
from app.models.user import User


prefix = sys.argv[1] if len(sys.argv) > 1 else ""
password = sys.argv[2] if len(sys.argv) > 2 else ""
if not re.fullmatch(r"qa_e2e_[a-z0-9]+_", prefix) or len(password) < 12:
    raise SystemExit("Refusing fixture setup: invalid E2E prefix or password")

db = SessionLocal()
try:
    owner = db.query(User).filter(User.email == f"{prefix}owner@example.com").first()
    clinic = db.query(Clinic).filter(Clinic.id == owner.clinic_id).first() if owner and owner.clinic_id else None
    if not owner or not clinic or not clinic.name.startswith(prefix):
        raise SystemExit("Refusing fixture setup: isolated E2E clinic not found")

    fixtures = (
        ("reception", "Recepción E2E", False),
        ("specialist", "Médico E2E", True),
    )
    for role, full_name, is_medical in fixtures:
        email = f"{prefix}{role}@example.com"
        user = db.query(User).filter(User.email == email).first()
        if user:
            if user.clinic_id != clinic.id or user.role != role:
                raise SystemExit("Refusing fixture setup: conflicting E2E role account")
            continue
        db.add(User(
            email=email,
            full_name=full_name,
            role=role,
            clinic_id=clinic.id,
            is_active=True,
            is_superuser=False,
            is_medical_professional=is_medical,
            is_first_login=False,
            specialty="Medicina de familia" if is_medical else None,
            hashed_password=get_password_hash(password),
        ))

    superadmin_email = f"{prefix}superadmin@example.com"
    superadmin = db.query(User).filter(User.email == superadmin_email).first()
    if superadmin:
        if not superadmin.is_superuser or superadmin.clinic_id is not None:
            raise SystemExit("Refusing fixture setup: conflicting E2E superadmin account")
    else:
        db.add(User(
            email=superadmin_email,
            full_name="Superadmin E2E",
            role="it_admin",
            is_active=True,
            is_superuser=True,
            is_medical_professional=False,
            is_first_login=False,
            hashed_password=get_password_hash(password),
        ))
    db.commit()
    print(json.dumps({"provisioned": len(fixtures), "tenant_isolated": True}))
finally:
    db.close()