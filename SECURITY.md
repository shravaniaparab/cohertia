# Cohertia security and privacy

Report security issues to the operator address on Cohertia's Contact page. Share the affected feature and approximate time privately. Include the response's X-Request-ID when available. Keep credentials, tokens, account details and private reports out of GitHub issues and pull requests.

## Controls

- Production requires an HTTPS public origin. Cookies are Secure in HTTPS environments, HttpOnly and SameSite=Lax. The server accepts same-origin browser writes, rejects foreign Origin and cross-site Fetch Metadata values, and disables its OpenAPI, Swagger and ReDoc routes in production.
- Argon2 hashes passwords. SQLite stores session and verification/reset token hashes. Verification links are single-use, time-limited and require the correct active account. Password recovery revokes existing sessions. An unverified address change requires the account password and invalidates prior links and sessions.
- OAuth uses a single-use browser-bound state, PKCE and provider identity. A verified email is required for new OAuth accounts. Existing accounts are linked by an action initiated after recent sign-in, and matching emails alone cannot link identities.
- Recruiter and organiser approvals are separate. Workspace selection does not grant authority. Owner or member checks protect team projects, evidence files and event administration. Discovery and recruitment check opt-in and current team consent.
- Evidence attachments have per-file and team limits, valid filenames and membership checks. Attachments are returned as downloads. Restrict ingress body size and keep the SQLite volume and backups private.
- Production disables application access logs to avoid logging OAuth query strings and uses request IDs and status codes for error correlation. Email records indicate relay outcomes without storing message bodies, passwords or raw authentication links in that log.

## Data retention

Account deletion removes sign-in records and private account/profile data. Shared collaboration records can remain where teammates rely on them. An account deletion confirmation may retain its destination in the email queue until the message is processed or expires. The email worker expires pending notices after one day and removes delivery attempt records after 30 days. Set and review backup retention before launch and account for recently deleted data in backups and external provider activity.

## Production validation

Confirm the HTTPS and proxy boundary, database permissions, ability to restore backups, email sender authentication and live OAuth before opening registration. Automated checks and internal tests cover the paths described in DEVELOPMENT.md. This repository does not assert a formal security assessment or legal compliance. The operator must approve applicable privacy, terms, support and retention arrangements.
