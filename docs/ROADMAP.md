# JobPilot implementation roadmap

## M0 — Repository and developer foundation
- [x] Project metadata, container setup, environment template, license.
- [x] Initial FastAPI scaffold and documented product architecture.

## M1 — Secure multi-user foundation
- [x] PostgreSQL service and Alembic schema migrations.
- [x] Registration, Argon2 password hashing, email verification, login, and expiring access tokens.
- [x] One-time password reset and access-token revocation after password changes.
- [x] Per-IP API rate limits for authentication and a default API limit (process-local MVP implementation).
- [x] Account JSON export and password-confirmed account deletion.
- [x] Automated tests for email verification, password reset, tenant isolation, export, and deletion.
- [x] Initial Next.js registration, verification, login, and profile screens.
- [ ] Refresh-token rotation and session/device management.
- [ ] Shared Redis-backed rate limiting for multi-instance deployments.
- [ ] Hardened HttpOnly-cookie + CSRF browser session; current browser access token is memory-only.
- [x] Password-reset request and reset form screens.
- [ ] Production email delivery configuration, email-change flow, and operational hardening.
- [ ] Run and pass CI/test suite against the committed repository.

## M2 — Profile and resume management
- [x] PDF/DOCX ingestion and conservative text extraction.
- [x] User review and confirmation before facts enter the canonical profile.
- [x] Multiple resume uploads with parent-version linking.
- [x] Structured skills, experience, education, language, location, and work-authorization fields.
- [x] Private per-user file storage, download authorization, and deletion.
- [ ] OCR for scanned/image-only resumes.
- [ ] Rich structured editing for each experience and education record.
- [ ] Profile history snapshots and primary-resume selection.
- [ ] Run and pass CI/test suite against the committed repository.

## M3 — Job-source connector framework
- [x] Typed normalized-job contract and provider registry.
- [x] Public Greenhouse, Lever, and Workday CXS connectors (Workday requires employer host/tenant/site).
- [x] Per-user source management, manual sync, daily UTC worker, run history, and source health.
- [x] User-supplied public HTTPS job URLs and CSV/XLSX import/export.
- [x] Normalized tenant-owned postings, source attribution, and source-ID/URL deduplication.
- [x] Per-user location/workplace preferences (Austria, Germany, Switzerland, Denmark; onsite/hybrid/remote defaults).
- [ ] More ATS providers and feed formats; reliable source-specific closed-job reconciliation.
- [ ] Shared distributed scheduler/locking and queue-backed retries for multi-worker deployments.
- [ ] Run and pass CI/test suite against the committed repository.

## M4 — Explainable AI matching
- [ ] Configurable threshold (70% default).
- [ ] Explainable score dimensions and hard filters.
- [ ] Match rationale, missing skills, user feedback loop.
- [ ] User-specific shortlist export.

## M5 — Tailored resumes
- [ ] Provider-neutral AI interface and BYO-key settings.
- [ ] Grounded resume generation and factuality checks.
- [ ] DOCX/PDF rendering and review/approval UI.

## M6 — Application assistant
- [ ] Application state machine and event history.
- [ ] Browser-assisted form preparation for supported sites.
- [ ] User approval before final submission; manual fallback for CAPTCHA/MFA.
- [ ] Secure credential handling and audit trail.

## M7 — Production-ready open-source release
- [ ] Public hosted deployment, privacy notice, terms, support and abuse processes.
- [ ] Docker deployment guide, PostgreSQL, worker, object storage.
- [ ] CI, tests, security scanning, backup/restore docs.
- [ ] Contribution guide, issue templates, release process, privacy documentation.

## Release principle

Deliver a working, secure vertical slice before broad automation: a user can register, verify an email, maintain a profile, add jobs, export their data, delete their account, and see only their own records. Add AI and browser automation only after data isolation and approval controls are tested.
