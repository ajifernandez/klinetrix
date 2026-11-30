# Bug: 500 en flujos médicos y Analytics SaaS

**Status**: IN PROGRESS
**Started**: 2026-11-30
**Last updated**: 2026-11-30
**Branch**: chore/telemed-doctor-api-500s

## Symptom
`GET /api/v1/doctor/patients` devuelve 500 para una clínica con pacientes demo cuyo email usa el dominio reservado `.invalid`. `POST /api/v1/agenda/appointments` falla si se selecciona método de pago sin servicio/precio asociado. El usuario también reportó `GET /api/v1/platform/analytics` con 500.

## Root Cause
El schema `DoctorPatient` valida emails sintéticos no entregables como `EmailStr`; la creación de citas intenta insertar un pago completado con `amount=None` cuando se envía un método de pago sin servicio con precio; y `platform.py` consulta `Patient` en Analytics sin importarlo.

## Affected Files
- `backend/app/schemas/doctor.py`: `DoctorPatient.email` aplica validación de email entregable a datos sintéticos existentes.
- `backend/tests/test_clinic_ops.py`: regresión para pacientes con email `.invalid` (ya comprometida en `2b1124a`).
- `backend/app/api/agenda.py`: no valida que exista importe antes de crear un pago.
- `backend/app/api/platform.py`: el endpoint de Analytics usa `Patient` sin importarlo.
- `backend/tests/test_phase5.py`: regresión para método de pago sin servicio/precio.
- `frontend/components/agenda/AgendaView.tsx`: muestra método de pago en el formulario de cita aunque no permite elegir un servicio/precio.

## Fix Plan
- [x] Step 1: añadir y ejecutar regresión roja para email `@demo.invalid`; comprometida en `2b1124a`.
- [x] Step 2: añadir regresiones rojas de pagos sin precio; comprometidas en `0d7ca1a` y `e3ebc41`.
- [x] Step 3: cambiar el email de salida a texto simple; validar precios antes de registrar un pago y quitar el selector de pago del formulario de cita sin servicio/precio.
- [x] Step 4: ejecutar regresiones focalizadas, incluyendo Analytics (50/50).
- [ ] Step 5: revisión final, push y actualización del PR #70 (en curso).

## Regression Tests
- `backend/tests/test_clinic_ops.py::test_doctor_patient_list_accepts_demo_invalid_email` — comprometida como prueba roja en `2b1124a`.
- `backend/tests/test_phase5.py::test_agenda_create_rejects_payment_method_without_service_price` — comprometida en `e3ebc41`.
- `backend/tests/test_phase5.py::test_register_payment_requires_amount_when_consultation_has_no_price` — comprometida en `0d7ca1a`.
- `backend/tests/test_clinic_ops.py::test_saas_analytics_includes_patient_count_for_superadmin` — regresión roja confirmada y comprometida en `cc5c18b`.

## Notes / Dead Ends
- No se encontraron guías de ingeniería en `.dev-agent/knowledge/engineering/`; la convención de ramas/PR está en `.dev-agent/knowledge/branch_and_MR_name_generation.md`.
- El POST se reprodujo localmente: `Payment.amount` es obligatorio y el flujo permite enviarlo como `None` al no tener servicio asociado.
- No se modificó ni reinició el servidor ni se leyeron valores de pacientes desde la base de datos.
- Verificación final local: 50 pruebas entre `test_clinic_ops.py` y `test_phase5.py`, build Next.js, typecheck, `py_compile` y `git diff --check` aprobados.
- La regresión Cypress de presentación se añadió, pero no se ejecutó: el checkout no tiene el stack local disponible.
- PR #70 abierto contra `main`; no se ha desplegado al servidor.