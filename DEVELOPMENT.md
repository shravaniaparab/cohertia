# Cohertia development

Use Python 3.11 or later, SQLite 3.35 or later, and Node.js 22 or later. Follow the [README](README.md) for installation, local startup, deployment, and environment variable reference. `.env.example` is a template. Keep actual credentials and data in local configuration or a deployment secret store.

## Verification

```sh
python -m unittest discover -s backend/tests -v
npm --prefix frontend run build
```

Backend tests create isolated temporary databases. Provider exchanges use test doubles, and the Windows test client needs local socket access. Disposable test accounts should be used for live OAuth acceptance against configured Google and GitHub providers. Review a known official link in a test instance for discovery acceptance. Record the source and separate this acceptance from any automated integration verification.

The account suite uses a loopback SMTP relay to exercise acceptance, rejection, verification, address correction and reset. It also checks retry and notification permissions. The persistence suite tests all builder profile sections across fresh app lifespans and clients, concurrent write transactions, and a verified backup. The role tests cover signup, onboarding, team consent and workspace evidence, recruiter approval and offers, organiser approval and a native event through team registration and judging, plus the public/private discovery boundary. The production suite checks HTTPS configuration, proxy restrictions, access boundaries, body limits and mounted-volume validation. The PR workflow runs builds and tests on Windows and Linux and checks the container on a named volume. Upgrade the pinned FastAPI and OpenTelemetry API versions together after a clean-install CI pass. The initial CI run with FastAPI 0.165.1 and OpenTelemetry API 1.46.0 failed in ASGI telemetry before the request handlers ran.

## Applying a schema change

Back up the deployment database, validate the backup, and test new migrations against a copy. Use a new numbered SQL migration in `backend/app/migrations/`. Keep the filenames of migrations already applied to an environment.

```sh
python -c 'from backend.app.database import init_db; init_db()'
```

Deploy the corresponding API and frontend together. The server applies migrations during startup and records each filename in `schema_migrations`.

To verify a backup, run python -m backend.app.backup check with the snapshot filename. Rehearse restoration with an isolated copy before changing a deployment. [Deployment](DEPLOYMENT.md) records the steps.

## Publishing

Stage specific source files and review the staged diff. Keep credentials, `.env` files, databases, personal user data, environments and generated build files out of commits. Push feature work to the feature branch and keep its PR in draft until the owner decides it is ready for review.
