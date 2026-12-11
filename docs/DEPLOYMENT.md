# Deploying to a production host

## Provision

For the default free-media profile, first follow [FREE_MEDIA.md](FREE_MEDIA.md) to provision models and optionally self-host S3. Gemini, Runway, commercial provider contracts and Polly credentials apply only when explicitly selecting `MEDIA_BACKEND=hosted`.

Use a Linux Docker host with Compose v2 or later, a persistent disk, DNS, inbound 80/443, and outbound HTTPS to the configured providers. Start with 4+ CPUs and 8+ GB RAM and measure your actual render times before increasing concurrency. Set up a private, versioned S3-compatible bucket whose **signed GET URLs** work from the public internet. Give the application read/write access only to that bucket. The included Windows SeaweedFS service is for loopback development.

Copy the source and `.env.example` to the host. **Do not copy the local `.env`, `.venv` or `.runtime`.** Create a fresh `.env` with mode `0600` in the deployment directory. Set:

- `ENVIRONMENT=production`, `STUDIO_HOST=studio.your-domain`, `ORIGIN=https://studio.your-domain` (no trailing slash).
- Generate independent random URL-safe values for `POSTGRES_PASSWORD` (bootstrap admin), `APP_DATABASE_PASSWORD` (application role), `REDIS_PASSWORD`, `ADMIN_PASSWORD` and `SECRET_KEY`. Generate `TOKEN_KEY` using `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`; keep a separate secure backup of it.
- Set `DATABASE_URL=postgresql+psycopg://studio:<APP_DATABASE_PASSWORD>@postgres/studio` and `REDIS_URL=redis://:<REDIS_PASSWORD>@redis:6379/0`. URL-encode non-URL-safe password characters. The initial DB script installs pgvector and creates a non-superuser application login.
- Configure the provider credentials and rights record in the [README](../README.md). Use an AWS role for Polly where possible. For a licensed audio file, mount it read-only into the production worker at `MUSIC_FILE`. No source code or frontend bundle should contain credentials.
- Configure Meta as described in [META.md](META.md). Put a real privacy policy/deletion procedure on your public domain. Confirm your own app's access level and professional account eligibility.

```sh
docker compose config --quiet
docker compose up -d --build
docker compose ps
curl --fail https://studio.your-domain/api/health
docker compose exec worker celery -A backend.app.worker:celery inspect ping
```

The migration must finish before the API, beat or workers start. Caddy serves the UI/API over HTTPS. PostgreSQL and Redis have no host-published ports. A single beat dispatcher feeds distinct production, release and observation queues so a long render need not occupy the release worker. The dashboard is same-origin, uses an HTTP-only session cookie, validates write origins, and scopes every account route to its owner.

Use **one beat**. Increase `worker` replicas only when the host, DB pool and provider quotas support it. Keep release workers available before scheduled slots. Monitor `.next_run`, `agent_runs`, `tool_executions`, failed/dead jobs, oldest queued slot, disk capacity, observation errors and provider usage. The maximum worker task duration is 40 minutes; individual provider/media operations have tighter timeouts.

## First release

Log in as `ADMIN_USERNAME`, authorize and confirm the test professional account, upload a permitted reference, inspect the style version, then resume. Check actual generation licences, reference analysis, the master and all ten QA records before the first approval. Confirm that Meta can fetch the signed HTTPS URL. Observe one real read-back and insight window before relying on a deployment. Pausing in the dashboard prevents new release requests; an accepted external request may already be in flight.

## Recovery, backups and updates

- `backups` creates a daily custom-format `pg_dump`, verifies its archive table of contents, and retains 14 days in the backups volume. Replicate encrypted backups off-host. Enable object-store versioning/lifecycle policies and back up the token encryption key separately. Redis persistence aids delivery; PostgreSQL remains authoritative.
- To rehearse restore, create a **separate** PostgreSQL/pgvector database with the application role. Restore into the new database with `pg_restore --exit-on-error --no-owner -U studio -d <new_db> <archive.dump>` after provisioning the extension. Verify the Alembic revision, account isolation, referenced S3 object digests and token-key access **with all release workers stopped**. Reconcile any publication spanning the backup/restore gap against Meta before resuming. Database rollback cannot undo an external post.
- If the broker is lost, restore Redis connectivity and restart beat/workers. Beat reconstructs wake-ups from SQL. If authorization expires, reconnect the same account, confirm and resume. A failed reference can be retried by re-uploading its identical bytes. Production retry resumes the failed checkpoint; a missed slot remains skipped.
- For upgrade, pause publishing, let active tasks finish, back up DB/objects, build the new image and run migrations before restarting workers. Keep both `TOKEN_KEY` and database credentials stable. Changing the bootstrap password in `.env` does not change an existing user's stored Argon2 hash.
- For multi-host deployment use TLS-enabled managed PostgreSQL (`sslmode=verify-full`) and Redis (`rediss://`), private networking, a secret manager, and a dedicated runtime role. Configure OTLP/Sentry as appropriate. The supplied Compose topology is a single-host deployment, not a high-availability cluster.

**Verification boundary:** Compose syntax and dependency configuration were checked on the build machine. Docker/WSL were unavailable; the production image, certificate issuance and backup restore drill still require a Linux deployment host. Local services and independent real renderers were executed natively.
