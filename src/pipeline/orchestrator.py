import time
import hashlib
import json
from typing import Any, Callable
from src.models.database import create_pipeline_run, complete_pipeline_run, get_pipeline_runs, update_job_status
from src.config import LLAMA_CPP_MODEL


StageFunc = Callable[[str, dict], dict]


def _run_stage(job_id: str, stage_name: str, func: StageFunc, context: dict) -> dict:
    run_id = create_pipeline_run(job_id, stage_name)
    start = time.time()
    try:
        result = func(job_id, context)
        elapsed_ms = int((time.time() - start) * 1000)
        output_hash = hashlib.sha256(json.dumps(result, sort_keys=True, default=str).encode()).hexdigest()[:12]
        model_ver = result.pop("_model_used", LLAMA_CPP_MODEL) if isinstance(result, dict) else None
        prompt_used = result.pop("_prompt_used", None) if isinstance(result, dict) else None
        complete_pipeline_run(
            run_id, "success", elapsed_ms,
            output_hash=output_hash,
            model_version=model_ver,
            prompt_content=prompt_used,
        )
        result["_run_id"] = run_id
        result["_stage"] = stage_name
        result["_duration_ms"] = elapsed_ms
        return result
    except Exception as e:
        elapsed_ms = int((time.time() - start) * 1000)
        complete_pipeline_run(run_id, "failed", elapsed_ms, error_message=str(e))
        raise


def run_pipeline(job_id: str, audio_path: str, original_filename: str) -> dict:
    from src.pipeline.ingest import run_ingest
    from src.pipeline.asr import run_asr
    from src.pipeline.participants import run_participants
    from src.pipeline.insights import run_insights
    from src.pipeline.actions import run_actions
    from src.pipeline.normalize import run_normalize
    from src.pipeline.validate import run_validate

    update_job_status(job_id, "PROCESSING")

    ctx = {"audio_path": audio_path, "original_filename": original_filename, "job_id": job_id}

    ctx["ingest"] = _run_stage(job_id, "ingest", run_ingest, ctx)
    ctx["asr"] = _run_stage(job_id, "asr", run_asr, ctx)
    ctx["participants"] = _run_stage(job_id, "participants", run_participants, ctx)
    ctx["insights"] = _run_stage(job_id, "insights", run_insights, ctx)
    ctx["actions"] = _run_stage(job_id, "actions", run_actions, ctx)
    ctx["normalize"] = _run_stage(job_id, "normalize", run_normalize, ctx)
    ctx["validate"] = _run_stage(job_id, "validate", run_validate, ctx)

    return ctx
