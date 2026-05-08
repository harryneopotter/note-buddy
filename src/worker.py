import json
from src.models.database import get_job, update_job_status, update_job_result, extract_and_store_actions
from src.pipeline.orchestrator import run_pipeline
from src.services.storage import cleanup_job
from src.models.schemas import TranscriptResponse, TranscriptSegment, AnalysisResponse, ActionItem, CalendarEvent


def process_job(job_id: str) -> None:
    job = get_job(job_id)
    if not job:
        return

    audio_path = job.get("audio_path")
    if not audio_path:
        update_job_status(job_id, "failed", error_message="No audio_path")
        return

    try:
        ctx = run_pipeline(
            job_id=job_id,
            audio_path=audio_path,
            original_filename=job.get("original_filename", ""),
        )

        asr_data = ctx.get("asr", {})
        segments_data = asr_data.get("segments", [])

        transcript = TranscriptResponse(
            segments=[TranscriptSegment(**s) for s in segments_data],
            full_text=asr_data.get("full_text", {}),
        )

        validate_data = ctx.get("validate", {})
        analysis = AnalysisResponse(
            summary=ctx.get("insights", {}).get("summary", ""),
            action_items=[ActionItem(**a) for a in validate_data.get("action_items", [])],
            calendar_events=[CalendarEvent(**e) for e in validate_data.get("calendar_events", [])],
        )

        analysis_json = analysis.model_dump_json()
        update_job_result(
            job_id,
            transcript_json=transcript.model_dump_json(),
            analysis_json=analysis_json,
        )

        extract_and_store_actions(job_id, analysis_json)

    except Exception as e:
        update_job_status(job_id, "failed", error_message=str(e))
    finally:
        try:
            cleanup_job(job_id)
        except Exception:
            pass
