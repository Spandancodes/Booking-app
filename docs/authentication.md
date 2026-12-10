# Authentication

Registration normalizes email, hashes the password with Argon2id and delivers a random single-use verification link by SMTP. Only hashes of action tokens are stored. The UI reads links from URL fragments to keep tokens out of proxy access logs. Duplicate registration returns a generic response. Passwords require 12–128 characters with letters and numbers.

Login issues a 10-minute HS256 JWT plus a 30-day random rotating refresh token by default. Both live in HttpOnly SameSite=Lax cookies; production cookies are Secure. Cross-site Fetch Metadata is rejected on mutations. A readable CSRF cookie must match `X-CSRF-Token` on authenticated mutations; Origin, when present, must match FRONTEND_URL. Login and registration are origin-checked as well. No localStorage authentication is used.

Refresh locks the user and then row-locks/reloads the presented token, marks it consumed and issues a successor in the same family. Presenting a consumed token revokes the family. API authentication also checks the database session and active user status, making revocation immediate. Logout revokes the current family; password changes and reset revoke every session. Reset invalidates all outstanding reset tokens.

The frontend shares one pending refresh promise among concurrent requests, uses Web Locks across supported browser tabs, detects cookie changes and retries an API call once. Login/logout clear previous-user private query caches. Protected content mounts only after `/users/me` succeeds. Email verification gates membership and administrative operations.

Google OAuth returns 503 unless credentials are configured. The redirect uses a signed, HttpOnly, ten-minute state cookie and PKCE. The callback validates state, exchanges the code server-side and retrieves identity directly from Google's HTTPS userinfo endpoint using the exchanged access token; it requires verified email. ID tokens are not used as identity evidence. Existing local accounts are never automatically linked by email. Provider subjects are uniquely bound to identities. Live Google authentication remains unverified without credentials.

Rate limits are 20 POST requests per IP per auth endpoint per 15 minutes, excluding logout/refresh, in process memory. Run a single worker and configure trusted proxy boundaries; deploy an edge limiter before using multiple workers. SMTP failures return a generic 503; registration commits only on successful delivery.

See [Phase 1.1 acceptance](phase-1-acceptance.md) for unexecuted backend tests. Concurrent reuse strictly revokes the family; no grace-window bypass is implemented.
