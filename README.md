# CTAE — Call Transcription & Action Engine

Self-hosted call transcription and analysis engine. Upload a 2–10 min call recording, get a transcribed, diarized, and analyzed summary with action items and calendar events.

## Features

- **Transcription**: WhisperX (small model, CPU-optimized)
- **Speaker Diarization**: pyannote via WhisperX — separates speakers automatically
- **Analysis**: Ollama + Gemma 4 E4B — extracts summary, action items, calendar events
- **Concurrency**: Max 2 concurrent jobs via RQ + Redis
- **Web UI**: Simple upload → status polling → results viewer

## Prerequisites

- Ubuntu 22.04 or 24.04
- Python 3.10+
- ffmpeg
- Redis server
- Ollama with `gemma4:e4b` model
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

### 2. Start services

```bash
# Redis
redis-server --daemonize yes

# Ollama (in background or via systemd)
ollama serve &
ollama pull gemma4:e4b

# API
uvicorn src.main:app --host 0.0.0.0 --port 8000

# Workers (in separate terminals or via systemd)
rq worker ctae --url redis://localhost:6379
rq worker ctae --url redis://localhost:6379
```

### 3. Open UI

```
http://localhost:8000/upload
```

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `HF_TOKEN` | (required) | Hugging Face token for pyannote diarization |
| `WHISPER_MODEL` | `small` | WhisperX model (base/small) |
| `WHISPER_DEVICE` | `cpu` | Device (cpu only for this build) |
| `OLLAMA_HOST` | `http://localhost:11434` | Ollama server URL |
| `OLLAMA_MODEL` | `gemma4:e4b` | Ollama model for analysis |
| `REDIS_URL` | `redis://localhost:6379` | Redis connection URL |
| `MAX_CONCURRENT_JOBS` | `2` | Max concurrent transcription jobs |
| `MAX_FILE_SIZE_MB` | `50` | Max upload size in MB |
| `AUDIO_MIN_DURATION_SEC` | `120` | Min audio duration in seconds |
| `AUDIO_MAX_DURATION_SEC` | `600` | Max audio duration in seconds |
| `TEMP_DIR` | `/tmp/ctae` | Temp file storage directory |
| `CLEANUP_AFTER_HOURS` | `24` | Auto-cleanup old temp files after N hours |
| `CORS_ORIGINS` | `http://localhost:8000` | Allowed CORS origins |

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

## Systemd Setup (production)

```bash
sudo cp systemd/*.service systemd/*.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now ctae-api ctae-worker@{1,2} ctae-cleanup.timer
```

## Tailscale Setup (network-accessible deployment)

```bash
# Install Tailscale
curl -fsL https://tailscale.com/install.sh | sh
sudo tailscale up

# Get your Tailscale IP
tailscale ip -4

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

## Architecture

```
Client → FastAPI (upload/status/result) → Redis Queue → Workers (WhisperX + Ollama) → SQLite DB
```

## Hardware Target

Tested on Intel 12700 (8 P-cores + 4 E-cores) with 96GB RAM. WhisperX small model runs at ~0.6–0.8x real-time on CPU. 10-min audio processes in 6–8 min.
