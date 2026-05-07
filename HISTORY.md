# CTAE Project — Build Log

> Chunked Text Analysis Engine: audio transcription + NLP analysis pipeline.

---

## Wave 1 — Project Scaffold

- Created project directory structure under `audio-app/`
- Added `requirements.txt` with pinned dependencies (FastAPI, Uvicorn, WhisperX, python-dotenv, rq, redis, httpx, pydantic, aiofiles, jinja2, etc.)
- Added project configuration files:
  - `.env` — environment variables (paths, model names, secrets)
  - `.gitignore` — Python + OS + IDE patterns
- Defined Pydantic schemas in `src/schemas.py`:
  - `JobStatus` enum (`queued`, `processing`, `completed`, `failed`)
  - `JobResponse`, `JobListResponse`, `ErrorResponse`, `HealthResponse`
- Defined database layer in `src/database.py`:
  - In-memory `dict[str, JobResponse]` store
  - `create_job()`, `get_job()`, `update_job_status()`, `list_jobs()`
- Built FastAPI application skeleton in `src/main.py`:
  - Lifespan handler (startup/shutdown)
  - CORS middleware
  - Jinja2 template directory setup
  - Placeholder route stubs

## Wave 2 — Core Services

- **Audio validation** (`src/services/audio.py`):
  - `validate_audio()` checks file extension, MIME type, duration ≥ 2 min
- **WhisperX transcription** (`src/services/transcription.py`):
  - `transcribe_audio()` loads WhisperX model, runs `transcribe()`, aligns with `load_align_model()` + `align()`
  - Returns structured `TranscriptionResult` with segments, word-level timestamps, language
- **Ollama analysis** (`src/services/ollama.py`):
  - `analyze_transcript()` sends full transcript to Ollama via HTTP API
  - Prompt engineered for call-centre QA: summary, sentiment, PII redaction, CSAT score, agent talk ratio
  - Returns parsed JSON analysis
- **RQ job queue** (`src/services/queue.py`):
  - `enqueue_job()` pushes `process_job` task to Redis-backed RQ queue
  - `get_job_status()` polls RQ for job state
- **Storage service** (`src/services/storage.py`):
  - `save_audio()` / `get_audio_path()` — file I/O under `UPLOAD_DIR`
  - `save_result()` / `load_result()` — JSON persistence under `RESULTS_DIR`
- **Health & errors** (`src/services/health.py`, `src/services/errors.py`):
  - `check_health()` pings Redis, Ollama, storage
  - `AppError` exception class + handler
- **Worker** (`src/worker.py`):
  - `process_job(job_id)` — orchestrates: validate → transcribe → analyze → persist → update status

## Wave 3 — REST API Endpoints

- `POST /upload` — accepts audio file, validates, creates job, stores file, enqueues, returns job ID
- `GET /status/{job_id}` — returns current job status
- `GET /result/{job_id}` — returns full transcription + analysis
- `POST /integrate/todoist` — placeholder endpoint for Todoist integration
- `POST /integrate/calendar` — placeholder endpoint for Google Calendar integration
- All endpoints return structured JSON via Pydantic schemas

## Wave 4 — Web UI

- **Base layout** (`templates/base.html`):
  - Bootstrap 5 CDN, responsive nav bar, dark theme
- **Upload page** (`templates/upload.html`):
  - Drag-and-drop file zone, progress bar, AJAX polling to `/status/{id}`
- **Status page** (`templates/status.html`):
  - Real-time status display, auto-refresh via `meta refresh`
- **Results page** (`templates/result.html`):
  - Formatted transcript segments, sentiment badge, CSAT score, agent/caller word clouds, speaker timeline
- **Jobs list** (`templates/jobs.html`):
  - Table of all jobs with status badges, links to status/result pages
- Routes wired in `src/main.py` using Jinja2Templates

## Wave 5 — Testing

- Installed `pytest`, `httpx`, `pytest-asyncio`
- Created `test/` directory with 32 tests across 9 modules:
  - `test_schemas.py` — enum values, response models
  - `test_audio.py` — validation logic edge cases
  - `test_api.py` — endpoint integration via `TestClient`
  - `test_status.py` — job lifecycle transitions
  - `test_result.py` — result retrieval + error handling
  - `test_integration.py` — Todoist/Calendar endpoints
  - `test_health.py` — health check responses
  - `test_storage.py` — file save/load roundtrip
  - `test_errors.py` — error schema + handler
- Pytest configuration in `pyproject.toml` (asyncio_mode = "auto", testpaths)

## Wave 6 — Deployment & Documentation

- Systemd service files:
  - `ctae-api.service` — FastAPI/Uvicorn
  - `ctae-worker.service` — RQ worker
  - `ctae-cleanup.timer` + `ctae-cleanup.service` — daily purge of old uploads
- Sample audio script (`scripts/get-sample-audio.sh`) downloads a 2-min call recording
- `README.md` — project overview, setup instructions, usage
- `ARCHITECTURE.md` — system design diagram, component descriptions, data flow

## Tailscale — Network Access

- `scripts/tailscale-serve.sh` — configures `tailscale serve` to proxy the API port
- Tailscale systemd variant (`ctae-api.service` with `Tailscale` dependencies) for devices behind Tailscale
- Ensures API is reachable over Tailscale network without public exposure

---

## 2026-05-05 — Bug Fixes & Performance

### Bug Fixes

- **Analysis JSON parsing** — `PROMPT_TEMPLATE` had unescaped `{`/`}` in JSON structure, causing `KeyError` on every `format()` call. Fixed by doubling braces (`{{`→`{`). Closes Issue #15 (malformed JSON causing all jobs to fail).
- **Multi-strategy JSON extraction** — Added `_try_parse_json()` with 3 strategies: direct parse, fenced code extraction, and first `{...}` block extraction. Much more robust against model outputting partial/malformed JSON.
- **Duplicate OLLAMA_MODEL** — Removed duplicate line in `.env` that had accumulated.

### Performance

- **WhisperX model caching** — `_model_cache` at module level in `TranscriptionService`, reused across RQ worker invocations. Saves ~30s model-load time per job.

### Minor

- Switched to `qwen2.5:7b-instruct` from `gemma4` GGUF model — more reliable JSON output, faster inference on CPU.
- `num_predict` increased 512 → 1024 to prevent output truncation.
- All 32 tests passing.
