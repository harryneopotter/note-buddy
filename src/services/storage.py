import os
import shutil
from pathlib import Path
from src.config import TEMP_DIR, CLEANUP_AFTER_HOURS
from src.services.errors import StorageError


def ensure_temp_dir(job_id: str) -> str:
    """Create job temp directory."""
    job_dir = os.path.join(TEMP_DIR, job_id)
    os.makedirs(job_dir, exist_ok=True)
    return job_dir


async def save_upload(upload_file, job_id: str, original_filename: str) -> str:
    """
    Save uploaded file to job temp directory.
    Returns saved file path.
    """
    try:
        job_dir = ensure_temp_dir(job_id)
        ext = Path(original_filename).suffix.lower()
        dest_path = os.path.join(job_dir, f"original{ext}")
        content = await upload_file.read()
        with open(dest_path, "wb") as f:
            f.write(content)
        return dest_path
    except Exception as e:
        raise StorageError(f"Failed to save upload: {e}")


def get_result_path(job_id: str) -> str:
    """Get path to results directory."""
    return os.path.join(TEMP_DIR, job_id)


def cleanup_job(job_id: str) -> None:
    """Delete all files for a job."""
    job_dir = os.path.join(TEMP_DIR, job_id)
    if os.path.exists(job_dir):
        shutil.rmtree(job_dir)


def cleanup_old_jobs(max_age_hours: int = CLEANUP_AFTER_HOURS) -> int:
    """
    Delete job directories older than max_age_hours.
    Returns count of deleted directories.
    """
    if not os.path.exists(TEMP_DIR):
        return 0

    import time
    cutoff = time.time() - (max_age_hours * 3600)
    deleted = 0

    for job_id in os.listdir(TEMP_DIR):
        job_dir = os.path.join(TEMP_DIR, job_id)
        if os.path.isdir(job_dir):
            mtime = os.path.getmtime(job_dir)
            if mtime < cutoff:
                shutil.rmtree(job_dir)
                deleted += 1

    return deleted


def get_job_file(job_id: str, filename: str) -> str:
    """Get path to a specific job file."""
    return os.path.join(TEMP_DIR, job_id, filename)