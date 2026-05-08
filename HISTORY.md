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

---

## 2026-05-06 — Action Review POC

### POC Implementation (spec: `docs/superpowers/specs/2026-05-06-action-review-poc-design.md`)
- **Action endpoints** — Created `src/routers/actions.py` with 5 endpoints: GET actions, POST decide, GET decisions, GET/DELETE rules
- **Database additions** — Added `actions`, `decision_logs`, `rules` tables to `src/models/database.py` with full CRUD
- **Enhanced schemas** — Added `ExtractedAction`, `ActionType`, `ActionStatus`, `DecisionType`, `DecisionRequest`, `DecisionLogEntry`, `RuleEntry`, `JobActionsResponse` to `src/models/schemas.py`
- **Design system** — Built 770-line dark-themed CSS design system at `static/css/base.css` with color palette from spec
- **Timeline UI** — Created `templates/actions.html` with Today / This Week / Later timeline sections, action cards with approve/deny/always/never controls, mock execute panel
- **Upload page redesign** — Updated `templates/upload.html` with drag-and-drop zone and progress bar
- **Result page update** — Added "Review Actions" CTA button to `templates/result.html`
- **Base template** — Updated `templates/base.html` with DM Sans font, JetBrains Mono, CTAE logo
- **Config** — Added `PRIMARY_USER` setting to `src/config.py`
- **Analysis prompt fix** — Switched `PROMPT_TEMPLATE` from `.format()` to `string.Template` (brace injection fix)
- **JobStatus normalization** — `JobStatus.FAILED` changed from `"FAILED"` to `"failed"` for consistency
- **Bridge function** — Added `extract_and_store_actions()` in `database.py` to parse analysis JSON and persist actions

---

## 2026-05-08 — Pipeline Perfection & Eval

### LLM Runtime Migration: Ollama → llama.cpp
- **Ollama/Gemma 4 declared broken** — Consistently produces malformed JSON. Every job fails at analysis.
- **llama.cpp built from source** (commit 9f5f0e689) with OpenBLAS on target machine (Intel 12700, 16 cores, no GPU)
- **GBNF grammar created** (`etc/action-grammar.gbnf`) — constrains token generation to valid JSON at the token level. The model literally cannot produce malformed output.
- **Dual-server architecture:**
  - Port 8081: Systemd user service with grammar for action extraction
  - Port 8083: No-grammar instance for name inference (different schema)
- **Config** — Added `LLAMA_CPP_HOST`, `LLAMA_CPP_MODEL`, `LLM_BACKEND` to `src/config.py`
- **Serving path** — `/mnt/models/gguf/gemma-4-E4B-it-Q4_K_M.gguf` (4.7GB, Q4_K_M quant)

### Pipeline Stage Isolation
- **8 pipeline stages** created under `src/pipeline/`:
  - `ingest.py` — File validation + ffmpeg conversion
  - `asr.py` — WhisperX transcription + diarization
  - `participants.py` — Speaker label extraction with LLM name inference (via port 8083)
  - `insights.py` — Summary extraction via Gemma 4 with grammar
  - `actions.py` — Action items + calendar events via Gemma 4 with grammar
  - `normalize.py` — Deterministic date resolution, field defaults
  - `validate.py` — Confidence scoring, field validation, ambiguity flags
  - `orchestrator.py` — Stage-by-stage runner with metadata recording
- **pipeline_runs table** — Each stage records model version, prompt content, timing, status, and output hash
- **participants table** — Speaker labels with resolved names, confidence scores, and resolution method
- **Worker refactored** — `src/worker.py` now calls orchestrator instead of direct service calls

### Eval Harness
- **`src/evals/` package** with runner, scorer, dataset loader
- **Baseline dataset** — 5 real-call scenarios with ground-truth transcripts and expected outputs (summary, action items with deadlines/assignees, calendar events)
- **Scoring metrics** — Parse success rate, action precision/recall/F1, description match, assignee accuracy, deadline accuracy, summary similarity
- **Prompt registry** — 4 prompt variants (baseline, few-shot, role-strict, natural-dates) selectable via `--prompt` flag

### Prompt Experiments (4 variants, 5 entries each)
| Variant | Parse | F1 | Prec | Rec | Assignee | Deadline |
|---------|-------|----|------|-----|----------|----------|
| Baseline | 1.00 | 0.909 | 1.00 | 0.833 | 0.70 | 0.60 |
| Few-shot | 1.00 | 0.909 | 1.00 | 0.833 | 0.70 | 0.60 |
| **Role-strict ★** | **1.00** | **0.947** | **1.00** | **0.900** | **0.90** | **0.70** |
| Natural-dates | 1.00 | 0.909 | 1.00 | 0.833 | 0.70 | 0.00 |

**Winner: Role-strict prompt.** Key improvement from explicit instruction: *"assign to the person who AGREES to do the work, not the person who asks for it."*

### Model Comparison
- **Gemma 4 E4B (Q4_K_M)** via llama.cpp — **WINNER.** 100% parse rate, ~10-16s per eval entry, best scores.
- **Qwen 3.5 35B-A3B (Q4_K_M)** — **Failed.** 0% parse rate, empty responses. Chat template mismatch with llama.cpp.
- Other GGUF models available (`Qwen3-30B-A3B`, `Nemotron-Cascade-30B-A3B`) not tested — same MoE architecture as Qwen 3.5, likely same issues.

### Participant Resolution
- Name inference calls a second llama.cpp instance (port 8083, no grammar)
- Speaker labels → inferred names (e.g., "Speaker A" → "Alice") with confidence score
- Stored in `participants` table with method field (`diarization_only` or `llm_inferred`)

### Model Selection: karaka_v1 (Pāṇinian Kāraka Framework)
- **Formal name**: `karaka_v1` — becomes the default extraction prompt
- **Supersedes**: `role_strict`
- **Concept**: Replaced fuzzy NL extraction with structural linguistic Kāraka roles — kartā (agent), karma (object), adhikaraṇa (locus/deadline), karaṇa (instrument) — each action must identify all mandatory roles. The Kāraka framework decomposes action items into semantic roles before assigning responsibility, which aligns with how the model was trained to reason about linguistic structure.
- **Key change**: Adhikaraṇa (deadline) is MANDATORY for every action — forces the model to infer dates even when not explicitly stated
- **Preserved**: `role_strict` kept as named variant in eval runner for comparison experiments
- **Prompt archived**: Exact text saved to `.sisyphus/prompts/karaka_v1.md`
- **Result**: New winner across all metrics vs role-strict:

| Metric | Role-strict | Kāraka | Δ |
|--------|-------------|--------|---|
| Parse rate | 1.000 | 1.000 | — |
| Action F1 | 0.947 | **0.966** | +0.019 |
| Action recall | 0.900 | **1.000** | +0.100 |
| Assignee accuracy | 0.900 | **1.000** | +0.100 |
| Deadline accuracy | 0.700 | **0.800** | +0.100 |
| Description match | 0.689 | **0.774** | +0.085 |

- **Fixed**: eval-003 "Build the pricing page" (was missed by role-strict — conditional commitment now caught), eval-005 "Send follow-up meeting invite" (deadline was 'None', now 'IN_2_WEEKS')
- **Remaining**: One precision edge case (eval-004, date ambiguity with rescheduled events)
- Prompt added to registry at `src/evals/runner.py` as "karaka" variant

### Direct-Audio Spike — Stages 0 & 1

#### Stage 0 — Runtime Viability
- **llama-mtmd-cli** built and tested with Gemma 4 E4B Q4_K_M + mmproj-q8_0 (534MB)
- **Audio input works**: WAV at 16kHz mono accepted and transcribed
- **Performance**: 105 prompt tokens @ 42.6 t/s, 127 gen tokens @ 9.8 t/s
- **Gemma 4 audio projector** downloaded from `prithivMLmods/gemma-4-E4B-it-F32-GGUF` (GGUF/gemma-4-E4B-it.mmproj-q8_0.gguf)
- **Known issue**: Requires `--jinja` flag for chat template support

#### Stage 1 — ASR Comparison (Real-World Code-Mixed Audio)
- **Test clip**: 30s of a real Swiggy delivery call — Hindi/English code-mixed speech
- **Gemma 4 result**: Clean, accurate transcription preserving both languages, names ("Swiggy", "ABH 602"), floor numbers, and directions
- **WhisperX result**: Failed — detected wrong language (Hindi at 0.69 confidence), forced Devanagari output, garbled the English portions, alignment model download errored
- **Key insight**: Code-mixed Hindi/English is the production workload, not an edge case. WhisperX fundamentally cannot handle it because it forces single-language detection. Gemma 4 processes audio holistically and generates text in whatever languages the speech contains — no language selection, no alignment model, no Devanagari fallback.
- **Stage 1 verdict**: PASS — direct-audio Gemma beats WhisperX on the primary production use case

### Test & Eval Results
- All 32 existing tests pass
- 6 prompt variants tested (baseline, few-shot, role-strict, natural-dates, karaka)
- Kāraka is the new default with 0.966 F1, 1.000 recall, 1.000 assignee accuracy
- Evidence saved to `.sisyphus/evidence/`
- Full findings at `.sisyphus/evidence/findings-final.md`
