# Prepare and deploy Cohertia

## Proposed architecture and cost

Run one paid Render Docker web service in Singapore for an initial deployment. The container builds React and serves it alongside FastAPI. Render terminates HTTPS, and the app uses its canonical HTTPS origin for cookies, email links and OAuth callbacks. Mount a 1 GB persistent disk at /var/data. Enable uptime checks against /api/health. The Blueprint keeps automatic deployment off for manual release review. It has not been applied to a live Render service. [Render web services](https://render.com/docs/web-services) · [Render disk behavior](https://render.com/docs/disks)

Listed pricing is approximately US$7.25 per month for a Starter instance and 1 GB of disk, before bandwidth overages, taxes, domain registration and separate backup storage. Confirm current pricing before approval. The Resend free tier lists 3,000 messages per month and 100 per day. [Render pricing](https://render.com/pricing?trk=public_profile__reactions-text) · [Resend pricing](https://resend.com/pricing)

SQLite is the only implemented database. It uses foreign keys, a five-second busy timeout, transactions, and WAL on SQLite versions containing the upstream WAL-reset fix. Older runtimes use the rollback journal. SQLite lets the repository retain its existing schema and authentic records while keeping one service and one disk. Schedule a maintenance window for redeploys. Measure write contention, disk growth, backup times and memory use before admitting public traffic. Supabase, Neon and Render Postgres are options for multiple instances or higher write throughput. Moving to Postgres requires porting SQLite-specific SQL and migrations, reconciling data and running concurrency and restore tests. [SQLite concurrency and WAL versions](https://www.sqlite.org/wal.html)

## Configure Render after approval

1. Review the current draft PR and wait for its Windows, Linux and container checks. In an authorised Render workspace, connect GitHub and apply the repository's render.yaml on cohertia-ecosystem-v2. Keep the service isolated from prospective users while configuring it. Use Render maintenance mode or an access restriction during acceptance as appropriate to the approved environment.
2. Confirm that the paid service has a persistent disk mounted at /var/data and exactly one instance. The production launcher refuses to start without the mount. It creates a private cohertia subdirectory, starts as an unprivileged service user after volume setup, and applies migrations against the persistent file during startup. The built image excludes local databases and environment files.
3. Use the assigned HTTPS origin or attach the owner-approved custom domain. For the default host the app can use RENDER_EXTERNAL_URL. With a custom domain set COHERTIA_ORIGIN to its exact HTTPS origin, without a path. Verify canonical navigation and provider callback URLs from that origin.
4. Enter production credentials in Render environment settings. Use COHERTIA_OPERATOR_NAME and COHERTIA_SUPPORT_EMAIL for the public contact, privacy and terms pages. Have the operator approve that content and the retention and backup schedule before opening registration.
5. Configure COHERTIA_TRUSTED_PROXIES only with verified proxy IPs or bounded CIDRs. Confirm that the edge is the only ingress and how it supplies the address of the visitor. Verify distinct browser clients are rate-limited independently. Leaving the setting empty ignores forwarded addresses, so requests may share the ingress IP's limit. Keep access logs free of OAuth query strings.
6. Deploy manually after secrets and storage are in place. Check the assigned URL from another device. Confirm /api/health is healthy, HTTP redirects to HTTPS, cookies are Secure, the API docs are unavailable, and an unauthorised cross-origin write is blocked. Set alerts for unavailability, recurring 5xx and SMTP rejections, low disk space and memory pressure before opening the service.

## Environment

| Name | Production setting |
| --- | --- |
| COHERTIA_ENV | production |
| PORT | Supplied by Render, with 10000 as the container fallback |
| COHERTIA_ORIGIN | Exact HTTPS URL if overriding Render's RENDER_EXTERNAL_URL |
| COHERTIA_DATA_MOUNT | /var/data |
| COHERTIA_DB | /var/data/cohertia/cohertia.db |
| COHERTIA_TRUSTED_PROXIES | Optional verified proxy IPs or CIDRs, comma separated |
| COHERTIA_OPERATOR_NAME, COHERTIA_SUPPORT_EMAIL | Approved public operator and contact details |
| COHERTIA_SMTP_HOST, COHERTIA_SMTP_PORT, COHERTIA_SMTP_TLS | smtp.resend.com, 587, starttls for the proposed provider |
| COHERTIA_SMTP_FROM, COHERTIA_SMTP_USER, COHERTIA_SMTP_PASSWORD | Verified sender address, resend username, and a sending key stored as the password |
| COHERTIA_GOOGLE_CLIENT_ID, COHERTIA_GOOGLE_CLIENT_SECRET | Production web OAuth client |
| COHERTIA_GITHUB_CLIENT_ID, COHERTIA_GITHUB_CLIENT_SECRET | Production GitHub OAuth app |

The Blueprint uses Resend port 465 with implicit TLS, which is also supported. Enter the sender and key in Render without editing the Blueprint. Keep the local .env and its OAuth clients separate. [Resend SMTP settings](https://resend.com/docs/send-with-smtp)

## Transactional email

Resend fits the existing SMTP interface with a small initial sending quota and supports a per-message retry key. Brevo also offers an SMTP-based free tier, Postmark offers SMTP with a smaller free test allowance, and Amazon SES offers SMTP with additional sandbox and production-access setup. Use one approved sending domain and a dedicated sending key. [Resend SMTP](https://resend.com/docs/send-with-smtp) · [Brevo free plan](https://help.brevo.com/hc/en-us/articles/208580669-FAQs-What-are-the-limits-of-the-Free-plan) · [Postmark pricing](https://postmarkapp.com/pricing/) · [SES production access](https://docs.aws.amazon.com/ses/latest/dg/request-production-access.html)

Add the actual DNS entries supplied by Resend for DKIM and the SPF return-path domain, then wait for domain verification. Review the existing DMARC policy and add or update the _dmarc TXT record with the domain administrator. Disable click tracking for security links so the browser receives the original verification or reset URL. Verify SPF, DKIM and DMARC in the headers of a message delivered to an authorised test inbox. [Resend domain verification](https://resend.com/docs/dashboard/domains/introduction) · [Resend DMARC guidance](https://resend.com/docs/dashboard/domains/dmarc)

Submit registration and recovery on the test deployment using that inbox. Confirm that each email arrives and that its link works once. Check provider activity for acceptance, delivery and bounces. Cohertia records relay outcomes without addresses or tokens in the attempt log. Acceptance by the relay does not prove an inbox received the message. If delivery fails, review sender verification, credentials, suppression and SMTP responses in the provider dashboard. Local SMTP tests exercise real protocol traffic over loopback and cannot validate an external sender or mailbox.

## Google and GitHub

- Google Cloud Console. Create or select a Web application OAuth client and configure the consent screen and audience. Register the exact redirect URL https://YOUR_PUBLIC_DOMAIN/api/auth/oauth/google/callback. Use an authorised test user for acceptance and publish the consent screen if required for your audience. Preserve the local client and callback. [Google OAuth web applications](https://developers.google.com/identity/protocols/oauth2/web-server)
- GitHub developer settings. Register a production OAuth app with the canonical HTTPS homepage and https://YOUR_PUBLIC_DOMAIN/api/auth/oauth/github/callback as an authorised callback. Store the credentials in Render. Test a GitHub account with a verified primary email. [GitHub OAuth app configuration](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/creating-an-oauth-app)
- For each provider, test both new account onboarding and sign-in on an existing connected account. An unlinked same-email account must use its existing sign-in method, or password recovery, before linking. Confirm reauthentication and explicit confirmation on a disposable account before testing deletion.

## Backup, restore and migration

Run the following as the data directory owner from the running service, or use a maintenance shell with equivalent permissions. Use an encrypted backup destination and a unique filename for each snapshot. Retain a separate encrypted copy outside the service disk.

```sh
python -m backend.app.backup create /private-backups/cohertia-YYYY-MM-DD.db
python -m backend.app.backup check /private-backups/cohertia-YYYY-MM-DD.db
```

The snapshot command uses SQLite's online backup API and checks integrity and foreign keys. Avoid raw copies of a live database file. Rehearse restore against a separate authorised environment. For recovery, stop writes and take a rescue snapshot if possible. Put a verified snapshot in a new filename in the private mounted directory, owned by service UID/GID 10001, then point COHERTIA_DB at it and restart. Keep the old file and its sidecars for rollback and investigate before deleting them. Confirm migrations, login, private profiles, registrations, uploads and recent submissions. Only transfer authentic records selected by the owner through an approved encrypted path. [SQLite Backup API](https://www.sqlite.org/backup.html)

## Launch acceptance

After approval, test registration, real verification and reset, Google and GitHub, session revocation, account deletion, profile persistence after restart, builder matching through project evidence, verified recruiter discovery and offers, organiser event registration and judging, and desktop and mobile access. Use a separate database for synthetic test accounts. Confirm backups, restoration and the actual public URL before announcing launch. Public deployment, provider delivery, production OAuth, remote monitoring, provider DNS and live acceptance are still pending.
