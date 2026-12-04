# Cohertia architecture

The React client and FastAPI server share an origin in production. SQLite stores accounts, sessions, permissions, discovery, projects, and recruitment state. The numbered migrations run during startup. The live app starts with empty product data.

## Roles and permissions

| Workspace | Access |
| --- | --- |
| Builder | Verified account and completed builder profile for participation in matching and events. Team access also requires membership. |
| Recruiter | Verified account and an independently approved recruiter affiliation. Discovery requires builder and team sharing consent. |
| Organiser | Verified account and an independently approved organiser affiliation. Event management additionally checks ownership. |
| Reviewer | Operator-assigned access. An applicant cannot approve their own request. |
| Judge | An approved event organiser assigns an existing verified account to one event. The judge sees eligible submissions for that event and cannot evaluate work from their own team. |

The workspace switcher controls navigation. Authorization uses the active account’s roles and ownership for each request. The selection cannot grant privileges.

## Data flows

- An official external link enters a private queue. A reviewer checks it, and approval publishes attribution and a record of the review. External organisers keep control of their registration and submission processes.
- Challenge matching uses a dedicated interest pool, with the same optimizer and mutual consent flow as team-first matching. New challenge-based teams start with the selected challenge attached to their project.
- Native events use existing team projects for collaborative submissions. Event owners manage participants, and assigned judges score eligible submissions.
- Recruiter recommendations compare shared reviewed skills with the recruiter’s own published requirements. Individual offers and whole-team decisions remain separate, with privacy changes enforced on reads and pending offers.

Integration and workflow limitations are tracked in the [README](README.md).

## Authentication and storage

Password accounts are verified through a link scoped to the account's current address and purpose. OAuth accounts register directly from a provider-verified email. Signed-in settings control connected identities, optional email and active sessions. Relaying verification and recovery is synchronous and bounded, and one-time links are kept as hashes. Security and opt-in notices use the SQLite outbox, with a worker leasing jobs after commit and retrying temporary SMTP failures. The temporary recipient required for account deletion or a public partnership confirmation is separate from the attempt log.

Account and session state lives in accounts, auth_sessions, auth_tokens and external_accounts. Profile sections persist in profile_details, and matching fields are also updated on users. Team proposals, memberships, projects, registrations, judged submissions and recruitment each use their own tables with foreign keys. Public discovery projects a subset of reviewed challenge data and contains no account or saved-state information.

Production uses one HTTPS origin, one container and a private persistent volume, with local-provider and host settings kept separate. SQLite schema changes are versioned. WAL is enabled only on versions with the upstream reset fix. See [Deployment](DEPLOYMENT.md) for the production and recovery lifecycle.
