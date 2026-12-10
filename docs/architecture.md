# Architecture

Next.js App Router serves the account portal and proxies same-origin `/api/v1` requests to FastAPI over Docker networking. The browser only sees localhost or the deployed public origin. React Hook Form and Zod validate inputs, TanStack Query caches private API responses, and the API validates every input independently. Tailwind and a local shadcn-style Button provide a minimal presentation layer.

FastAPI uses modular routers, shared authentication dependencies, asynchronous SQLAlchemy sessions and PostgreSQL constraints. Each request dependency opens a function-scoped transaction that finishes before the response is sent; errors roll it back. Rotation uses row locks; reuse revocation deliberately commits before returning a rejection. One backend process is assumed for the in-memory rate limiter. No Redis or background queue is required.

Compose gates backend startup on the one-shot Alembic migration and gates frontend on backend readiness. PostgreSQL has a private network endpoint and persistent volume. Mailpit exists in local automatic/explicit development overrides and the isolated test stack. SMTP delivery occurs before transaction commit; a delivery failure rolls back registration, and occasional delivered links may therefore become invalid if a later commit fails. A transactional outbox is a future reliability improvement.

The current implementation keeps queries close to service handlers rather than introducing pass-through repository layers. No public student search or profile API exists.

Phase 1.1 isolates pytest and live-browser databases in compose.test.yaml and separates frontend build/runtime images. See [engineering walkthrough](engineering-walkthrough.md) and [acceptance report](phase-1-acceptance.md).
