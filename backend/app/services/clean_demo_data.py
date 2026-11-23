#!/usr/bin/env python3
"""
Clean up the obsolete demo clinic (ID=1) and all associated data.

Run this ONCE to reset the database to a clean state.
After running, restart the backend — _seed_commercial_demo() will create
only the 5 commercial star patients with coherent histories.

Usage:
    cd backend
    python -m app.services.clean_demo_data
    # or
    python app/services/clean_demo_data.py
"""
import sys
import os

# Add parent directory to path so we can import app
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import SessionLocal
from app.models.clinic import Clinic
from app.models.user import User, Patient
from app.models.consultation import Consultation, Payment
from app.models.history import ClinicalRecord
from app.models.prescription import Prescription
from app.models.consent import PatientConsent
from app.models.insurance import InsuranceModel, InsurancePolicy
from app.models.plan import Invoice, PlanChangeLog
from app.models.clinic_ops import ClinicService
from app.models.addon import ClinicAddon, AddonUsage
from app.models.audit import AuditLog
from app.models.extras import StatusIncident, DataProcessingRegister, SupportTicket


def clean_demo_data() -> None:
    """Delete the obsolete demo clinic (first clinic) and all its data."""
    db = SessionLocal()
    try:
        clinic = db.query(Clinic).order_by(Clinic.id.asc()).first()
        if not clinic:
            print("No clinic found — database is already clean.")
            return

        print(f"Found clinic: {clinic.name} (ID={clinic.id})")
        print(f"  Status: {clinic.status}")
        print(f"  Plan: {clinic.plan.name if clinic.plan else 'None'}")

        # Count associated data before deletion
        users = db.query(User).filter(User.clinic_id == clinic.id).count()
        patients = db.query(Patient).filter(Patient.clinic_id == clinic.id).count()
        consultations = db.query(Consultation).filter(Consultation.clinic_id == clinic.id).count()
        records = db.query(ClinicalRecord).filter(ClinicalRecord.patient_id.in_(
            db.query(Patient.id).filter(Patient.clinic_id == clinic.id)
        )).count()
        prescriptions = db.query(Prescription).filter(Prescription.patient_id.in_(
            db.query(Patient.id).filter(Patient.clinic_id == clinic.id)
        )).count()
        consents = db.query(PatientConsent).filter(PatientConsent.patient_id.in_(
            db.query(Patient.id).filter(Patient.clinic_id == clinic.id)
        )).count()
        invoices = db.query(Invoice).filter(Invoice.clinic_id == clinic.id).count()
        payments = db.query(Payment).filter(Payment.clinic_id == clinic.id).count()

        print(f"\nData to be deleted:")
        print(f"  Users: {users}")
        print(f"  Patients: {patients}")
        print(f"  Consultations: {consultations}")
        print(f"  Clinical records: {records}")
        print(f"  Prescriptions: {prescriptions}")
        print(f"  Consents: {consents}")
        print(f"  Invoices: {invoices}")
        print(f"  Payments: {payments}")

        confirmation = input(f"\nDelete clinic '{clinic.name}' and all associated data? (yes/no): ")
        if confirmation.lower() not in ("yes", "y"):
            print("Aborted.")
            return

        # Delete in reverse dependency order
        print("\nDeleting data...")

        # 1. Status incidents (may reference clinic)
        db.query(StatusIncident).delete()

        # 2. Support tickets
        db.query(SupportTicket).filter(SupportTicket.clinic_id == clinic.id).delete()

        # 3. Audit logs
        db.query(AuditLog).filter(AuditLog.clinic_id == clinic.id).delete()

        # 4. Addon usage
        db.query(AddonUsage).filter(AddonUsage.clinic_id == clinic.id).delete()

        # 5. Clinic addons
        db.query(ClinicAddon).filter(ClinicAddon.clinic_id == clinic.id).delete()

        # 6. Plan change log
        db.query(PlanChangeLog).filter(PlanChangeLog.clinic_id == clinic.id).delete()

        # 7. Insurance policies
        db.query(InsurancePolicy).filter(InsurancePolicy.patient_id.in_(
            db.query(Patient.id).filter(Patient.clinic_id == clinic.id)
        )).delete()

        # 8. Insurance models
        db.query(InsuranceModel).filter(InsuranceModel.clinic_id == clinic.id).delete()

        # 9. Prescriptions
        db.query(Prescription).filter(Prescription.patient_id.in_(
            db.query(Patient.id).filter(Patient.clinic_id == clinic.id)
        )).delete()

        # 10. Consents
        db.query(PatientConsent).filter(PatientConsent.patient_id.in_(
            db.query(Patient.id).filter(Patient.clinic_id == clinic.id)
        )).delete()

        # 11. Clinical records
        db.query(ClinicalRecord).filter(ClinicalRecord.patient_id.in_(
            db.query(Patient.id).filter(Patient.clinic_id == clinic.id)
        )).delete()

        # 12. Payments
        db.query(Payment).filter(Payment.clinic_id == clinic.id).delete()

        # 13. Invoices
        db.query(Invoice).filter(Invoice.clinic_id == clinic.id).delete()

        # 14. Consultations
        db.query(Consultation).filter(Consultation.clinic_id == clinic.id).delete()

        # 15. Clinic services
        db.query(ClinicService).filter(ClinicService.clinic_id == clinic.id).delete()

        # 16. Patients
        db.query(Patient).filter(Patient.clinic_id == clinic.id).delete()

        # 17. Users (non-superuser)
        db.query(User).filter(User.clinic_id == clinic.id, User.is_superuser.isnot(True)).delete()

        # 18. Finally, the clinic itself
        db.delete(clinic)

        db.commit()
        print(f"\n✓ Clinic '{clinic.name}' (ID={clinic.id}) and all associated data deleted.")
        print("\nRestart the backend to regenerate clean demo data with _seed_commercial_demo().")

    except Exception as e:
        db.rollback()
        print(f"Error: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    clean_demo_data()
