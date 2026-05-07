

PRD: Call Transcription & Action Engine (CTAE)

1. Executive Summary

Goal: Build a web application that transcribes call recordings (2–10 min clips, max 2 concurrent jobs), separates speakers (diarization), summarizes context, extracts action items, and pushes them to todo/calendar systems.
Target Hardware: Intel 12700 CPU, 96GB RAM, Ubuntu 22.04/24.04, no GPU.
Tech Stack: WhisperX (transcription + diarization) + Ollama (Gemma 4 E4B) for analysis.
Outputs: JSON + optional integration with Todoist/Google Calendar (or provide structured data for manual sync).

2. User Stories

· As a user, I can upload an audio file (MP3, WAV, M4A) of 2–10 minutes.
· As a user, I want the system to transcribe the conversation and label each speaker (Speaker A, B, …).
· As a user, I want a concise summary of the call.
· As a user, I want a list of action items, each tagged with the responsible speaker.
· As a user, I want any mentioned deadlines or events to be extracted and suggested for calendar entry.
· As a user, I can send extracted todos to Todoist (or similar) and calendar events to Google Calendar.
· As a system, it must handle up to 2 concurrent transcription jobs without crashing.
· As an admin, I can monitor job status (queued, processing, completed, failed).

3. Functional Requirements

3.1 Audio Upload & Validation

· Accepts: .mp3, .wav, .m4a, .ogg (max 50 MB).
· Convert all uploads to 16kHz mono WAV using ffmpeg before processing.
· Validate duration (2–10 min). Reject files outside this range.

3.2 Transcription & Diarization (WhisperX)

· Use whisperx with model base (fast) or small (better accuracy). small recommended for CPU.
· Diarization must produce speaker labels (Speaker 0, Speaker 1, …).
· Output format: JSON with word-level timestamps, speaker per segment, and full text per speaker.

3.3 Analysis (Ollama + Gemma 4 E4B)

· Feed the speaker‑labeled transcript into Gemma 4 E4B using a structured prompt.
· Extract:
  · Summary (2–3 sentences)
  · Action items (list with assignee, description, deadline if any)
  · Calendar events (title, date, time, duration if mentioned)
· Output structured JSON from the LLM (to avoid parsing free text).

3.4 Task & Calendar Integration (Optional)

· Provide API endpoints to receive the extracted actions/events.
· Implement connectors for:
  · Todoist (create task)
  · Google Calendar (create event)
· Allow user to configure OAuth tokens (store encrypted).
· Fallback: plain text/JSON export.

3.5 Concurrency & Job Queue

· Use a job queue (e.g., Redis + RQ or simple Python multiprocessing with semaphore).
· Limit to 2 concurrent WhisperX processes.
· Queue additional requests with status polling.

3.6 REST API (for frontend or direct integration)

Endpoint Method Description
/upload POST Upload audio file, returns job_id.
/status/{job_id} GET Returns queued, processing, completed, failed.
/result/{job_id} GET Returns full JSON (transcript + analysis).
/integrate/todoist POST Send action items to Todoist.
/integrate/calendar POST Send events to Google Calendar.

4. Technical Architecture

```mermaid
graph LR
    Client -->|Upload| API[FastAPI / Flask]
    API --> Queue[Job Queue]
    Queue --> Worker1[Worker 1: WhisperX]
    Queue --> Worker2[Worker 2: WhisperX]
    Worker1 --> JSON[Transcript + Diarization]
    JSON --> Ollama[Ollama + Gemma 4 E4B]
    Ollama --> Analysis[JSON Summary/Actions]
    Analysis --> DB[(SQLite / PostgreSQL)]
    DB --> Client
    Worker1 --> Audio[16kHz WAV temp]
```

Components

· Web Framework: FastAPI (async, lightweight) or Flask.
· Job Queue: Redis + RQ (simple) or Celery (heavier). RQ recommended for this scale.
· Database: SQLite (development) / PostgreSQL (production) – stores job metadata, results, user tokens.
· File Storage: Local filesystem (temp + results cleanup after 24 hours).
· Diarization Model: Pyannote (via WhisperX) – will download once on first run; requires Hugging Face token.
· LLM Server: Ollama serving gemma4:e4b (4‑bit quantized) – runs as a background service.

5. Data Models

Job

```json
{
  "id": "uuid",
  "status": "queued|processing|completed|failed",
  "created_at": "iso8601",
  "audio_path": "/tmp/audio.wav",
  "transcript_json": null,
  "analysis_json": null,
  "error_message": null
}
```

Analysis Output (stored)

```json
{
  "summary": "string",
  "action_items": [
    {"description": "string", "assignee": "Speaker A", "deadline": "YYYY-MM-DD"}
  ],
  "calendar_events": [
    {"title": "string", "date": "YYYY-MM-DD", "time": "HH:MM", "duration_minutes": 30}
  ]
}
```

6. Performance & Resource Constraints

· CPU: Intel 12700 (8 P‑cores + 4 E‑cores). Limit WhisperX to 8 threads (P‑cores only) to avoid contention.
· RAM: 96GB – sufficient for two whisperx jobs (~4–6GB each) plus Ollama (~6GB).
· Latency: For 10‑min audio:
  · WhisperX (small model): ~6–8 min (real‑time 0.6–0.8x)
  · Ollama analysis: ~3–5 sec
· Concurrent: Maximum 2 jobs at once; others queue.

7. Error Handling & Edge Cases

· Empty audio / silence: Detect via RMS threshold; return error.
· Only one speaker: Diarization may fail; fall back to single speaker “Speaker A”.
· LLM hallucinations: Use low temperature (0.2) and ask for JSON only; validate schema.
· File corruption: Catch exception, delete temp file, mark job as failed.
· Hugging Face token missing: Exit with clear error during startup.
· Ollama not running: Health check before each analysis; restart if needed.

8. Deployment & Setup on Ubuntu 22.04/24.04

Step‑by‑step for the coding agent:

1. System dependencies
   ```bash
   sudo apt update && sudo apt install -y ffmpeg python3-pip redis-server
   ```
2. Python environment
   ```bash
   python3 -m venv /opt/ctae/venv
   source /opt/ctae/venv/bin/activate
   pip install whisperx torch ollama fastapi uvicorn rq redis
   ```
3. Hugging Face authentication
   · User must create token at huggingface.co/settings/tokens
   · Export HF_TOKEN=... in systemd service file.
4. Ollama installation
   ```bash
   curl -fsSL https://ollama.com/install.sh | sh
   ollama pull gemma4:e4b
   ```
5. Start services
   · Redis: sudo systemctl enable redis-server
   · Ollama: sudo systemctl enable ollama
   · Worker: rq worker --url redis://localhost:6379 (run 2 workers)
   · API: uvicorn main:app --host 0.0.0.0 --port 8000
6. Systemd units for workers and API (provided as templates).

9. Acceptance Criteria

· User can upload 2‑min and 10‑min audio files; both succeed within reasonable time.
· Transcript accurately separates two distinct speakers (test with a sample call).
· Summary and action items are relevant and correctly assigned.
· Two concurrent uploads process in parallel; third goes to queue.
· System runs continuously for 48 hours without memory leaks.
· Fallback to manual export works when calendar/todo APIs are disabled.

10. Deliverables for the Coding Agent

· Source code (Python) with clear comments.
· README containing setup instructions, environment variables, and example API calls.
· Systemd service files (.service) for API, worker, and optional redis/ollama.
· Sample test audio (2 min, two speakers) and expected output JSON.
· Docker Compose (optional but preferred) for easy reproduction.

---
