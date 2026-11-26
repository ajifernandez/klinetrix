#!/usr/bin/env python3
"""
Clean up the obsolete demo clinic and all associated data.
Adapted to the models actually available in the running container.

Usage inside container:
    cd /app
    python -m app.services.clean_demo_data
"""
from app.db.session import SessionLocal
from app.models.clinic import Clinic
from app.models.user import User, Patient
from app.models.consultation import Consultation, Payment
from app.models.history import ClinicalRecord
from app.models.prescription import Prescription, PrescriptionItem
from app.models.consent import PatientConsent
from app.models.insurance import Insurance
from app.models.plan import Invoice, Plan
from app.models.audit import AuditLog
from app.models.template import ClinicalTemplate
from app.models.membership import ClinicInvitation, ClinicMembership


def clean_demo_data():
    """Delete the first clinic (obsolete demo) and all its associated data."""
    db = SessionLocal()
    try:
        clinic = db.query(Clinic).order_by(Clinic.id.asc()).first()
        if not clinic:
            print("No clinic found — database is already clean.")
            db.close()
            return

        print(f"Found clinic: {clinic.name} (ID={clinic.id})")
        print(f"  Status: {clinic.status}")
        print(f"  Plan: {clinic.plan.name if clinic.plan else 'None'}")

        # Count associated data
        users = (
            db.query(ClinicMembership.user_id)
            .filter(ClinicMembership.clinic_id == clinic.id)
            .distinct()
            .count()
        )
        patients = db.query(Patient).filter(Patient.clinic_id == clinic.id).count()
        consultations = db.query(Consultation).filter(Consultation.clinic_id == clinic.id).count()
        invoices = db.query(Invoice).filter(Invoice.clinic_id == clinic.id).count()
        payments = db.query(Payment).filter(Payment.clinic_id == clinic.id).count()

        patient_ids = [p.id for p in db.query(Patient.id).filter(Patient.clinic_id == clinic.id).all()]

        records = db.query(ClinicalRecord).filter(ClinicalRecord.patient_id.in_(patient_ids)).count() if patient_ids else 0
        prescriptions = db.query(Prescription).filter(Prescription.patient_id.in_(patient_ids)).count() if patient_ids else 0
        consents = db.query(PatientConsent).filter(PatientConsent.patient_id.in_(patient_ids)).count() if patient_ids else 0
        insurances = db.query(Insurance).filter(Insurance.patient_id.in_(patient_ids)).count() if patient_ids else 0
        audit_logs = db.query(AuditLog).filter(AuditLog.clinic_id == clinic.id).count()

        print(f"\nData to be deleted:")
        print(f"  Users: {users}")
        print(f"  Patients: {patients}")
        print(f"  Consultations: {consultations}")
        print(f"  Clinical records: {records}")
        print(f"  Prescriptions: {prescriptions}")
        print(f"  Consents: {consents}")
        print(f"  Insurances: {insurances}")
        print(f"  Invoices: {invoices}")
        print(f"  Payments: {payments}")
        print(f"  Audit logs: {audit_logs}")

        confirmation = input(f"\nDelete clinic '{clinic.name}' and all associated data? (yes/no): ")
        if confirmation.lower() not in ("yes", "y"):
            print("Aborted.")
            db.close()
            return

        # Delete in reverse dependency order
        print("\nDeleting data...")

        # 1. Audit logs
        db.query(AuditLog).filter(AuditLog.clinic_id == clinic.id).delete()

        # 2. Prescription items (depend on Prescription)
        if patient_ids:
            rx_ids = [r.id for r in db.query(Prescription.id).filter(Prescription.patient_id.in_(patient_ids)).all()]
            if rx_ids:
                db.query(PrescriptionItem).filter(PrescriptionItem.prescription_id.in_(rx_ids)).delete()

        # 3. Clinical templates
        db.query(ClinicalTemplate).filter(ClinicalTemplate.clinic_id == clinic.id).delete()

        # 4. Insurances
        if patient_ids:
            db.query(Insurance).filter(Insurance.patient_id.in_(patient_ids)).delete()

        # 5. Prescriptions
        if patient_ids:
            db.query(Prescription).filter(Prescription.patient_id.in_(patient_ids)).delete()

        # 6. Consents
        if patient_ids:
            db.query(PatientConsent).filter(PatientConsent.patient_id.in_(patient_ids)).delete()

        # 7. Clinical records
        if patient_ids:
            db.query(ClinicalRecord).filter(ClinicalRecord.patient_id.in_(patient_ids)).delete()

        # 8. Payments
        db.query(Payment).filter(Payment.clinic_id == clinic.id).delete()

        # 9. Invoices
        db.query(Invoice).filter(Invoice.clinic_id == clinic.id).delete()

        # 10. Consultations
        db.query(Consultation).filter(Consultation.clinic_id == clinic.id).delete()

        # 11. Patients
        db.query(Patient).filter(Patient.clinic_id == clinic.id).delete()

        # 12. Invitations and memberships for the clinic
        db.query(ClinicInvitation).filter(ClinicInvitation.clinic_id == clinic.id).delete()
        member_user_ids = [
            user_id for (user_id,) in db.query(ClinicMembership.user_id)
            .filter(ClinicMembership.clinic_id == clinic.id)
            .distinct()
            .all()
        ]
        db.query(ClinicMembership).filter(ClinicMembership.clinic_id == clinic.id).delete()

        # 13. Delete identities used only by this clinic; preserve shared professionals.
        for user_id in member_user_ids:
            member = db.query(User).filter(User.id == user_id, User.is_superuser.isnot(True)).first()
            if not member:
                continue
            other_membership = db.query(ClinicMembership).filter(
                ClinicMembership.user_id == user_id,
                ClinicMembership.status == "active",
            ).order_by(ClinicMembership.id).first()
            if other_membership:
                if member.clinic_id == clinic.id:
                    member.clinic_id = other_membership.clinic_id
                    member.role = other_membership.role
                    member.commission_pct = other_membership.commission_pct
            else:
                db.delete(member)

        # 14. Finally, the clinic itself
        db.delete(clinic)

        db.commit()
        print(f"\n✓ Clinic '{clinic.name}' (ID={clinic.id}) and all associated data deleted.")
        print("\nRestart the backend to regenerate clean demo data.")

    except Exception as e:
        db.rollback()
        print(f"Error: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    clean_demo_data()
