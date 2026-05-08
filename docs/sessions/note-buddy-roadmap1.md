**Repo-Specific Checklist**

Treat the current repo as an internal prototype with two layers:

- visible product proof
- hidden evaluation and reliability machinery

Keep the UI. Change the center of gravity.

**1. Reshape The Backend Around Pipeline Stages**

Keep `src/routers/` thin and move workflow logic into explicit pipeline modules.

Add:
- `src/pipeline/ingest.py`
- `src/pipeline/asr.py`
- `src/pipeline/participants.py`
- `src/pipeline/insights.py`
- `src/pipeline/actions.py`
- `src/pipeline/normalize.py`
- `src/pipeline/validate.py`
- `src/pipeline/orchestrator.py`

Refactor these current files:
- [src/routers/upload.py](</G:/AI Work/Work/personal/notes-buddy/src/routers/upload.py>)
- [src/worker.py](</G:/AI Work/Work/personal/notes-buddy/src/worker.py>)
- [src/services/transcription.py](</G:/AI Work/Work/personal/notes-buddy/src/services/transcription.py>)
- [src/services/analysis.py](</G:/AI Work/Work/personal/notes-buddy/src/services/analysis.py>)

Target:
- routers only accept request / return response
- worker calls orchestrator
- orchestrator runs stage-by-stage and records outputs

**2. Expand The Data Model For Reliability**

Your current DB is too job/result oriented. Extend it so each run is inspectable.

Update:
- [src/models/database.py](</G:/AI Work/Work/personal/notes-buddy/src/models/database.py>)
- [src/models/schemas.py](</G:/AI Work/Work/personal/notes-buddy/src/models/schemas.py>)

Add fields/tables for:
- job stage status
- stage timestamps
- ASR model version
- insight model version
- prompt version
- raw transcript JSON
- normalized transcript JSON
- raw insight/action JSON
- normalized action JSON
- validation flags
- confidence fields
- capture context: `call`, `meeting`, `car`, `noisy_room`, etc.
- participant records
- reviewer corrections

Recommended new concepts:
- `participants`
- `job_runs` or `pipeline_runs`
- `action_reviews`

**3. Add Participant Resolution As A First-Class Layer**

This is one of the most important missing pieces.

Add:
- `src/pipeline/participants.py`
- participant schemas in [src/models/schemas.py](</G:/AI Work/Work/personal/notes-buddy/src/models/schemas.py>)

Need support for:
- `speaker_label`
- `display_name`
- `canonical_person_id`
- `is_unknown`
- `mentioned_person`
- `assignee`

Then update:
- [src/services/transcription.py](</G:/AI Work/Work/personal/notes-buddy/src/services/transcription.py>)
- [src/services/analysis.py](</G:/AI Work/Work/personal/notes-buddy/src/services/analysis.py>)
- [src/models/database.py](</G:/AI Work/Work/personal/notes-buddy/src/models/database.py>)

Goal:
- no user-facing action should end with only `Speaker A`

**4. Tighten Action Modeling**

Current actions are too flat for safe review.

Update:
- [src/models/schemas.py](</G:/AI Work/Work/personal/notes-buddy/src/models/schemas.py>)
- [src/models/database.py](</G:/AI Work/Work/personal/notes-buddy/src/models/database.py>)
- [src/routers/actions.py](</G:/AI Work/Work/personal/notes-buddy/src/routers/actions.py>)

Add per-action fields:
- `confidence_overall`
- `confidence_assignee`
- `confidence_date`
- `confidence_type`
- `ambiguity_flags`
- `validation_errors`
- `source_span` or `source_quote`
- `state`

Recommended states:
- `suggested`
- `needs_review`
- `approved`
- `blocked`
- `invalid`

Then split:
- model-proposed action
- normalized action
- approved execution payload

**5. Keep Deterministic Logic Out Of The Model**

You already did this for dates. Keep pushing the same pattern.

Create:
- `src/pipeline/normalize.py`
- `src/pipeline/validate.py`

Move or centralize there:
- date normalization
- time normalization
- action type mapping
- duplicate merge/collapse
- duration defaults
- required field checks
- safe/unsafe classification

Refactor logic currently spread across:
- [src/services/analysis.py](</G:/AI Work/Work/personal/notes-buddy/src/services/analysis.py>)
- [src/models/database.py](</G:/AI Work/Work/personal/notes-buddy/src/models/database.py>)

**6. Turn The UI Into A Review Console**

Keep polishing the UI, but bias it toward review and trust.

Prioritize:
- [templates/upload.html](</G:/AI Work/Work/personal/notes-buddy/templates/upload.html>)
- [templates/result.html](</G:/AI Work/Work/personal/notes-buddy/templates/result.html>)
- [templates/actions.html](</G:/AI Work/Work/personal/notes-buddy/templates/actions.html>)
- [templates/status.html](</G:/AI Work/Work/personal/notes-buddy/templates/status.html>)
- [templates/jobs.html](</G:/AI Work/Work/personal/notes-buddy/templates/jobs.html>)

Add to UI:
- visible pipeline stages
- validation badges
- confidence indicators
- “needs review because…” explanations
- participant mapping view
- raw vs normalized debug drawer
- mock execution preview
- reviewer correction inputs

Avoid spending time on:
- marketing-style pages
- auth screens
- real production settings UX

**7. Add Evaluation Support Inside The Repo**

If the benchmark code is local but uncommitted, bring a minimal version into the repo.

Add:
- `src/evals/runner.py`
- `src/evals/scoring.py`
- `src/evals/datasets.py`
- `src/evals/reporting.py`
- `docs/eval-protocol.md`

Optional folder:
- `evals/fixtures/` for metadata only
- avoid committing sensitive audio unless safe

Track:
- ASR usability
- participant/assignee correctness
- strict action precision
- candidate recall
- date correctness
- failure reason tags

**8. Fix The Current Review Risks Before Adding More Features**

From the earlier review, I would fix these before expanding scope:

- route collision in [src/routers/actions.py](</G:/AI Work/Work/personal/notes-buddy/src/routers/actions.py>)
- unsafe `innerHTML` rendering in:
  - [templates/result.html](</G:/AI Work/Work/personal/notes-buddy/templates/result.html>)
  - [templates/actions.html](</G:/AI Work/Work/personal/notes-buddy/templates/actions.html>)
- optional `decision` causing server failure in [src/routers/actions.py](</G:/AI Work/Work/personal/notes-buddy/src/routers/actions.py>)
- eager service imports in [src/services/__init__.py](</G:/AI Work/Work/personal/notes-buddy/src/services/__init__.py>)
- upload reading whole file into memory in:
  - [src/services/storage.py](</G:/AI Work/Work/personal/notes-buddy/src/services/storage.py>)
  - [src/routers/upload.py](</G:/AI Work/Work/personal/notes-buddy/src/routers/upload.py>)

Those are not product-theory issues. They are prototype reliability issues.

**9. Suggested Work Order**

**Week 1**
- fix the known review issues
- add explicit pipeline stages
- store run metadata and model/prompt versions
- separate raw and normalized outputs

**Week 2**
- add participant resolution
- add action validation fields and states
- update action review UI to show uncertainty and corrections

**Week 3**
- commit minimal eval harness
- add scoring and saved review outcomes
- compare model/prompt combinations systematically

**Week 4**
- improve jobs/status/result screens into a clean internal review console
- add mock execution gating based on action state

**What Not To Do Yet**

- mobile app code
- real calendar/email execution by default
- production multi-user architecture
- scaling work
- deep queue/infrastructure polish

**Bottom Line**

Use this repo to prove:

- transcript is usable
- assignee mapping is trustworthy enough for review
- actions are precise enough to be safely reviewed
- risky outputs are visibly blocked

Once that works consistently, then the app starts.

If you want, the next step can be a literal implementation task list with file-by-file edits and priorities marked `P0`, `P1`, `P2`.