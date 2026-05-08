import os
from src.services.audio import validate_audio, convert_to_wav, ensure_temp_dir
from src.models.schemas import StageIngestOutput


def run_ingest(job_id: str, ctx: dict) -> dict:
    temp_path = ctx.get("_temp_path") or os.path.join("/tmp/ctae", job_id, f"original{os.path.splitext(ctx['original_filename'])[1]}")
    metadata = validate_audio(temp_path, ctx["original_filename"])
    ensure_temp_dir(job_id)
    wav_path = os.path.join("/tmp/ctae", job_id, "converted.wav")
    convert_to_wav(temp_path, wav_path)
    result = StageIngestOutput(
        audio_path=wav_path,
        duration_sec=metadata["duration"],
        format=metadata["format"],
        size_mb=metadata["size_mb"],
        rms=metadata["rms"],
    )
    return result.model_dump()
