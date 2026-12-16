# Klinetrix — dossier visual de producto

Recorrido visual de las pantallas web de Klinetrix, pensado para presentar el producto sin dar acceso a la aplicación. Las capturas se generan con respuestas API y cuentas completamente sintéticas; no contienen datos de pacientes ni credenciales de producción.

Este documento contiene únicamente pantallas de producto para clínicas y pacientes. Las capturas usan nombres y datos de demostración.

## Dossiers por vertical

Los PDFs para revisión comercial están en `pdf/`:

- [Resumen general de 10 verticales](pdf/dossier-general.pdf).
- [Medicina general](pdf/dossier-general_medicine.pdf) · [Odontología](pdf/dossier-dental.pdf) · [Fisioterapia](pdf/dossier-physiotherapy.pdf) · [Medicina estética](pdf/dossier-aesthetic.pdf).
- [Psicología](pdf/dossier-psychology.pdf) · [Podología](pdf/dossier-podiatry.pdf) · [Oftalmología](pdf/dossier-ophthalmology.pdf) · [Nutrición](pdf/dossier-nutrition.pdf).
- [Logopedia](pdf/dossier-speech_therapy.pdf) · [Audiología](pdf/dossier-audiology.pdf).

El origen único de perfiles, disponibilidad y precios ilustrativos es `sector-catalog.json`. Las funciones no implementadas se muestran como planificadas, no como producto disponible. Los totales son ejemplos antes de IVA, no cotizaciones.

Para regenerar PDFs después de las capturas: `backend\.venv\Scripts\python.exe scripts\generate_clinic_sector_dossiers.py` desde la raíz.

## Producto y páginas públicas

![01 · Página principal](capturas/18-client-dossier.cy.ts/01-home.png)
![75 · Soluciones por tipo de clínica](capturas/18-client-dossier.cy.ts/75-public-solutions.png)
![76 · Planes y precios](capturas/18-client-dossier.cy.ts/76-public-pricing.png)
![02 · Contacto](capturas/18-client-dossier.cy.ts/02-contact.png)
![03 · Inicio de sesión](capturas/18-client-dossier.cy.ts/03-login.png)
![04 · Alta de clínica](capturas/18-client-dossier.cy.ts/04-signup.png)
![05 · Recuperación de acceso](capturas/18-client-dossier.cy.ts/05-forgot-password.png)
![06 · Restablecer contraseña](capturas/18-client-dossier.cy.ts/06-reset-password.png)
![07 · Estado público del servicio](capturas/18-client-dossier.cy.ts/07-status.png)
![08 · Privacidad](capturas/18-client-dossier.cy.ts/08-privacy.png)
![09 · Términos](capturas/18-client-dossier.cy.ts/09-terms.png)
![10 · Reserva online](capturas/18-client-dossier.cy.ts/10-booking.png)
![11 · Confirmación de reserva](capturas/18-client-dossier.cy.ts/11-booking-confirm.png)
![12 · Página pública de clínica](capturas/18-client-dossier.cy.ts/12-public-clinic.png)
![13 · Acceso público a reserva](capturas/18-client-dossier.cy.ts/13-public-reservation.png)

## Gestión de la clínica

![14 · Inicio de administración](capturas/18-client-dossier.cy.ts/14-admin-home.png)
![15 · Agenda de administración](capturas/18-client-dossier.cy.ts/15-admin-agenda.png)
![16 · Consultas](capturas/18-client-dossier.cy.ts/16-admin-consultations.png)
![17 · Listado de pacientes](capturas/18-client-dossier.cy.ts/17-admin-patients.png)
![18 · Ficha administrativa del paciente](capturas/18-client-dossier.cy.ts/18-admin-patient-detail.png)
![19 · Analítica de clínica](capturas/18-client-dossier.cy.ts/19-admin-dashboard.png)
![20 · Servicios y tarifas](capturas/18-client-dossier.cy.ts/20-admin-services.png)
![21 · Aseguradoras](capturas/18-client-dossier.cy.ts/21-admin-insurers.png)
![22 · Facturas clínicas](capturas/18-client-dossier.cy.ts/22-admin-invoices.png)
![23 · Detalle de factura](capturas/18-client-dossier.cy.ts/23-admin-invoice-detail.png)
![24 · Pagos](capturas/18-client-dossier.cy.ts/24-admin-payments.png)
![25 · Caja](capturas/18-client-dossier.cy.ts/25-admin-cash-register.png)
![26 · Cobros a aseguradoras](capturas/18-client-dossier.cy.ts/26-admin-insurance-collections.png)
![27 · Liquidaciones profesionales](capturas/18-client-dossier.cy.ts/27-admin-settlements.png)
![28 · Configuración de clínica](capturas/18-client-dossier.cy.ts/28-admin-settings.png)
![29 · Equipo y personal](capturas/18-client-dossier.cy.ts/29-admin-staff.png)
![30 · Plan y facturación de Klinetrix](capturas/18-client-dossier.cy.ts/30-admin-subscription.png)
![31 · Perfiles de especialidad](capturas/18-client-dossier.cy.ts/31-admin-specialty-profiles.png)
![32 · Importación de datos](capturas/18-client-dossier.cy.ts/32-admin-import.png)
![33 · Recordatorios de WhatsApp](capturas/18-client-dossier.cy.ts/33-admin-whatsapp.png)
![34 · Registro de auditoría](capturas/18-client-dossier.cy.ts/34-admin-audit-logs.png)
![35 · Correos pendientes](capturas/18-client-dossier.cy.ts/35-admin-pending-emails.png)
![36 · Autofacturas](capturas/18-client-dossier.cy.ts/36-admin-self-invoices.png)
![37 · Soporte de clínica](capturas/18-client-dossier.cy.ts/37-admin-support.png)
![38 · Monitorización de clínica](capturas/18-client-dossier.cy.ts/38-admin-monitoring.png)
![39 · Acceso de administración](capturas/18-client-dossier.cy.ts/39-admin-login.png)

## Trabajo del profesional sanitario

![40 · Inicio del profesional](capturas/18-client-dossier.cy.ts/40-doctor-home.png)
![41 · Agenda del profesional](capturas/18-client-dossier.cy.ts/41-doctor-agenda.png)
![42 · Pacientes del profesional](capturas/18-client-dossier.cy.ts/42-doctor-patients.png)
![43 · Ficha clínica del paciente](capturas/18-client-dossier.cy.ts/43-doctor-patient-detail.png)
![44 · Detalle de consulta](capturas/18-client-dossier.cy.ts/44-doctor-consultation-detail.png)
![45 · Nueva consulta](capturas/18-client-dossier.cy.ts/45-doctor-new-consultation.png)
![46 · Documentos clínicos](capturas/18-client-dossier.cy.ts/46-doctor-documents.png)
![47 · Plantillas clínicas](capturas/18-client-dossier.cy.ts/47-doctor-templates.png)
![48 · Pagos del profesional](capturas/18-client-dossier.cy.ts/48-doctor-payments.png)
![49 · Ganancias del profesional](capturas/18-client-dossier.cy.ts/49-doctor-earnings.png)
![50 · Acceso del profesional](capturas/18-client-dossier.cy.ts/50-doctor-login.png)

## Pacientes y acceso a la cuenta

![51 · Cambio de contraseña](capturas/18-client-dossier.cy.ts/51-change-password.png)
![52 · Panel de inicio](capturas/18-client-dossier.cy.ts/52-dashboard.png)
![54 · Aceptar invitación](capturas/18-client-dossier.cy.ts/54-invitation-acceptance.png)
![56 · Portal del paciente](capturas/18-client-dossier.cy.ts/56-patient-portal.png)
![57 · Inicio del portal del paciente](capturas/18-client-dossier.cy.ts/57-patient-portal-home.png)
![58 · Verificación del portal](capturas/18-client-dossier.cy.ts/58-patient-portal-verification.png)

---

**Capturas:** 74 pantallas generales y 32 capturas sectoriales de producto, Cypress/Electron, entorno local con API interceptada y datos sintéticos. Los flujos externos (correo, pagos y WhatsApp) se muestran como interfaz; no representan una validación real de entrega. Para compartir una copia estática, exporta este documento a PDF.

Para regenerar las capturas, desde `frontend` inicia Next.js en el puerto `3100` y ejecuta `npx cypress run --config-file cypress.dossier.config.ts`.