# SaaS invoice email attachments

Last validated: 2026-12-03

- SaaS invoice notices are sent by `app.services.saas_billing._notify()` to the clinic billing contact. Render the document with `app.services.saas_pdf.saas_invoice_pdf()` and pass its bytes as `invoice_data["pdf"]` to `EmailService.send_invoice_email()`.
- The email service forwards those bytes to its provider attachment handling. The SaaS invoice template may say the PDF is attached only when PDF bytes are present.
- If PDF rendering fails, log the failure and still send the invoice notice with a truthful message directing the recipient to the billing page; do not claim there is an attachment.
- Patient invoice emails follow a separate path. Keep their PDF generation and attachment behavior independent of SaaS invoice changes.
- Regression coverage: `backend/tests/test_invoice_email_attachment.py` checks PDF propagation, Postmark attachment serialization, and the link-only fallback. Cypress `frontend/cypress/e2e/15-invoice-pdf.cy.ts` checks that the clinic can request its invoice PDF from the subscription screen.