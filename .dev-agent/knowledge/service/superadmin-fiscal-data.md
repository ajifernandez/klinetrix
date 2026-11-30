# Superadmin clinic fiscal data

- `frontend/components/superadmin/ClinicFiscal.tsx` groups clinic fiscal information into identification, billing contact, and invoice numbering so the operator can scan the record without opening each field.
- The plan-upgrade prerequisites are legal name, tax ID, and fiscal address. Keep the completion count and missing-field warning aligned with the backend validation; email and phone are contact fields, not part of this three-field count.
- Keep read and edit modes grouped consistently. Mark required inputs with native `required` attributes and submit through a form so browser validation works.
- Cypress regression coverage for the grouped view and required inputs lives in `frontend/cypress/e2e/09-superadmin-management.cy.ts`.