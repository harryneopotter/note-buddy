# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

CTAE (Call Transcription & Action Engine) is a self-hosted pipeline that transcribes call recordings with speaker diarization and extracts summaries, action items, and calendar events via local Ollama LLM.

Target: 2–10 minute audio files, processed on CPU (Intel 12700, no GPU). Processing time ~8–10 min per job.

## Quick Start

```bash
# Setup
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # Add HF_TOKEN

# Start services
redis-server --daemonize yes
ollama serve &       # Requires gemma4:e4b model
ollama pull gemma4:e4b

# Run API
uvicorn src.main:app --host 0.0.0.0 --port 8000

# Run workers (2 required for concurrency)
rq worker ctae --url redis://localhost:6379
rq worker ctae --url redis://localhost:6379
```

## Key Commands

```bash
# Run tests
python -m pytest tests/ -v

# Single test
python -m pytest tests/test_audio.py -v

# Check API health
curl http://localhost:8000/health

# Upload audio
curl -X POST http://localhost:8000/api/v1/upload -F "file=@recording.wav"

# Check job status
curl http://localhost:8000/api/v1/status/{job_id}

# Get results
curl http://localhost:8000/api/v1/result/{job_id}
```

## Architecture

```
Client → FastAPI (upload/status/result) → Redis Queue → Workers (WhisperX + Ollama) → SQLite DB
```

- **2 worker processes** for max concurrent jobs (matching hardware: 8 P-cores, 2 whisper jobs at 8 threads each)
- **Redis/RQ** decouples upload from processing — API never waits for transcription
- **SQLite** stores job metadata, transcripts, and analysis results
- **Ollama local** (gemma4:e4b) for LLM analysis — no third-party API calls

## Critical Configuration

| Variable | Required | Notes |
|---|---|---|
| `HF_TOKEN` | **YES** | Hugging Face token for pyannote diarization |
| `OLLAMA_HOST` | No | Default: `http://localhost:11434` |
| `WHISPER_DEVICE` | No | CPU only — no GPU support |

The API **refuses to start** if `HF_TOKEN` is missing or if ffmpeg is not found.

## Audio Requirements

- Formats: .mp3, .wav, .m4a, .ogg
- Size: ≤50MB
- Duration: 120–600 seconds (2–10 min)
- Must not be silent (RMS > -45dB)

## Error Handling

- Audio validation errors → 4xx HTTP responses immediately
- Worker failures → job marked `failed` with error in SQLite
- Stale jobs (worker crash) → `cleanup_old_jobs()` marks as failed after 30 min
- Ollama JSON parse failure → automatic 1 retry before failing

## Key Source Files

- `src/audio.py` — validation + ffmpeg conversion to 16kHz mono WAV
- `src/transcription.py` — WhisperX + diarization; falls back to "Speaker A" if diarization fails
- `src/analysis.py` — Ollama prompt + JSON parsing; 1 automatic retry on parse failure
- `src/worker.py` — orchestrates full pipeline: transcribe → analyze → store → cleanup
- `src/routes/` — FastAPI endpoints (upload, status, result)
- `src/config.py` — Pydantic settings from .env

## Temp Files

- Uploaded files stored in `/tmp/ctae/{job_id}/`
- Cleaned up after successful processing or after 24 hours by hourly systemd timer