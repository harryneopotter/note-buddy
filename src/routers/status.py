from fastapi import APIRouter, HTTPException
from src.models.schemas import StatusResponse, JobStatus
from src.models.database import get_job

router = APIRouter()


@router.get("/status/{job_id}", response_model=StatusResponse)
async def get_job_status(job_id: str):
    """
    Get status of a transcription job.
    Returns: queued, processing, completed, or failed.
    """
    job = get_job(job_id)

    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    status = JobStatus(job["status"])
    error = job.get("error_message") if status == JobStatus.FAILED else None

    return StatusResponse(
        job_id=job_id,
        status=status,
        error=error,
    )