# JobPilot implementation roadmap

## M0 — Repository and developer foundation
- [x] Project metadata, container setup, environment template, license.
- [x] Initial FastAPI scaffold, authentication, user profile, user-owned jobs.
- [ ] CI, formatting/linting, test suite, migrations.

## M1 — Secure multi-user foundation
- [ ] PostgreSQL + Alembic migrations.
- [ ] Email verification, password reset, refresh-token rotation, rate limiting.
- [ ] Automated tenant-isolation tests (two users cannot read or modify each other's records).
- [ ] Account export and deletion.
- [ ] Frontend registration, login, profile screens.

## M2 — Profile and resume management
- [ ] PDF/DOCX ingestion and structured extraction.
- [ ] User review and confirmation of extracted facts.
- [ ] Multiple resumes and versioned profile history.
- [ ] Skills, experience, education, language, location, and work authorization.

## M3 — Job-source connector framework
- [ ] Connector protocol, scheduler, retries, source health.
- [ ] Initial permitted connectors (public ATS endpoints, feeds, user imports).
- [ ] CSV/XLSX import and export.
- [ ] Normalization, deduplication, expiry, and source attribution.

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
- [ ] Next.js UI, accessibility, localization.
- [ ] Docker deployment guide, PostgreSQL, worker, object storage.
- [ ] CI, tests, security scanning, backup/restore docs.
- [ ] Contribution guide, issue templates, release process, privacy documentation.

## Release principle

Deliver a working, secure vertical slice before broad automation: a user can register, maintain a profile, add jobs, and see only their own records. Add AI and browser automation only after data isolation and approval controls are tested.
