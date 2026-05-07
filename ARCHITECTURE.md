# CTAE — Call Transcription & Analysis Engine

**Architecture Documentation | Version 1.0**

---

## 1. System Overview

### Purpose

CTAE is a server-side pipeline that accepts an audio recording of a meeting or call, transcribes it with speaker diarization, and then runs LLM-based analysis to extract a summary, action items, and calendar events.

### Target Hardware

| Component | Specification |
|---|---|
| CPU | Intel 12700 (8 P-cores + 4 E-cores) |
| RAM | 96 GB |
| OS | Ubuntu 22.04 or 24.04 |
| GPU | None |
| Python | 3.10+ |
| Audio | 16kHz mono 16-bit WAV (internal) |

### Processing Pipeline

```
Audio File → [Upload + Validation] → [FFmpeg Conversion] → [Redis/RQ Queue]
                                                                          ↓
                                                              [Worker Process 1] ─┐
                                                                          ↓        ↓
                                             [WhisperX Transcription]    [Ollama LLM Analysis]
                                                                          ↓        ↓
                                                                          └────→ [SQLite DB]
```

---

## 2. Architecture

### Component Overview

```
Client (browser)
    │  HTTP / WebSocket
    ↓
FastAPI web server (port 8000)
    │  multipart/form-data upload
    │  REST API endpoints
    ↓
Redis + RQ job queue
    │  persistent queue, "ctae" queue name
    ↓
Worker process 1 (WhisperX + Ollama)
Worker process 2 (WhisperX + Ollama)
    │  separate Python processes
    │  each runs transcription then analysis
    ↓
SQLite DB (ctae.db in project root)
    │  job metadata + results
    ↓
Ollama (gemma4:e4b, on host port 11434)
```

### Component Roles

| Component | Role |
|---|---|
| **Client (browser)** | Uploads audio, polls status, displays results |
| **FastAPI web server** | Serves HTML pages, exposes REST API, handles upload validation, enqueues jobs |
| **Redis** | Backbone queue store — holds queued jobs persistently so workers can pick them up |
| **RQ (Redis Queue)** | Python library that manages job enqueue/dequeue on top of Redis |
| **Worker processes (×2)** | Separate Python processes that `dequeue` from RQ, run WhisperX + Ollama, write results to SQLite |
| **SQLite (`ctae.db`)** | Persistent storage for job metadata, transcripts, and analysis results |
| **Ollama (gemma4:e4b)** | Local LLM server (runs on host, accessed via HTTP) — performs summary/action-item/calendar extraction |

### Why This Architecture

- **Separate workers** allow transcription (CPU-bound, 6–8 min) to run in parallel while API remains responsive
- **Redis/RQ** decouples upload from processing — the API never waits for transcription
- **Exactly 2 workers** matches the hardware concurrency target (8 P-cores, 2 whisper jobs at 8 threads each)
- **SQLite** is sufficient for single-node metadata; no network DB needed
- **Ollama local** avoids sending call audio to a third-party API

---

## 3. Data Flow (End-to-End)

### Upload Flow

```
1.  User opens /upload → HTML form served by FastAPI
2.  User selects audio file (mp3/wav/m4a/ogg ≤ 50MB)
3.  JavaScript on page uploads file via XHR to POST /api/v1/upload
4.  FastAPI receives multipart file, generates job_id (UUID)
5.  File saved to /tmp/ctae/{job_id}/original.{extension}
6.  validate_audio() runs (see Section 4 for rules):
    a.  Extension check — must be [.mp3, .wav, .m4a, .ogg]
    b.  File size check — ≤ 50 MB
    c.  Duration check — ffprobe "format=duration" must be 120–600 seconds
    d.  Silence check — ffmpeg volumedetect "mean_volume" must be > -45dB RMS
7.  convert_to_wav() runs:
    ffmpeg -i /tmp/ctae/{job_id}/original.mp3 \
           -ar 16000 -ac 1 -sample_fmt s16 \
           /tmp/ctae/{job_id}/original.wav
    (returncode must be 0, else AudioValidationError)
8.  Job record created in SQLite:
    id=uuid, status=queued, audio_path="/tmp/ctae/{job_id}/original.wav"
9.  enqueue_job() pushes job_id to Redis RQ queue named "ctae"
10. API returns {"job_id": "uuid-string", "message": "Job queued for processing"}
11. Browser redirects to /status/{job_id} for polling
```

### Worker Flow (Async, Separate Process)

```
12. RQ worker (process 1 or 2) picks up job_id from Redis queue "ctae"
13. process_job(job_id) is called:
    a.  Update SQLite: status=processing, updated_at=NOW
    b.  TranscriptionService().transcribe(audio_path):
        i.   Load WhisperX model (small, CPU) — cached in service instance
        ii.  model.transcribe(audio_path) → word-level timestamps + text
        iii. Align timestamps with whisperx alignment
        iv.  DiarizationPipeline() → speaker labels per segment
            (requires HF_TOKEN; if missing or fails, all segments → "Speaker A")
        v.   assign_word_speakers() → map speaker labels to transcript segments
        vi.  Build TranscriptResponse (segments list + full_text per speaker dict)
    c.  AnalysisService().analyze(transcript):
        i.   Build prompt with speaker-labeled transcript (see Section 14)
        ii.  ollama.generate(model="gemma4:e4b", temperature=0.2, stream=False)
        iii. Parse JSON from response["response"]; validate against Pydantic schema
        iv.  If JSON parse fails → raise AnalysisError → automatic 1 retry
        v.   Build AnalysisResponse (summary, action_items, calendar_events)
    d.  update_job_result() → write transcript_json + analysis_json to SQLite
    e.  cleanup_job() → shutil.rmtree("/tmp/ctae/{job_id}/")
    f.  Update SQLite: status=completed
```

### Status Polling Flow

```
14. JS on /status/{job_id} polls GET /api/v1/status/{job_id} every 3 seconds
15. Response: {"job_id": "...", "status": "queued|processing|completed|failed", "error": null}
16. When status=completed → show link to /result/{job_id}
17. Results page fetches GET /api/v1/result/{job_id} → renders full JSON
```

---

## 4. Input Specifications

### Audio File Requirements

| Property | Value |
|---|---|
| Allowed formats | .mp3, .wav, .m4a, .ogg (case-insensitive) |
| Maximum size | 50 MB |
| Duration | 120–600 seconds (2–10 minutes) |
| Content | Must not be silent (RMS amplitude > -45 dB threshold) |
| Internal format after conversion | 16kHz, mono, 16-bit PCM WAV |

### Validation Rules (Exact)

```
format:     os.path.splitext(filename)[1].lower() must be in [.mp3, .wav, .m4a, .ogg]
size:       file bytes <= 50 * 1024 * 1024
duration:   ffprobe reads "format=duration" → 120 <= seconds <= 600
silence:    ffmpeg volumedetect reads "mean_volume" → must be > AUDIO_SILENCE_RMS_DB (-45dB default)
ffmpeg:     must produce returncode 0, else AudioValidationError
```

### Job Creation

**Request:**

```
POST /api/v1/upload
Content-Type: multipart/form-data
Body: file: <binary audio data>
```

**Responses:**

| Status | Condition | Body |
|---|---|---|
| 200 | Success | `{"job_id": "uuid-string", "message": "Job queued for processing"}` |
| 400 | Silent audio | `{"detail": "Audio is silent or near-silent (RMS: 0.0001)"}` |
| 400 | ffmpeg error | `{"detail": "ffmpeg conversion failed: ..."}` |
| 413 | File too large | `{"detail": "File too large: 52.3MB > 50MB limit"}` |
| 415 | Wrong format | `{"detail": "Unsupported format: .xyz. Allowed: [.mp3, .wav, .m4a, .ogg]"}` |
| 422 | Duration < 2 min | `{"detail": "Audio too short: 45s < 120s minimum"}` |
| 422 | Duration > 10 min | `{"detail": "Audio too long: 620s > 600s maximum"}` |

---

## 5. Output Specifications

### Status Response

```
GET /api/v1/status/{job_id}

200: {"job_id": "...", "status": "queued|processing|completed|failed", "error": null}
404: {"detail": "Job not found"}
```

### Result Response

```
GET /api/v1/result/{job_id}

200 (status=completed):
{
  "job": {
    "id": "uuid-string",
    "status": "completed",
    "created_at": "2025-05-02T12:00:00Z",
    "audio_path": "/tmp/ctae/uuid/original.wav",
    "error_message": null
  },
  "transcript": {
    "segments": [
      {
        "start": 0.0,
        "end": 2.5,
        "text": "Hey, can we go over the project timeline?",
        "speaker": "Speaker A"
      },
      {
        "start": 2.6,
        "end": 5.1,
        "text": "Sure, let me pull that up.",
        "speaker": "Speaker B"
      }
    ],
    "full_text": {
      "Speaker A": "Hey, can we go over the project timeline?",
      "Speaker B": "Sure, let me pull that up."
    }
  },
  "analysis": {
    "summary": "Alice and Bob discussed the project timeline for the login feature. Bob agreed to ship it by Friday and schedule a sprint review for next Tuesday at 2pm.",
    "action_items": [
      {
        "description": "Ship the login page by Friday",
        "assignee": "Bob",
        "deadline": "2025-05-09"
      }
    ],
    "calendar_events": [
      {
        "title": "Sprint Review",
        "date": "2025-05-06",
        "time": "14:00",
        "duration_minutes": 60
      }
    ]
  }
}

202: {"detail": "Job is processing, not yet completed"}
404: {"detail": "Job not found"}
500: {"detail": "Job failed: WhisperX model load failed"}
```

---

## 6. Database Schema

### Table: `jobs`

```sql
CREATE TABLE jobs (
    id               TEXT PRIMARY KEY,    -- UUID string
    status           TEXT NOT NULL,         -- queued | processing | completed | failed
    created_at       TEXT NOT NULL,         -- ISO 8601 datetime
    updated_at       TEXT NOT NULL,         -- ISO 8601 datetime
    audio_path       TEXT,                  -- absolute path to 16kHz mono WAV
    original_filename TEXT,                 -- original uploaded filename
    transcript_json  TEXT,                  -- TranscriptResponse as JSON string
    analysis_json    TEXT,                  -- AnalysisResponse as JSON string
    error_message    TEXT                   -- error string if status=failed
);

CREATE INDEX idx_jobs_status ON jobs(status);  -- fast group-by queries for monitoring
```

### Schema Notes

- `transcript_json` and `analysis_json` are stored as JSON strings for SQLite compatibility; they are deserialized on read.
- `audio_path` points to the converted WAV, not the original uploaded file.
- `error_message` is only populated when `status = 'failed'`.

---

## 7. Concurrency Model

### Queue Configuration

- Queue name: `"ctae"`
- Backend: Redis (via `redis://localhost:6379`)
- Exactly **2 worker processes** run `rq worker ctae`

### How Jobs Are Distributed

Workers are identical. RQ distributes jobs round-robin via Redis. No application-level semaphore is needed — the operating system scheduler handles CPU core assignment, and running exactly 2 workers is the enforced concurrency limit.

```
Job 1 → Worker 1 (picks up immediately)
Job 2 → Worker 2 (picks up immediately)
Job 3 → Redis queue (QUEUED state, waiting)
Job 4 → Redis queue (QUEUED state, waiting)
... (no cap, queue is unlimited)
```

### Stale Job Recovery

If a worker crashes mid-job, the job remains in `processing` state forever. A mitigation runs via systemd timer (hourly):

```
cleanup_old_jobs() scans for:
  - status = 'processing' AND updated_at < (now - 30 minutes)
  → mark as 'failed' with error_message = 'Worker crashed or timed out'
  - audio_path files older than CLEANUP_AFTER_HOURS (default 24h)
  → shutil.rmtree() the temp directory
```

---

## 8. Error Handling / Failsafes

### Audio Validation Errors (Client-Side, Return 4xx)

| Condition | HTTP Status | Detail Message |
|---|---|---|
| Unsupported format | 415 | `"Unsupported format: .xyz. Allowed: [.mp3, .wav, .m4a, .ogg]"` |
| File too large | 413 | `"File too large: 52.3MB > 50MB limit"` |
| Duration < 2 min | 422 | `"Audio too short: 45s < 120s minimum"` |
| Duration > 10 min | 422 | `"Audio too long: 620s > 600s maximum"` |
| Silent audio | 400 | `"Audio is silent or near-silent (RMS: 0.0001)"` |
| ffmpeg conversion fails | 400 | `"ffmpeg conversion failed: ..."` |

### Worker Errors (Server-Side, Status → FAILED)

| Condition | Error Stored | Recovery |
|---|---|---|
| HF_TOKEN missing | `"HF_TOKEN is required for diarization"` | Set `HF_TOKEN` env var, restart worker |
| WhisperX load fails | `"HF_TOKEN is required for diarization"` | Set HF_TOKEN, restart worker |
| WhisperX transcription fails | `"Transcription failed: ..."` | Check audio file integrity |
| Ollama not reachable | `"Ollama server is not reachable"` | Start `ollama serve` on host |
| Ollama returns invalid JSON | `"Failed to parse LLM response as JSON"` | Automatic 1 retry, then fail |
| Redis down during enqueue | `"Failed to enqueue job: ..."` | Start `redis-server` |
| Worker crash mid-job | Job stays `processing` | `cleanup_old_jobs()` marks as failed after 30 min |

### Startup Checks (Run on API Boot)

| Check | Failure Behavior |
|---|---|
| `check_ffmpeg()` | `ConfigurationError` — API refuses to start |
| `check_redis()` | Warning only — API can still serve static pages |
| `check_ollama()` | Warning only — jobs will fail at processing time |
| `check_hf_token()` | `ConfigurationError` — API refuses to start |

---

## 9. Configuration Variables

All configuration lives in `src/config.py`, loaded from `.env` at runtime.

| Variable | Default | Required | Purpose |
|---|---|---|---|
| `HF_TOKEN` | *(none)* | **YES** | pyannote diarization auth token |
| `WHISPER_MODEL` | `small` | No | WhisperX model size (`base`, `small`, `medium`) |
| `WHISPER_DEVICE` | `cpu` | No | Device (`cpu` only — no GPU) |
| `OLLAMA_HOST` | `http://localhost:11434` | No | Ollama server HTTP URL |
| `OLLAMA_MODEL` | `gemma4:e4b` | No | Gemma model tag |
| `REDIS_URL` | `redis://localhost:6379` | No | Redis connection URL |
| `MAX_CONCURRENT_JOBS` | `2` | No | Informational (enforced by worker count, not this var) |
| `MAX_FILE_SIZE_MB` | `50` | No | Max upload size in megabytes |
| `AUDIO_MIN_DURATION_SEC` | `120` | No | Minimum audio duration in seconds |
| `AUDIO_MAX_DURATION_SEC` | `600` | No | Maximum audio duration in seconds |
| `TEMP_DIR` | `/tmp/ctae` | No | Temp file storage root |
| `CLEANUP_AFTER_HOURS` | `24` | No | Temp file cleanup age in hours |
| `AUDIO_SILENCE_RMS_DB` | `-45.0` | No | Silence detection threshold in dB |
| `CORS_ORIGINS` | `http://localhost:8000` | No | Allowed CORS origins (comma-separated) |
| `OMP_NUM_THREADS` | `8` | No | WhisperX thread count |

---

## 10. File Structure

### Runtime Directory Layout

```
/tmp/ctae/{job_id}/
    original.mp3          ← uploaded file (deleted after conversion)
    original.wav          ← ffmpeg converted 16kHz mono WAV (used for transcription)

ctae.db                   ← SQLite database (in project root directory)
```

### Temp File Cleanup

- **After successful processing:** `cleanup_job()` removes the entire `/tmp/ctae/{job_id}/` directory
- **After 24 hours (stale):** `cleanup_old_jobs()` run by systemd timer hourly, removes orphaned temp dirs

### Project Source Tree (Relevant Files)

```
src/
    config.py              # Environment variable loading, Pydantic settings
    audio.py               # Validation + ffmpeg conversion
    transcription.py       # WhisperX + diarization service
    analysis.py            # Ollama client + prompt construction
    queue.py               # Redis RQ enqueue/dequeue helpers
    storage.py             # Temp file save, cleanup, dir management
    health.py              # Dependency checks (ffmpeg, redis, ollama, hf_token)
    worker.py              # Orchestrates full pipeline in worker process
    database.py            # SQLite CRUD + schema initialization
    routes/
        upload.py          # POST /api/v1/upload
        status.py          # GET /api/v1/status/{job_id}
        result.py          # GET /api/v1/result/{job_id}
        health.py          # GET /health
```

---

## 11. Hardware Constraints

### CPU Utilization

| Resource | Value |
|---|---|
| Intel 12700 P-cores | 8 |
| Intel 12700 E-cores | 4 |
| `OMP_NUM_THREADS` | 8 (set in environment) |

With `OMP_NUM_THREADS=8`, WhisperX is constrained to P-cores only, leaving E-cores available for the OS and other processes.

### Memory Budget

| Process | RAM Estimate |
|---|---|
| WhisperX small (per job) | 4–6 GB |
| 2 concurrent WhisperX jobs | 8–12 GB |
| Ollama gemma4:e4b (loaded) | ~6 GB |
| FastAPI + Redis + OS | ~2–4 GB |
| **Total** | **~16–22 GB** |

With 96 GB available, this leaves substantial headroom.

### Processing Time Estimates

| Step | Time (10-min audio) |
|---|---|
| WhisperX small transcription | 6–8 min (0.6–0.8× real-time) |
| Alignment + diarization | 1–2 min |
| Ollama analysis | 3–5 sec |
| **End-to-end (per job)** | **~8–10 min** |

---

## 12. Service Responsibilities

### `audio.py`
- Validates file format, size, duration, and silence
- Runs `ffmpeg` to convert any supported format to 16kHz mono 16-bit PCM WAV
- Raises `AudioValidationError` on any validation failure

### `transcription.py`
- Loads WhisperX model at service init (cached in instance memory)
- Runs `model.transcribe()` with word-level timestamps
- Aligns timestamps with `whisperx`
- Runs `DiarizationPipeline()` for speaker labels (requires `HF_TOKEN`)
- Maps speakers to transcript segments via `assign_word_speakers()`
- Falls back to `"Speaker A"` for all segments if diarization fails
- Returns `TranscriptResponse` (segments + full_text per speaker)

### `analysis.py`
- Connects to Ollama at `OLLAMA_HOST`
- Builds a prompt from the transcript with speaker labels (see Section 14)
- Calls `ollama.generate(model=gemma4:e4b, temperature=0.2)`
- Parses JSON from the response string
- Validates against `AnalysisResponse` Pydantic schema
- Raises `AnalysisError` on parse failure (1 automatic retry)

### `queue.py`
- `enqueue_job(job_id)` — pushes `job_id` string to Redis RQ `"ctae"` queue
- `get_queue_stats()` — returns queued/processing counts (optional monitoring)

### `storage.py`
- `save_upload(file, job_id, extension)` — writes multipart upload to `/tmp/ctae/{job_id}/original.{ext}`
- `cleanup_job(job_id)` — `shutil.rmtree(/tmp/ctae/{job_id}/)`
- `cleanup_old_jobs()` — scans for stale dirs, removes files older than `CLEANUP_AFTER_HOURS`

### `health.py`
- `check_ffmpeg()` — runs `ffmpeg -version`, raises `ConfigurationError` if missing
- `check_redis()` — attempts Redis connection, logs warning on failure
- `check_ollama()` — calls Ollama `/api/tags`, logs warning on failure
- `check_hf_token()` — raises `ConfigurationError` if `HF_TOKEN` is empty

### `worker.py`
- `process_job(job_id)` — orchestrates the full pipeline:
  `update_status(processing)` → `transcribe()` → `analyze()` → `update_result()` → `cleanup()` → `update_status(completed)`
- Handles all exceptions, writes error to DB on failure

### `database.py`
- `init_db()` — creates `ctae.db` and `jobs` table with index if not exists
- `create_job(id, audio_path, original_filename)` — inserts queued job
- `get_job(id)` — returns job dict
- `update_job_status(id, status, error=None)` — updates status + updated_at
- `update_job_result(id, transcript_json, analysis_json)` — writes results
- `get_stale_processing_jobs(timeout_minutes=30)` — for stale worker recovery

---

## 13. API Endpoints Summary

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/` | — | Redirect to `/upload` |
| GET | `/upload` | — | HTML upload form |
| GET | `/status` | — | HTML status check form |
| GET | `/result/{job_id}` | — | HTML results viewer |
| GET | `/health` | — | `{"status": "ok"}` — basic liveness check |
| POST | `/api/v1/upload` | — | Upload audio file (multipart/form-data) |
| GET | `/api/v1/status/{job_id}` | — | Get job status (queued/processing/completed/failed) |
| GET | `/api/v1/result/{job_id}` | — | Get full transcript + analysis JSON |
| POST | `/api/v1/integrate/todoist` | — | Send action items to Todoist (mock endpoint) |
| POST | `/api/v1/integrate/calendar` | — | Send calendar events (mock endpoint) |

---

## 14. LLM Prompt Structure

The Ollama prompt is constructed by `AnalysisService()._build_prompt()`:

```
You are analyzing a call transcript. Output ONLY valid JSON with this structure:
{
  "summary": "2-3 sentence summary of the call",
  "action_items": [
    {
      "description": "Concise description of the action to be taken",
      "assignee": "Speaker X or null if unclear",
      "deadline": "YYYY-MM-DD or null if not specified"
    }
  ],
  "calendar_events": [
    {
      "title": "Name of the event",
      "date": "YYYY-MM-DD",
      "time": "HH:MM (24-hour)",
      "duration_minutes": 30
    }
  ]
}

Transcript:
[Speaker A]: Hello, can we discuss the project timeline?
[Speaker B]: Sure, let's go over the details.
[Speaker A]: We need to ship by Friday.
```

### Ollama Generation Parameters

| Parameter | Value |
|---|---|
| model | `gemma4:e4b` |
| temperature | `0.2` (low, more deterministic output) |
| format | (none — plain text JSON in response body) |
| stream | `false` |
| options.max_tokens | `512` |

If the JSON parsing fails on the first attempt, the worker retries once with the same prompt before raising `AnalysisError` and marking the job failed.

---

## 15. Tailscale Access

By default, the FastAPI server binds to `0.0.0.0:8000`, making it accessible on the local LAN.

### Option A: Tailscale Funnel (Preferred)

```bash
sudo tailscale funnel 8000
```

This exposes port 8000 on the Tailnet without requiring firewall changes. The API will be accessible at `http://<tailnet-name>.ts.net:8000`.

### Option B: Bind to Tailscale IP

```bash
# Run scripts/setup-tailscale.sh to install and authenticate Tailscale
bash scripts/setup-tailscale.sh

# Run scripts/start-tailscale.sh to start API bound to Tailscale IP
bash scripts/start-tailscale.sh
```

### Setup Scripts

| Script | Purpose |
|---|---|
| `scripts/setup-tailscale.sh` | Install Tailscale, authenticate, print Tailscale IP |
| `scripts/start-tailscale.sh` | Start FastAPI bound to Tailscale IP address |

---

*End of Document*