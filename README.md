# CTAE — Call Transcription & Action Engine

Self-hosted call transcription and analysis engine with a human-in-the-loop action review workflow. Upload a 2–10 min call recording, get a transcribed, diarized, and analyzed summary with extracted action items and calendar events — then review, approve, or deny each action through a timeline-based console.

**LLM runtime:** llama.cpp with Gemma 4 E4B (Q4_K_M GGUF) and grammar-constrained JSON generation. Ollama was replaced due to persistent malformed JSON output.

## Features

- **Transcription**: WhisperX (small model, CPU-optimized)
- **Speaker Diarization**: pyannote via WhisperX — separates speakers automatically
- **Analysis**: Gemma 4 E4B via llama.cpp with grammar-constrained JSON — extracts summary, action items, calendar events
- **Action Review Console**: Timeline-based UI (Today / This Week / Later) with approve/deny/always/never decision flow and persistent rules
- **Participant Resolution**: LLM-inferred speaker names from transcript context
- **Pipeline Stages**: 8 isolated stages (ingest, ASR, participants, insights, actions, normalize, validate) with metadata recording per stage
- **Eval Harness**: Built-in evaluation suite with scoring for parse rate, action precision/recall/F1, assignee/deadline accuracy
- **Concurrency**: Max 2 concurrent jobs via RQ + Redis
- **Web UI**: Upload → status polling → results → action review — all dark-themed with color-coded action types

## Prerequisites

- Ubuntu 22.04 or 24.04
- Python 3.10+
- ffmpeg
- Redis server
- llama.cpp (built from source with OpenBLAS)
- Gemma 4 E4B Q4_K_M GGUF at `/mnt/models/gguf/gemma-4-E4B-it-Q4_K_M.gguf`
- Hugging Face account (for pyannote diarization token)

## Quick Start

### 1. Clone and setup

```bash
cd /home/ryzen/llama/audio-app
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env and add your HF_TOKEN
```

### 2. Build and start llama.cpp

```bash
# Build from source
git clone https://github.com/ggerganov/llama.cpp /tmp/llama.cpp
cd /tmp/llama.cpp && cmake -B build -DGGML_BLAS=ON -DGGML_BLAS_VENDOR=OpenBLAS
cmake --build build --config Release -j$(nproc) --target llama-server
cp build/bin/llama-server ~/.local/bin/

# Start with Gemma 4 and grammar (port 8081 — action extraction)
llama-server --host 0.0.0.0 --port 8081 \
  -m /mnt/models/gguf/gemma-4-E4B-it-Q4_K_M.gguf \
  --grammar-file /home/ryzen/llama/audio-app/etc/action-grammar.gbnf \
  -ngl 0 -c 4096 --threads 8

# Second instance for name inference (port 8083 — no grammar)
llama-server --host 0.0.0.0 --port 8083 \
  -m /mnt/models/gguf/gemma-4-E4B-it-Q4_K_M.gguf \
  -ngl 0 -c 2048 --threads 4
```

### 3. Start remaining services

```bash
# Redis
redis-server --daemonize yes

# API
uvicorn src.main:app --host 0.0.0.0 --port 8000

# Workers (in separate terminals or via systemd)
rq worker ctae --url redis://localhost:6379
rq worker ctae --url redis://localhost:6379
```

### 4. Open UI

```
http://localhost:8000/upload
```

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `HF_TOKEN` | (required) | Hugging Face token for pyannote diarization |
| `WHISPER_MODEL` | `small` | WhisperX model (base/small) |
| `WHISPER_DEVICE` | `cpu` | Device (cpu only for this build) |
| `LLAMA_CPP_HOST` | `http://localhost:8081` | llama.cpp server URL for action extraction |
| `LLAMA_CPP_MODEL` | `gemma-4-E4B-it-Q4_K_M.gguf` | Model identifier sent to llama.cpp |
| `LLM_BACKEND` | `llama_cpp` | LLM runtime (`llama_cpp` or `ollama`) |
| `OLLAMA_HOST` | `http://localhost:11434` | Ollama server URL (legacy, for comparison) |
| `OLLAMA_MODEL` | `gemma4:e4b` | Ollama model (legacy, for comparison) |
| `REDIS_URL` | `redis://localhost:6379` | Redis connection URL |
| `MAX_CONCURRENT_JOBS` | `2` | Max concurrent transcription jobs |
| `MAX_FILE_SIZE_MB` | `50` | Max upload size in MB |
| `AUDIO_MIN_DURATION_SEC` | `120` | Min audio duration in seconds |
| `AUDIO_MAX_DURATION_SEC` | `600` | Max audio duration in seconds |
| `TEMP_DIR` | `/tmp/ctae` | Temp file storage directory |
| `CLEANUP_AFTER_HOURS` | `24` | Auto-cleanup old temp files after N hours |
| `CORS_ORIGINS` | `http://localhost:8000` | Allowed CORS origins |
| `PRIMARY_USER` | `PRIMARY_USER` | Default assignee for unowned actions |

## API Reference

### Upload audio
```bash
curl -X POST http://localhost:8000/api/v1/upload -F "file=@recording.wav"
# Returns: {"job_id": "uuid", "message": "Job queued for processing"}
```

### Check status
```bash
curl http://localhost:8000/api/v1/status/{job_id}
# Returns: {"job_id": "...", "status": "queued|processing|completed|failed"}
```

### Get results
```bash
curl http://localhost:8000/api/v1/result/{job_id}
# Returns: full JSON with transcript, summary, action_items, calendar_events
```

### Review actions
```bash
# Get actions for a job
curl http://localhost:8000/api/v1/actions/{job_id}

# Submit a decision
curl -X POST http://localhost:8000/api/v1/actions/{action_id}/decide \
  -H "Content-Type: application/json" \
  -d '{"decision": "approved", "job_id": "uuid"}'

# List rules
curl http://localhost:8000/api/v1/actions/rules/

# Delete a rule
curl -X DELETE http://localhost:8000/api/v1/actions/rules/{rule_id}
```

### Send to Todoist (mock)
```bash
curl -X POST http://localhost:8000/api/v1/integrate/todoist \
  -H "Content-Type: application/json" \
  -d '{"action_items": [{"description": "Do the thing", "assignee": "Speaker A", "deadline": "2025-01-15"}]}'
```

### Send to Google Calendar (mock)
```bash
curl -X POST http://localhost:8000/api/v1/integrate/calendar \
  -H "Content-Type: application/json" \
  -d '{"events": [{"title": "Sprint Review", "date": "2025-01-20", "time": "14:00", "duration_minutes": 60}]}'
```

## Web UI Pages

| Path | Description |
|------|-------------|
| `/upload` | Upload page with drag-and-drop file picker |
| `/status` | Job status lookup |
| `/status/{job_id}` | Real-time status polling for a specific job |
| `/jobs` | List of all jobs with status badges |
| `/result/{job_id}` | Full results — transcript, summary, action items, calendar events |
| `/actions/{job_id}` | Action review console — timeline sections, approve/deny/always/never controls |

## Systemd Setup (production)

```bash
sudo cp systemd/*.service systemd/*.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now ctae-api ctae-worker@{1,2} ctae-cleanup.timer

# llama-server as user service
cp systemd/llama-server.service ~/.config/systemd/user/
systemctl --user enable --now llama-server.service
```

## Tailscale Setup (network-accessible deployment)

```bash
# Install Tailscale
curl -fsL https://tailscale.com/install.sh | sh
sudo tailscale up

# Update .env
echo "CORS_ORIGINS=http://$(tailscale ip -4):8000" >> .env

# Start API bound to Tailscale IP
uvicorn src.main:app --host $(tailscale ip -4) --port 8000

# Or use Tailscale Funnel (exposes port 443 → 8000)
sudo tailscale funnel 8000
```

## Testing

```bash
source venv/bin/activate
python -m pytest tests/ -v
```

Run the evaluation harness:

```bash
# Baseline eval
python -m src.evals.runner --prompt role-strict --output results.json

# Compare prompt variants
python -m src.evals.runner --prompt baseline
python -m src.evals.runner --prompt fewshot
python -m src.evals.runner --prompt role-strict
```

## Pipeline Architecture

```
                                  ┌─ worker.py ──────────────────────────┐
                                  │  calls orchestrator.run_pipeline()    │
                                  │  each stage records to pipeline_runs  │
                                  └──────────────────────────────────────┘

Client → FastAPI → Redis/RQ Queue → Orchestrator (stage by stage):
  1. ingest      — file validation + ffmpeg conversion
  2. asr         — WhisperX transcription + diarization
  3. participants — speaker label extraction + LLM name inference
  4. insights    — summary extraction (Gemma 4 + grammar)
  5. actions     — action items + calendar events (Gemma 4 + grammar)
  6. normalize   — deterministic date resolution + field defaults
  7. validate    — confidence scoring + ambiguity flags
                                     ↓
                                SQLite (jobs, actions, pipeline_runs, participants)
```

Each stage records: stage name, model version, prompt content, timing, status, and output hash to the `pipeline_runs` table for full auditability.

## Eval Scores (Gemma 4 E4B via llama.cpp, Kāraka prompt)

| Metric | Score |
|--------|-------|
| JSON parse success rate | 100% |
| Action F1 | **0.966** |
| Action precision | 0.933 |
| Action recall | **1.000** |
| Assignee accuracy | **1.000** |
| Deadline accuracy | **0.800** |
| Action description match | 0.774 |

Baseline established on 5 real-call scenarios using the Pāṇinian Kāraka structural prompt (kartā, karma, adhikaraṇa). Eval harness at `src/evals/` supports 6 prompt variants. Full findings at `.sisyphus/evidence/findings-final.md`.

## Hardware Target

Tested on Intel 12700 (8 P-cores + 4 E-cores) with 96GB RAM. WhisperX small model runs at ~0.6–0.8x real-time on CPU. 10-min audio processes in 6–8 min. Gemma 4 E4B generation averages ~10–16s per stage.
