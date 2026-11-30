# JobPilot

Open-source, self-hostable, multi-user AI job-search and application assistant.

## Product direction

JobPilot is a public project with an open-source distribution model. Anyone can run their own instance and create an account. There are no subscription tiers or paid-only features in the initial release.

## MVP scope

- Multi-user accounts with strict per-user data isolation.
- Profile and CV management (structured profile first; document ingestion follows).
- Job-source connector interface and normalized job records.
- Explainable job matching with a configurable threshold (70% default).
- Resume tailoring grounded only in user-confirmed profile facts.
- Application tracking and export.
- Browser-assisted application preparation; final submission always requires explicit user approval.

## Architecture

- API: Python 3.12+, FastAPI, Pydantic, SQLAlchemy 2, Alembic.
- Database: PostgreSQL; SQLite may be used for local tests only.
- Frontend: Next.js (planned; API-first MVP initially).
- Background work: Redis + Celery in a later milestone; connector interface is synchronous in the first MVP.
- AI: provider abstraction; no provider key is required to run the core API.
- Browser automation: Playwright in an isolated worker, introduced only after the user-approval workflow exists.
- Deployment: Docker Compose.

## Quick start

1. Copy `.env.example` to `.env` and set a strong `SECRET_KEY`.
2. Run `docker compose up --build`.
3. Open `http://localhost:8000/docs` for the API.

The initial API scaffold is intentionally small. See `docs/ARCHITECTURE.md` and `docs/ROADMAP.md`.

## Security principles

- Every user-owned database row is scoped by `user_id` at the query and write layers.
- Passwords are hashed; tokens are signed and expire.
- Secrets are supplied through environment variables, never committed.
- CV files are private and must not be exposed through public static paths.
- No automatic final application submission: a human approval gate is mandatory.
- Job-source connectors must respect source terms, robots policies, rate limits, and supported APIs. No CAPTCHA or access-control bypass.

## License

MIT. See `LICENSE`.
