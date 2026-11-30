# JobPilot architecture

## Product and distribution

JobPilot is a public, open-source, self-hostable application. The initial release has no subscription tiers, billing system, or paid-only capabilities. A public demo deployment may be operated separately, but the repository must remain usable by anyone running their own instance.

## M1 deployment architecture

- **Web:** Next.js 15 / React 19, registration, verification, login, profile and account actions.
- **API:** FastAPI, JWT bearer authentication, SQLAlchemy, Pydantic validation.
- **Database:** PostgreSQL 16, schema managed with Alembic.
- **Email:** SMTP in hosted environments; development logs action links to the API container output.
- **Containers:** Docker Compose starts PostgreSQL, API and web application.

## Multi-tenancy and privacy

- Every user-owned row carries a non-null user_id; all reads, updates, deletes, exports, and background jobs are scoped to the authenticated user.
- Never trust a client-supplied user ID. Derive ownership from the verified access token.
- Use database constraints and indexes to enforce per-user uniqueness where appropriate.
- Keep uploaded CVs and generated documents private; use short-lived authorized download links.
- Encrypt integration credentials at rest; never log tokens, passwords, CV text, or application form contents.
- Provide account export and deletion workflows.
- A public hosted instance requires rate limits, email verification, abuse controls, backups, monitoring, and a privacy notice before accepting public registrations.

## Authentication

- Passwords are hashed with Argon2.
- Email verification and password-reset links are cryptographically random, one-time, expiring tokens; only token hashes are persisted.
- Password reset increments a per-user token version to invalidate previously issued access tokens.
- The first web client keeps bearer tokens in memory only; refresh loses the session. A production persistent browser session must use secure HttpOnly cookies and CSRF protection.
- SlowAPI rate limits are currently process-local. Deployments with multiple API workers or replicas must use a shared Redis-backed limiter before going public.

## Domain model (planned)

- User, Profile, ProfileExperience, ProfileSkill, ProfileEducation
- Resume, ResumeVersion, DocumentAsset
- JobSource, JobPosting, UserJob, JobMatch
- Application, ApplicationEvent, ApplicationDocument
- IntegrationCredential, WorkflowRun, AuditEvent

The M1 schema implements User, Profile, Job and AuthToken. Further entities are introduced incrementally.

## Job source connectors

A connector exposes capabilities and a normalized job payload. Sources should be added through documented, permitted interfaces: official APIs, public ATS endpoints, user-provided exports, feeds, or email alerts. Connector code must respect source terms, robots policies, rate limits, and authentication requirements. Do not bypass CAPTCHAs, access controls, or platform restrictions. LinkedIn and Indeed support must be based on permitted access methods, not assumed unrestricted scraping.

## Matching

- Default shortlist threshold: 70%, configurable per user.
- A score is a relevance estimate, not a probability of getting hired.
- Initial explainable dimensions: skills (30%), responsibilities (25%), experience (20%), seniority (10%), industry (10%), education/certifications (5%).
- Hard filters such as location, remote policy, employment type, salary, work authorization, and language requirements are separate from the similarity score.
- Show matched and missing requirements and allow users to correct extracted profile facts.

## Resume generation

Generated content must be grounded in user-confirmed profile facts and source resumes. Never invent employers, job titles, dates, degrees, certifications, skills, metrics, or achievements. Preserve user-approved base resume versions and maintain version history.

## Application workflow

1. Verify the job and destination are still active.
2. Prepare form answers from user-approved profile data.
3. Attach a selected tailored resume and show a complete preview.
4. Require explicit user confirmation before final submission.
5. Stop for CAPTCHA, MFA, unsupported questions, or uncertain data; let the user complete those steps manually.
6. Record the outcome and timestamp.

## AI provider abstraction

The core application must work without an AI key for account/profile/job CRUD. AI tasks use a provider interface selected by environment configuration. Users may bring their own API key; keys must be encrypted and must never be exposed to the browser or logs.

## Deployment and release gates

- Local development: Docker Compose.
- Before a public hosted deployment: configure SMTP, HTTPS, strong secrets, secure DB credentials, shared rate limiting, cookie/CSRF session design, backups, monitoring, abuse response, privacy notice, and account deletion verification.
- Run database migrations before app startup; do not rely on create_all in production.
