# API routing behind Nginx

- FastAPI is configured with `redirect_slashes=False`; do not rely on the framework to redirect between `/path` and `/path/`.
- Nginx may normalize single-segment API routes to the trailing-slash form. Register both route variants when clients or the proxy can use either form; hide the duplicate from OpenAPI with `include_in_schema=False`.
- Public routes must list both exact paths in `TenantMiddleware.public_paths`, or the slash variant may no longer bypass tenant checks.
- Add regression coverage for both URL forms, including the trailing-slash path used by the proxy.