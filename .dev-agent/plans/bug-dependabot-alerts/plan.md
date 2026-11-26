# Bug: Dependabot security alerts

**Status**: DONE
**Started**: 2026-11-26
**Last updated**: 2026-11-26
**Branch**: bug/PLTX-20261126042910/dependabot-alerts

## Symptom
GitHub reports 20 open Dependabot alerts across `backend/uv.lock` and `infra/whatsapp-reminder/package-lock.json`. The Node lockfile also has 16 npm audit findings, including transitive vulnerabilities.

## Root Cause
The lockfiles resolve affected versions of Python dependencies and a WhatsApp Puppeteer dependency chain that includes vulnerable `extract-zip` without a published patched release.

## Affected Files
- `backend/pyproject.toml` and `backend/requirements.txt`: minimum versions for vulnerable direct dependencies are too low.
- `backend/uv.lock`: vulnerable resolved Python package versions.
- `infra/whatsapp-reminder/package.json` and `package-lock.json`: vulnerable Node dependency tree.
- `infra/whatsapp-reminder/Dockerfile`: Node 20 is below the minimum required by the patched Puppeteer dependency line.

## Fix Plan
- [x] Raise vulnerable direct Python dependency floors and update the locked Python packages.
- [x] Update Puppeteer to a patched release, move the container to compatible Node 22, and refresh npm dependencies.
- [x] Run dependency audits and targeted backend and WhatsApp tests.

## Regression Test
- `uv lock --check` passes; targeted backend authentication/configuration tests pass (17/17).
- `npm audit` reports 0 vulnerabilities; `npm run build:baileys && npm test` passes.
- Docker image builds with Node 22 and Puppeteer launches system Chromium successfully.

## Notes / Dead Ends
- The Dependabot alert for `extract-zip` has no patched version; npm currently lists 2.0.1 as latest.
- `@puppeteer/browsers` 3.x and Puppeteer 25 require Node `>=22.12`; the existing container uses Node 20.
- The four `tests/test_phase10.py` failures are caused by its fixture omitting active `data_processing` consent, which the clinical-record endpoint requires; this is outside the dependency update.