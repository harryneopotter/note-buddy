import os
import json
from src.config import TEMP_DIR
from src.models.database import get_job, update_job_status, update_job_result, extract_and_store_actions
from src.services.audio import ensure_temp_dir, validate_audio, convert_to_wav
from src.services.transcription import TranscriptionService
from src.services.analysis import AnalysisService
from src.services.storage import cleanup_job


def process_job(job_id: str) -> None:
    """
    Process a transcription job end-to-end.
    This runs in a separate RQ worker process.
    """
    job = get_job(job_id)
    if not job:
        return

    audio_path = job.get("audio_path")
    if not audio_path:
        update_job_status(job_id, "failed", error_message="No audio_path")
        return

    try:
        update_job_status(job_id, "processing")

        svc_transcribe = TranscriptionService()
        transcript = svc_transcribe.transcribe(audio_path)

        svc_analysis = AnalysisService()
        analysis = svc_analysis.analyze(transcript)

        update_job_result(
            job_id,
            transcript_json=transcript.model_dump_json(),
            analysis_json=analysis.model_dump_json(),
        )

        extract_and_store_actions(job_id, analysis.model_dump_json())

    except Exception as e:
        update_job_status(job_id, "failed", error_message=str(e))
    finally:
        try:
            cleanup_job(job_id)
        except Exception:
            pass
