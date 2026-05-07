import uuid
import os
from fastapi import APIRouter, UploadFile, File, HTTPException
from src.models.schemas import UploadResponse
from src.models.database import create_job, update_job_audio_path
from src.services.audio import validate_audio, convert_to_wav, ensure_temp_dir
from src.services.storage import save_upload
from src.services.queue import enqueue_job
from src.services.errors import AudioValidationError

router = APIRouter()


@router.post("/upload", response_model=UploadResponse)
async def upload_audio(file: UploadFile = File(...)):
    """
    Upload an audio file for transcription.
    Accepts: .mp3, .wav, .m4a, .ogg (max 50MB, 2-10 min).
    Returns job_id for status polling.
    """
    job_id = str(uuid.uuid4())

    try:
        temp_path = await save_upload(file, job_id, file.filename)

        metadata = validate_audio(temp_path, file.filename)

        ensure_temp_dir(job_id)
        wav_path = os.path.join(os.path.dirname(temp_path), "converted.wav")
        convert_to_wav(temp_path, wav_path)

        original_format = file.filename.rsplit(".", 1)[-1].lower()
        create_job(original_filename=file.filename, original_format=original_format, job_id=job_id)
        update_job_audio_path(job_id, wav_path)

        enqueue_job(job_id)

        return UploadResponse(job_id=job_id, message="Job queued for processing")

    except AudioValidationError as e:
        raise HTTPException(status_code=e.status_code, detail=e.message)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")