# Cohertia

Cohertia helps people find teammates, build projects, demonstrate their skills, and discover career opportunities. The application uses the existing FastAPI, SQLite, React and TypeScript stack and retains Cohertia’s complementary team formation engine.

## Run locally

Use Python 3.11 or later with SQLite 3.35 or later, and Node.js 22 or later. Run the backend from the repository root.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r backend/requirements.txt
uvicorn backend.app.main:app --reload --port 8001
```

Run the frontend in a second terminal.

```sh
cd frontend
npm ci
npm run dev
```

Copy the settings from .env.example to .env if you do not have a local file yet. Open http://localhost:5173. Vite forwards API calls to port 8001 unless COHERTIA_DEV_API is set. Keep COHERTIA_ORIGIN identical to the URL you open in your browser. New databases start without users, teams, challenges, or listings. Set up SMTP or an OAuth provider before creating your first account.

### Email

Set `COHERTIA_SMTP_HOST`, `COHERTIA_SMTP_PORT`, `COHERTIA_SMTP_FROM`, and any required `COHERTIA_SMTP_USER` and `COHERTIA_SMTP_PASSWORD`. Set `COHERTIA_SMTP_TLS` to `starttls` or `ssl` according to your provider. The `local` setting supports a loopback-only test mail server such as Mailpit.

Registration requests an expiring verification link through the configured SMTP relay. Sign in with the account you created when opening the link, then confirm it. You can resend after the 45-second cooldown, check verification status, or correct an unverified address after entering your password. Password reset links expire after 30 minutes and invalidate existing sessions when used. Settings lists active sessions and controls optional team, recruitment and deadline emails. A relay acceptance is distinct from inbox delivery. Production sender setup and acceptance are in [Deployment](DEPLOYMENT.md).

### OAuth and GitHub

Set each provider's client ID and secret in `.env`. Configure a web OAuth application with the exact callback matching your Cohertia origin.

| Provider | Variables | Callback |
| --- | --- | --- |
| Google | `COHERTIA_GOOGLE_CLIENT_ID`, `COHERTIA_GOOGLE_CLIENT_SECRET` | `<COHERTIA_ORIGIN>/api/auth/oauth/google/callback` |
| GitHub | `COHERTIA_GITHUB_CLIENT_ID`, `COHERTIA_GITHUB_CLIENT_SECRET` | `<COHERTIA_ORIGIN>/api/auth/oauth/github/callback` |

A provider must attest to a verified email for a new OAuth account. To link a provider to an existing account, sign in first and use the integration controls. Cohertia stores the provider’s account identifier and the GitHub metadata it retrieves. GitHub access tokens are used during authorization and are not retained. Refreshing GitHub data runs authorization again. A failed metadata request leaves the connection intact and labels any previously fetched data with its timestamp.

GitHub data covers the first 30 recently updated public repositories owned by the account and up to 30 recent public events. The languages are each repository’s GitHub primary language. This information describes the account and its public activity.

### Reviewer setup

A deployment operator grants the reviewer role after the person has registered and verified their account.

```sh
python -m backend.app.admin reviewer@your-domain.example
```

Append `--revoke` to remove reviewer access. Finish onboarding and select Reviewer from the workspace switcher. Reviewers verify affiliation and evidence manually and resolve disputes. A second reviewer is required to resolve a dispute.

### Account categories and permissions

Builders complete the collaboration profile, choose professional identities, and get dedicated matching, projects, portfolio and job navigation. Recruiters and organisers use separate affiliation forms and see an approval status while their applications are reviewed. Account selection alone grants no professional permissions. Reviewer approval unlocks recruiter discovery and publishing for recruiter accounts, or challenge publishing for organiser accounts. These permissions are checked independently on the API. Existing recruiter approvals and builder profiles are preserved. Use Settings to apply for another role and the workspace switcher after it is approved. Affiliation changes on approved accounts currently require operator review.

## Build and deploy

```sh
npm --prefix frontend ci
npm --prefix frontend run build
uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

The backend serves the built frontend and API on the same origin. For Render setup, OAuth callbacks, SMTP and DNS, the SQLite volume and recovery, and operating costs, see [Deployment](DEPLOYMENT.md). Production safeguards and known limits are documented in [Security](SECURITY.md). The Blueprint prepares configuration for operator review.

The app creates its schema and runs the numbered SQL migrations in `backend/app/migrations/` at startup. Each applied migration is recorded in `schema_migrations`. To run the same migration step separately with the configured environment:

```sh
python -c 'from backend.app.database import init_db; init_db()'
```

The default database path is `backend/cohertia-live.db`. The prototype’s committed database contained synthetic profiles and activity. Start with a new database and move authentic records only after confirming ownership, consent, and provenance. Additive migrations preserve the base workspace tables but do not convert prototype personas into sign-in accounts. Keep database snapshots out of the source tree.

Sessions use HttpOnly, SameSite cookies, require HTTPS outside loopback development, and have a renewable seven-day lifetime and a thirty-day absolute limit. Team membership, recruiter approval, and reviewer access are enforced by the API. Recruiter visibility is opt-in. Team discovery requires a real project submission and consent from every current member. Files uploaded as project evidence are stored in SQLite and served as downloads to current team members.

## Testing

OAuth users can verify their linked identity from the deletion dialog in Settings. A successful callback reopens the dialog. The user must type `DELETE` and submit a separate request to remove the account. Password users confirm with their current password. Provider configuration uses the existing OAuth clients and callback URLs.

Profile setup suggests the browser's time zone and saves the selected IANA identifier with the personal details step. The searchable list uses the backend time zone database. Install the backend requirements on Windows to include `tzdata`. Education and professional experience are optional.

Run `python -m unittest backend.tests.test_deletion_reauth -v` for isolated handler tests covering identity mismatch, session rotation, final confirmation and migration replay. These tests mock the provider exchange. A live acceptance check needs a disposable account with a connected provider.

```sh
python -m unittest discover -s backend/tests -v
npm --prefix frontend run build
```

The API suite starts temporary databases and checks registration, verification, account deletion, session expiry and renewal, OAuth state and linking, rate limits, onboarding, matching consent, workspace access, project submissions, evidence disputes, and recruiter visibility. Provider callbacks and SMTP failure cases use test doubles. Prototype fixture files are under `backend/tests/fixtures/` and are excluded from live startup.

## Scope and dependencies

- Matching is initiated from Discover. It ranks compatible pool members using the existing solver, profile skills and work preferences, then records a proposal. All participants must consent before a workspace is created. Match results depend on who has opted in. The solver uses approximate quarter-hour schedule overlap and current time-zone offsets.
- Cohertia records completed tasks, uploads and submissions on profiles. Contributors can attach a recorded submission or received peer review to skill evidence. Skill classifications reflect human review of actual supporting work or external assessment results. The app does not deliver or score coding assessments itself.
- Verified employers publish their own listings and application links. Listings can be closed by their publisher. No external job feeds are configured. Applications are completed at the publisher’s URL.
- Messages are authenticated team conversations. They refresh on demand. Separate direct messaging and real-time delivery are outside this release.
- Profile pictures use user-provided image URLs. Project evidence files are limited to 5 MiB each and 50 MiB per team.
- SQLite is suitable for a single deployment on a persistent volume. A horizontally scaled deployment needs a shared database, asset storage, and operational capacity testing. Configure production email and OAuth credentials and validate each provider callback before launch.

## External challenge discovery

Anyone can browse reviewed external challenges on the public homepage and in Explore, including archived listings. Builders can suggest a public official HTTPS link in Discover challenges. A different reviewer checks the source, organiser, availability and publication permission before listing it. Approval records the reviewer’s timestamp. Published entries distinguish the listing platform from the organiser and link to the original and any supplied official registration page. Dates and other facts can be left unspecified. External registration and submissions go through the original organiser. Saved lists are private. Recommendations show matches against self-reported skills, interests and learning goals, with suggested skills labelled separately from the source’s requirements.

The test suite exercises submission and review with a real [archived NASA Space Apps challenge](https://www.spaceappschallenge.org/2025/challenges/a-world-away-hunting-for-exoplanets-with-ai/), using an isolated database. Live databases receive no seed listings. Use the source’s public page to confirm the current status and only reproduce text you are permitted to share.

| Source | Available path |
| --- | --- |
| NASA Space Apps and Smart India Hackathon | Reviewed links to official archives or event pages. [NASA archive](https://www.spaceappschallenge.org/2025/challenges/) · [SIH official finale](https://finale.sih.gov.in/event/NC025) |
| Devpost | Reviewed official links. Automated collection is disabled. [Devpost terms](https://info.devpost.com/legal/terms-of-service-1) |
| Kaggle | Reviewed official links. The official competition tooling is available, but feed credentials, permission to republish, and live ingestion are unverified. [Kaggle competition documentation](https://www.kaggle.com/docs/competitions) |
| MLH, Unstop, HackerEarth and independent organisers | Reviewed official links when the source can be confirmed. No approved and tested feed is configured. |

Scheduled synchronisation, automatic withdrawal detection, and live adapters need a permitted source and integration tests. Older imported links without a review record carry a warning.

### Matching around a challenge

Builders can join matching for a particular challenge independently of the general pool. The existing optimizer proposes consenting builders with complementary tracks, taking known team-size bounds, listed skills, commitment and schedule compatibility into account. A successful proposal attaches the challenge to the project and displays official links when available. Proposals explain skill coverage, gaps and estimated overlap. Team projects link to challenge recommendations based on the team’s aggregate interests and listed skills. Match scores currently use self-reported skills. Cohertia does not infer eligibility or register the team with an external organiser.

## Organiser portal and partnerships

Approved organisers can publish native events, add problem statements and announcements, view registrations and team submissions, assign verified judges, and record participation and achievements. Builders can register individually when the team-size range allows it. A team member can register an active team after linking the event in its project. Judging submissions are visible to the event owner and assigned judges, and judges cannot score their own team. Organisers can publish results in announcements. Automated aggregation and public judge rankings are pending.

The public partnership form sends requests to a private reviewer queue. A reviewer can approve or decline with a recorded rationale. Approval records the partnership decision without assigning any native event a partner badge. Linking approved partnerships to organisations and displaying the badge, organisational co-ownership, and dedicated event analytics remain pending.

## Recruitment pipeline

Verified recruiters can shortlist consenting individuals and teams, move entries through private pipeline stages, and compare shared evidence with skills requested in one of their own open listings. Overlap is shown as matched skills and gaps. The comparison uses shared evidence and listing requirements. Name and demographic attributes are excluded from ranking. Check eligibility, location, availability and employment details separately before making a proposal.

Individuals can accept or decline proposals in Cohertia. If they stop sharing their candidate profile or evidence, pending individual offers are withdrawn and their profile disappears from recruiter shortlists and search. Team proposals support project contracts, group internships and whole-team hiring. An offer requires all current members to agree. Recruiter-published listings use official application links, and proposals use in-app delivery. External job feeds, general-purpose direct messaging and automated recruitment-stage changes remain pending.

See [Architecture](ARCHITECTURE.md) for role boundaries and data flows, and [Development](DEVELOPMENT.md) for migration and verification commands.
