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

### 15. [RESOLVED] Ollama analysis returns malformed JSON (all jobs fail at summary extraction)

| Attribute | Detail |
|-----------|--------|
| **Error** | `'\n  "summary"'` — JSON decode failure at `json.loads()` in the analysis service |
| **Context** | Every job that passes transcription fails at the Ollama analysis step. The model (`hf.co/mradermacher/gemma-4-E4B-i1-GGUF:Q4_K_M`) responds with a malformed JSON string — often just a bare key like `"summary"` or a partial fragment |
| **Root cause** | Ollama + Gemma 4 do not play well together, particularly when structured JSON output is required. Ollama's chat template processing and lack of grammar-constrained generation cause Gemma 4 to produce incomplete or malformed JSON consistently. This is not a model quality issue — the same GGUF file works correctly under llama.cpp. |
| **Resolution** | Migrated from Ollama to **llama.cpp** with grammar-constrained generation. A GBNF grammar file (`etc/action-grammar.gbnf`) constrains the model's token output to valid JSON matching the extraction schema. The model literally cannot produce a token sequence that would result in malformed JSON. |
| **Eval confirmation** | Post-fix eval on 5 entries shows **100% parse success rate** (was ~0% under Ollama). Full pipeline scores: 0.947 action F1, 1.0 precision, 0.9 recall, 0.9 assignee accuracy. |

---

### 16. Qwen 3.5 35B-A3B GGUF — chat template mismatch with llama.cpp

| Attribute | Detail |
|-----------|--------|
| **Error** | Empty responses from llama.cpp when using `Qwen_Qwen3.5-35B-A3B-Q4_K_M.gguf` — 0% parse rate across 5 eval entries, 0 chars returned, ~50s timeout per entry |
| **Context** | Attempted to compare Gemma 4 E4B against Qwen 3.5 for model selection experiments. The Qwen GGUF is 20GB (MoE, ~3B active parameters). Server loaded successfully but produced empty `content` fields in chat completions responses. |
| **Probable cause** | Qwen 3.5 uses a different chat template format (likely requiring `chatml` or Qwen-specific tokenization) that doesn't align with llama.cpp's default processing. The grammar-constrained generation may also conflict with the MoE architecture's special tokens. |
| **Status** | **DEFERRED** — not investigated further. Gemma 4 E4B via llama.cpp achieved 100% parse rate and best scores, making Qwen comparison unnecessary. Other MoE models in the GGUF pool (`Qwen3-30B-A3B`, `Nemotron-Cascade-30B-A3B`) share similar architecture and were not tested. |
| **Fix** | No fix attempted. If Qwen comparison becomes necessary, would need to: (1) verify chat template via llama.cpp's template detection, (2) test without grammar first, (3) potentially use Ollama for Qwen instead. |

---

### 17. llama-mtmd-cli requires `--jinja` flag for Gemma 4 chat template

| Attribute | Detail |
|-----------|--------|
| **Error** | `terminate called after throwing an instance of 'std::runtime_error' what(): this custom template is not supported, try using --jinja` |
| **Context** | When running `llama-mtmd-cli` with Gemma 4 E4B Q4_K_M GGUF and its mmproj for direct-audio transcription, the binary crashes during chat template processing. |
| **Cause** | Gemma 4 uses a Jinja-based chat template that the default template parser doesn't support. The `--jinja` flag enables the Jinja renderer. |
| **Fix** | Always pass `--jinja` when using `llama-mtmd-cli` with Gemma 4 models. Without it, the template application throws `std::runtime_error` on startup. |

---

### 18. WhisperX fails on code-mixed Hindi/English — direct-audio Gemma handles it naturally

| Attribute | Detail |
|-----------|--------|
| **Observation** | On a 30-second real Swiggy delivery call with Hindi/English code-mixing, WhisperX forced Devanagari transcription and garbled the output. Gemma 4 direct audio transcribed it cleanly in both languages. |
| **Root cause** | WhisperX requires single-language detection before transcription. It detected Hindi at 0.69 confidence and forced all output through a Hindi language model, destroying the English portions. The alignment model download for Hindi also failed (cache permissions). |
| **Impact** | **Critical for production.** Code-mixed Hindi/English is the primary use case for this application (business calls in India). Every call that mixes languages will fail WhisperX. |
| **Fix** | Direct-audio Gemma 4 has no language detection step — it processes audio holistically and outputs text in whatever languages the speech contains. This is not a workaround; it's a fundamentally better architecture for the use case. |
| **Status** | **WhisperX is a production blocker for code-mixed audio.** Migration to direct-audio Gemma 4 for the ASR stage is recommended. |

---

### 19. [OBSERVATION] Kāraka prompt precision edge case with ambiguous dates

| Attribute | Detail |
|-----------|--------|
| **Observation** | When a transcript mentions both an original event date and a rescheduled date, the Kāraka prompt may assign the wrong date as the action deadline. In eval-004, "Update the calendar invite" was assigned NEXT_MONDAY (the rescheduled date) instead of THIS_FRIDAY (the original meeting date). |
| **Context** | Speaker A says "The deployment is scheduled for this Friday at 10am... Can we move it to Monday?" The action "update the calendar invite" is about the reschedule — the model correctly identifies NEXT_MONDAY as the new date, but the expected deadline was THIS_FRIDAY (when the update should happen before the meeting). |
| **Impact** | Low. The model's interpretation (NEXT_MONDAY = the event date for the invite) is arguably more correct than the ground truth expectation (THIS_FRIDAY = deadline to send the update). This is an eval dataset ambiguity, not a model error. |
| **Status** | **NOTED** — eval dataset may need revision for this case. Action deadline vs event date is genuinely ambiguous when the action IS updating the event. |
