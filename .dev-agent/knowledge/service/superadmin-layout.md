# Super Admin page layout

- Pages under `frontend/app/superadmin/` should use the shared `SidebarLayout` from `frontend/components/ui/layout.tsx` so the navigation, header, role checks, and page shell remain consistent.
- Wrap every render branch, including loading and error states. Returning a spinner or page content outside `SidebarLayout` removes the sidebar for that state or route.
- Supply the page heading and description through `title` and `subtitle`; put header buttons in `rightActions` instead of rendering a duplicate page-level header.
- Keep a Cypress assertion that a privileged Super Admin route renders the sidebar (`cy.get('aside').should('exist')`) to catch missing shell integration.
- The `/superadmin/status` route must use this shell too; the Super Admin E2E flow now checks its sidebar after navigation.