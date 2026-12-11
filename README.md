# Cutroom · A production desk for solo video creators

Built by Harsh Ranjan at IIT Delhi.

**[Watch the 28-second sample: Why doesn't this pencil drop?](https://raw.githubusercontent.com/harrsh1/cutroom-studio-public/main/demo/falling-together.mp4)** · [Read the captions](demo/falling-together.srt) · [Inspect the production code](productions/falling_together/)

<img src="demo/cover.jpg" alt="Cover of the pencil-in-orbit science short" width="220">

Cutroom brings the brief, rendered video, captions and approval queue into one desk. The interesting engineering question is what happens *after* an editor says yes: approval is tied to the render digest and caption, so a changed cut cannot inherit approval. The sample above is an original local render; you can watch it without connecting an Instagram account.

**A short tour through the source**

1. [Film renderer](productions/falling_together/render.py): see how five scenes become one vertical science short.
2. [Verification](productions/falling_together/verify.py): compare the final encoded frames and audio with the intended edit.
3. [Publishing policy](backend/app/harness/policy.py) and [publication tests](tests/test_publication_safety.py): follow the cut from human approval through retries and verification.

## Studio setup

Cutroom is an account-scoped production system for Instagram professional accounts. The React console, FastAPI API, PostgreSQL workflow ledger, Celery scheduler/workers and video renderers run independently of this conversation.

For the full studio, see the [deployment guide](docs/DEPLOYMENT.md) and [implementation and verification report](docs/REPORT.md).


## Use the studio

**Uploading the four finished local Reels?** Open **Publishing calendar → Verified local Reels** and follow [the automatic uploading guide](docs/AUTOMATIC_UPLOADS.md). Existing cuts can be scheduled without generating new videos or using an OpenAI key.

1. Configure the services in the table below. Restart the API and workers after changing environment settings.
2. In **Instagram accounts**, connect using Business Login for Instagram. Select the returned account and confirm its identity. Repeat OAuth to authorize a different account. Selecting a workspace changes which account's data and controls you see. Each account has its own publishing switch.
3. In **Settings**, set the niche. Set `RESEARCH_FEED` to an authorized, relevant public feed. The default is NASA Science. Enable only research sources you are permitted to use.
4. Upload MP4/MOV references under **Reference library**. Reference analysis is asynchronous and can run while publishing is paused. The studio accepts 1–120 seconds per reference, default limit 80 MB. Re-upload a failed reference after fixing its provider configuration to retry it.
5. **Resume automation** on the confirmed account. The scheduler creates productions for the next three slots, four hours apart by default. Production starts ahead of those slots.
6. Open **Approval queue** to watch a signed preview, inspect the brief, caption and ten checks, then approve or reject that specific cut. The fifth *verified, explicitly approved* publication unlocks autonomous mode on that account. An approval alone does not advance the counter.
7. Inspect actual metrics under **Performance**, and compare treatments under **Experiments**. Unavailable metrics remain missing. Settings can disable autonomy, pause the pipeline or stop publishing. A stop cannot recall a request Meta has already accepted.

## Free local media profile

`MEDIA_BACKEND=local` keeps **OpenAI text generation and embeddings** as the only metered AI calls. Kokoro-82M (`af_heart`) narrates, Whisper base.en transcribes, Wan 2.1 generates stills and clips, and Gemma 4 E2B reviews time-labelled frame samples and the actual audio track. All four run on your hardware. Rendering uses FFmpeg; the score and sound effects are original, locally generated audio. This English-language profile does not require AWS, Runway or Gemini accounts. A missing model stops the stage; it does not trigger a paid fallback.

See [free media installation, voice preview and public HTTPS setup](docs/FREE_MEDIA.md). **Settings → Local narration preview** plays a real Kokoro sample after installation.

## Required services and credentials

| Service | Configure | Used for |
|---|---|---|
| Meta | `INSTAGRAM_APP_ID`, `INSTAGRAM_APP_SECRET`, `ORIGIN`, `GRAPH_VERSION` | Instagram **App** credentials, HTTPS callback and versioned Graph API. No password collection. |
| OpenAI | `OPENAI_API_KEY`, `LLM_MODEL` | Structured research, strategy, script checks, metadata and semantic embeddings. |
| Local media | Dedicated GPU recommended for Wan; `LOCAL_MODEL_DIR`, `DIFFUSION_CLI`, `REVIEWER_CLI`, `LOCAL_VOICE` | Local stills, clips, speech, transcription and review. No API credentials. |
| Optional hosted media | Only with `MEDIA_BACKEND=hosted`: `RUNWAY_API_KEY`, `GEMINI_API_KEY`, AWS Polly credentials/role and OpenAI image/ASR access | Explicitly opts into the older **metered** media backends. |
| Usage rights | Optional `MUSIC_FILE` and `MUSIC_LICENSE`; `ASSET_RIGHTS_RECORD` required only for hosted media | Local generation records the model-specific licences in each asset manifest. A configured music file must be a rights-cleared WAV. |
| Object storage | `S3_BUCKET`, `S3_REGION`, optional `S3_ENDPOINT`, `S3_PUBLIC_ENDPOINT`, `S3_ACCESS_KEY`, `S3_SECRET_KEY` | Private content-addressed assets. For AWS S3 you may use a role instead of explicit credentials. The signed **GET** endpoint must be reachable by Meta over HTTPS. Provision the bucket first. |
| Infrastructure | `DATABASE_URL`, `REDIS_URL`, `SECRET_KEY`, `TOKEN_KEY`, `ADMIN_USERNAME`, `ADMIN_PASSWORD` | PostgreSQL with pgvector, broker/session store, session binding and encrypted tokens. Docker bootstrap also uses `POSTGRES_PASSWORD`, `APP_DATABASE_PASSWORD`, `REDIS_PASSWORD`, `STUDIO_HOST`. |
| Monitoring | Optional `SENTRY_DSN`, `OTLP_ENDPOINT` | Error events and stage spans. OTLP expects an HTTP trace endpoint (usually `/v1/traces`). |

`Settings` reports configured providers, not a claim that a provider accepted a request. `.env.example` is a template, not a credential file.

## Local Windows development

The current workspace already has a virtual environment, frontend dependencies and loopback infrastructure under `.runtime/`. No Docker daemon is required for this local installation.

```powershell
# From the repository root:
.\scripts\start-local.ps1
.\scripts\stop-local.ps1 -AppsOnly     # stop API, beat and worker before changing settings
.\scripts\start-local.ps1
```

On a fresh **Windows x64** machine, install Python 3.10+, Node 22.9+ with npm, and Chrome. Run `.\scripts\install-local.ps1`. The script installs pinned portable PostgreSQL, pgvector, Redis, SeaweedFS, FFmpeg and ffprobe, generates local secrets and runs the migration. Set `CHROME_BINARY` if Chrome is installed elsewhere. On another machine, generate a new `.env`; local binary paths are machine-specific. `stop-local.ps1` without `-AppsOnly` stops local data services as well. It does not erase data.

| Local service | Address |
|---|---|
| Dashboard and `/api` | `127.0.0.1:8080` |
| PostgreSQL | `127.0.0.1:55432` |
| Redis | `127.0.0.1:56379` |
| SeaweedFS S3 | `127.0.0.1:59000` |

Local asset URLs and localhost callbacks are not public hosting. Use [self-hosted storage and HTTPS](docs/FREE_MEDIA.md#publishing-from-your-own-hardware) for live Meta use.

## Tests and reproduction

```powershell
.\.venv\Scripts\python -m pytest -q
npm.cmd --prefix frontend run build
Push-Location frontend
node smoke.mjs
Pop-Location
```

The integration suite uses a fresh PostgreSQL schema, a new private bucket and a separate Redis DB on the configured local services. It refuses production mode. The PostgreSQL test user needs `CREATE SCHEMA`; the test storage user needs create/delete bucket permission. The suite executes real FFmpeg and Remotion renders, actual Celery delivery, browser-session OAuth flows against **mocked HTTP responses**, correction, lost-response recovery, per-account approval gates and simulated insights. `tests/fixtures_ai.py` is explicitly a test double: its audio is a waveform, not speech. It cannot be selected by a production worker.

Set `CUTROOM_EXPORT_FIXTURE=1` before running the suite to save a labelled render and QA evidence under `.runtime/test-evidence/`. The browser smoke test signs into the running local console and visits all fifteen views. It does not connect an Instagram account.

## Repository map

| Path | Responsibility |
|---|---|
| `frontend/src/`, `frontend/video/` | Responsive studio console and Remotion composition |
| `backend/app/api.py`, `security.py`, `main.py` | Authenticated HTTP boundary, OAuth, uploads, controls, account isolation |
| `backend/app/models.py`, `migrations/` | 31 application tables, frozen initial DDL, UUID keys, JSONB evidence and vector retrieval |
| `backend/app/harness/` | LangGraph stage dispatcher, SQL checkpoints, job mutexes and publish fence |
| `backend/app/agents/` | Research, strategy, scripting, reference learning, production, editing, QA, metadata and performance analysis |
| `backend/app/integrations/` | Narrow typed AI, Meta and object-storage adapters |
| `backend/app/worker.py`, `scheduler.py` | Durable wake-ups, dispatch, observation windows, reference ingestion |
| `video_engine/` | Validated media utilities, audio mix, subtitle composition and export |
| `docker/`, `docker-compose.yml` | Production packaging, TLS ingress, DB initialization and backups |
| `tests/`, `frontend/smoke.mjs` | Unit, provider-contract, integration, simulated end-to-end and browser tests |

See [workflow invariants](docs/WORKFLOW.md), [Meta integration notes](docs/META.md), and [deployment](docs/DEPLOYMENT.md).
