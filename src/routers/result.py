import json
from fastapi import APIRouter, HTTPException
from src.models.schemas import JobResultResponse, JobResponse, TranscriptResponse, AnalysisResponse, JobStatus
from src.models.database import get_job

router = APIRouter()


@router.get("/result/{job_id}", response_model=JobResultResponse)
async def get_job_result(job_id: str):
    """
    Get full result of a completed transcription job.
    Returns transcript, diarization, summary, action items, and calendar events.
    """
    job = get_job(job_id)
    
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    status = JobStatus(job["status"])
    
    if status == JobStatus.QUEUED or status == JobStatus.PROCESSING:
        raise HTTPException(status_code=202, detail=f"Job is {status.value}, not yet completed")
    
    if status == JobStatus.FAILED:
        raise HTTPException(status_code=500, detail=f"Job failed: {job.get('error_message', 'Unknown error')}")
    
    # Parse stored JSON
    transcript_json = job.get("transcript_json")
    analysis_json = job.get("analysis_json")
    
    if transcript_json:
        transcript = TranscriptResponse.model_validate_json(transcript_json)
    else:
        transcript = TranscriptResponse(segments=[], full_text={})
    
    if analysis_json:
        analysis = AnalysisResponse.model_validate_json(analysis_json)
    else:
        analysis = AnalysisResponse(summary="", action_items=[], calendar_events=[])
    
    job_response = JobResponse(
        id=job_id,
        status=status,
        created_at=job["created_at"],
        audio_path=job.get("audio_path"),
        error_message=job.get("error_message"),
    )
    
    return JobResultResponse(job=job_response, transcript=transcript, analysis=analysis)
