
**1. Replace Task 1 route bug explanation**

Replace the `What to do` section in Task 1 with:

```md
**What to do**:
- In `src/routers/actions.py`, fix route ambiguity so static routes cannot be captured by dynamic `/{job_id}` routes.
- The primary collision risk is `GET /api/v1/actions/rules/` being matched by `GET /api/v1/actions/{job_id}` when route ordering or naming is too loose.
- `GET /api/v1/actions/{job_id}` and `GET /api/v1/actions/{job_id}/decisions` are distinct path shapes, so the fix should focus on making static and dynamic routes unambiguous.
- Preferred options:
  - (a) rename the job actions endpoint to something explicit like `GET /job/{job_id}` or `GET /jobs/{job_id}/actions`
  - (b) keep current shapes but ensure static routes like `/rules/` are defined safely and tested explicitly
- Verify that all action-related endpoints still work after the fix by adding targeted route tests.
- Add a test case for the fixed routes in `tests/test_api.py` or create `tests/test_actions_routes.py`.
```

Replace the acceptance criteria in Task 1 with:

```md
**Acceptance Criteria**:

- [ ] `GET /api/v1/actions/{job_id}` (or renamed equivalent) returns actions for a job without ambiguity
- [ ] `GET /api/v1/actions/{job_id}/decisions` returns decision logs correctly
- [ ] `GET /api/v1/actions/rules/` lists rules without being captured by a dynamic job_id route
- [ ] All existing tests pass: `python -m pytest tests/ -v`
```

**2. Replace the QA policy wording**

Replace this line:

```md
> **ZERO HUMAN INTERVENTION** — ALL verification is agent-executed. No exceptions.
```

with:

```md
> **NO USER-PERFORMED QA** — All verification must be executed by agents and tools. No manual user testing is required during implementation.
```

Then rename this section:

```md
- [ ] F3. **Real Manual QA** — `unspecified-high`
```

to:

```md
- [ ] F3. **End-to-End Agent QA** — `unspecified-high`
```

Replace its description with:

```md
Start from clean state. Execute every QA scenario from every task using agents/tools only — follow the exact steps, capture evidence, and verify cross-task integration: upload audio → process through pipeline → verify stage outputs in DB → view result page → review actions → decide on actions → verify state transitions. Test edge cases: empty transcript, diarization failure, Ollama unreachable, invalid audio. Save to `.sisyphus/evidence/final-qa/`.
```

**3. Add checkpoint gates after Wave 0 and Wave 2**

Insert this section after `### Parallel Execution Waves` or after the dependency matrix:

```md
### Checkpoint Gates

Execution must pause at these gates before continuing.

#### Gate A — After Wave 0
Required before starting Wave 1:
- All known bug-fix tasks complete
- `python -m pytest tests/ -v` passes or only has pre-existing, explicitly documented failures
- Route behavior, XSS fixes, import behavior, and upload path are re-checked
- Short go/no-go summary recorded:
  - what changed
  - what remains risky
  - whether pipeline refactor should proceed unchanged

#### Gate B — After Wave 2
Required before starting Wave 3:
- Orchestrator is wired and worker uses it
- Pipeline stage boundaries are working and outputs are recorded
- Schema changes are stable enough for UI/evals work
- Short go/no-go summary recorded:
  - whether stage model is still correct
  - whether participant/action modeling needs adjustment
  - whether UI/evals should proceed as planned or be reduced
```

**4. Optional lightening of evidence burden**

If you want to reduce overhead, replace:

```md
Every task MUST include agent-executed QA scenarios.
Evidence saved to `.sisyphus/evidence/task-{N}-{scenario-slug}.{ext}`.
```

with:

```md
Every task must include agent-executed QA scenarios.
Evidence should be saved for meaningful verification steps, especially bug fixes, pipeline boundaries, schema changes, UI review flows, and eval outputs.
Small low-risk tasks may share a single evidence artifact at the wave level instead of one artifact per sub-scenario.
```


