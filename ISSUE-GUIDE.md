# CTAE Troubleshooting Guide

Errors encountered during development, their root causes, and how they were fixed.

---

### 1. Redis not installed

| Attribute | Detail |
|-----------|--------|
| **Error** | `Unit redis-server.service not found` |
| **Context** | RQ queue requires a running Redis instance |
| **Fix** | `sudo apt install -y redis-server && redis-server --daemonize yes` |

---

### 2. RQ worker import error

| Attribute | Detail |
|-----------|--------|
| **Error** | `ValueError: Invalid attribute name: worker.process_job` |
| **Cause** | The worker function was enqueued as the dotted path `"worker.process_job"`, but no top-level `worker` module exists — the function lives in `src/worker.py` |
| **Fix** | Changed the dotted path in `src/services/queue.py` from `"worker.process_job"` to `"src.worker.process_job"` |

---

### 3. Import path inconsistencies

| Attribute | Detail |
|-----------|--------|
| **Error** | `ModuleNotFoundError` across multiple files |
| **Cause** | Some modules used relative-style imports (`from services.audio import ...`) while others used the full project prefix (`from src.services.audio import ...`). Python's import system treated `services` as a standalone top-level package, which didn't exist |
| **Fix** | Standardized every import to use the `src.` prefix: `from src.services.` and `from src.models.` throughout `src/`, `worker.py`, and test files |

---

### 4. `TemplateResponse` argument order

| Attribute | Detail |
|-----------|--------|
| **Error** | `TypeError: unhashable type: 'dict'` on page routes |
| **Cause** | Starlette's `TemplateResponse(request, name, context)` expects positional order: `(request, template_name, context)`. Several routes in `src/main.py` passed the context dict second, causing Starlette to try using the dict as the template name (unhashable) |
| **Fix** | Corrected all `TemplateResponse` calls to the proper order: `TemplateResponse(request, "template.html", {"request": request})` |

---

### 5. Job `audio_path` never saved

| Attribute | Detail |
|-----------|--------|
| **Error** | Jobs stuck in `queued` forever; worker silently exits with log message "No audio_path for job" |
| **Cause** | `create_job()` in `src/database.py` does not accept or set an `audio_path` field. The `update_job_audio_path()` function was not defined, so the upload route never saved the stored file path before calling `enqueue_job()`. The worker then read `None` from `job.audio_path` and aborted |
| **Fix** | 1. Added `update_job_audio_path(job_id, path)` to `src/database.py`<br>2. Called `update_job_audio_path()` in the upload endpoint between `create_job()` and `enqueue_job()` |

---

### 6. WhisperX `word_timestamps` kwarg not supported

| Attribute | Detail |
|-----------|--------|
| **Error** | `FasterWhisperPipeline.transcribe() got an unexpected keyword argument 'word_timestamps'` |
| **Cause** | WhisperX's `transcribe()` function passes kwargs through to `faster-whisper`'s `FasterWhisperPipeline.transcribe()`, which does not accept `word_timestamps`. That parameter is a WhisperX-level concept enabled implicitly |
| **Fix** | Removed `word_timestamps=True` from the `transcribe()` call. Used `language=None, task="transcribe"` instead |

---

### 7. `load_align_model()` missing `device` argument

| Attribute | Detail |
|-----------|--------|
| **Error** | `load_align_model() missing 1 required positional argument: 'device'` |
| **Cause** | `whisperx.load_align_model()` requires an explicit `device` parameter (e.g. `"cuda"` or `"cpu"`) |
| **Fix** | Added `device=WHISPER_DEVICE` to the `load_align_model()` call in `src/services/transcription.py` |

---

### 8. Ollama model name incorrect

| Attribute | Detail |
|-----------|--------|
| **Error** | Model not found, or returned unexpected/wrong responses |
| **Cause** | `.env` had `OLLAMA_MODEL=gemma4:e4b` but the actual model on the Ollama host is `hf.co/mradermacher/gemma-4-E4B-i1-GGUF:Q4_K_M`. The short name was never pulled |
| **Fix** | Updated `OLLAMA_MODEL` in `.env` to the full GGUF tag. Also removed duplicate `OLLAMA_MODEL` entries that had accumulated in the file |

---

### 9. Ollama model blob corrupted

| Attribute | Detail |
|-----------|--------|
| **Error** | HTTP 500 from Ollama when loading model — `blob sha256... is corrupted` |
| **Cause** | An earlier pull was interrupted, leaving a partially-downloaded or corrupted model blob in Ollama's storage |
| **Fix** | `ollama rm hf.co/mradermacher/gemma-4-E4B-i1-GGUF:Q4_K_M && ollama pull hf.co/mradermacher/gemma-4-E4B-i1-GGUF:Q4_K_M` — removed the broken model and re-pulled fresh |

---

### 10. HuggingFace cache permission denied

| Attribute | Detail |
|-----------|--------|
| **Error** | `PermissionError` at `/mnt/models/cache/huggingface/...` |
| **Cause** | WhisperX downloads alignment models from HuggingFace Hub into a cache directory owned by `ollama` user. The `ryzen` user (running the API) could not write to that directory |
| **Attempt a** | `sudo usermod -aG ollama ryzen` — ineffective because the cache directory had permissions `755`, not `775`, so group write access didn't help |
| **Attempt b** | Copying model files between cache directories — complicated by differing path structures and hash-based folder naming |
| **Attempt c** | Set `HF_HOME` and `TRANSFORMERS_CACHE` environment variables to a user-owned directory so HuggingFace downloads go somewhere writable |
| **Working fix** | Set `HF_HOME=/home/ryzen/.cache/huggingface` and `TRANSFORMERS_CACHE=/home/ryzen/.cache/huggingface` in the environment (or systemd service `Environment=` directives) so the downloading process uses a writable cache |

---

### 11. Uvicorn process frozen (Tracing Stop, `Tl` state)

| Attribute | Detail |
|-----------|--------|
| **Error** | Server running but not responding to requests — `curl` hangs indefinitely; `ps` shows `Tl` (Tracing Stop / zombie-ish) state |
| **Cause** | The process received `SIGSTOP` inadvertently. Possible causes: sending a signal with the wrong number via `kill`, or terminal job-control interference (`Ctrl+Z`-like behaviour) |
| **Fix** | `kill -9 PID` (SIGKILL, which cannot be caught) and restart the uvicorn process fresh |

---

### 12. `FAILED` status enum mismatch

| Attribute | Detail |
|-----------|--------|
| **Error** | `ValueError: 'FAILED' is not a valid JobStatus` |
| **Cause** | `JobStatus` enum in `src/schemas.py` had `FAILED = "failed"` (lowercase), but the database and worker set the status string to `"FAILED"` (uppercase). Pydantic's strict validation rejected the uppercase value |
| **Fix** | Changed the enum to `FAILED = "FAILED"` to match the database convention |

---

### 13. Audio shorter than 2 min rejected

| Attribute | Detail |
|-----------|--------|
| **Error** | `{"detail": "Audio too short: 36s < 120s minimum"}` |
| **Cause** | The uploaded file `callrec.m4a` was only 36 seconds long, below the `MIN_DURATION` threshold |
| **Fix** | User replaced the test file with `callrec2.m4a` (2 minutes 2 seconds), which passes validation |

---

### 14. Alignment model not found for Hindi

| Attribute | Detail |
|-----------|--------|
| **Error** | `The chosen align_model "theainerd/Wav2Vec2-large-xlsr-hindi" could not be found` |
| **Cause** | WhisperX auto-detected the audio language as Hindi (`hi`) and attempted to download a language-specific Wav2Vec2 alignment model from HuggingFace. That model repo is unavailable or the download failed |
| **Fix** | Wrapped the alignment step (`load_align_model()` / `align()`) in `src/services/transcription.py` inside a `try/except` block. If alignment fails, the function falls back to returning the raw WhisperX segments without word-level alignment |

---

### 15. [[CURRENT]] Ollama analysis returns malformed JSON (all jobs fail at summary extraction)

| Attribute | Detail |
|-----------|--------|
| **Error** | `'\n  "summary"'` — JSON decode failure at `json.loads()` in the analysis service |
| **Context** | Every job that passes transcription fails at the Ollama analysis step. The model (`hf.co/mradermacher/gemma-4-E4B-i1-GGUF:Q4_K_M`) responds with a malformed JSON string — often just a bare key like `"summary"` or a partial fragment — instead of a complete JSON object with `summary`, `action_items`, and `calendar_events` keys |
| **Symptoms** | Worker logs show `Successfully completed` in ~15s but error stored is `'"summary"'`. Transcription output is available but never stored because analysis fails first. No jobs ever reach `completed` status |
| **Attempted fixes** | 1. Updated model name from `gemma4:e4b` to the correct GGUF tag<br>2. Re-pulled corrupted model blob (`ollama rm` + `ollama pull`)<br>3. Wrapped alignment in try/except (transcription passes, but analysis still fails at Ollama)<br>4. Model appears in `ollama list` with 25 models available |
| **Status** | **UNRESOLVED** — still investigating whether the issue is in the prompt structure, the model quantization (Q4_K_M → too coarse for instruction following), the `num_predict` limit truncating output, or the JSON parsing logic in `analysis.py` |
| **Next steps to try** | 1. Test the model directly via `ollama generate` with the exact prompt from `analysis.py` to see raw output<br>2. Try a different model (`llama3.3:latest`) as a fallback in analysis<br>3. Relax JSON parsing to handle prefix tokens / partial responses<br>4. Increase `num_predict` from 512 to 1024<br>5. Add a retry with a simpler prompt (fewer constraints) |
