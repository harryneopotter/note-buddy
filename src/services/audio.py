import os
import subprocess
from pathlib import Path
from src.config import (
    ALLOWED_AUDIO_FORMATS,
    MAX_FILE_SIZE_MB,
    AUDIO_MIN_DURATION_SEC,
    AUDIO_MAX_DURATION_SEC,
    AUDIO_SILENCE_RMS_DB,
)
from src.services.errors import AudioValidationError
from src.services.storage import ensure_temp_dir


def validate_audio(file_path: str, original_filename: str) -> dict:
    """
    Validate audio file: format, size, duration, silence.
    Returns dict with metadata.
    Raises AudioValidationError on failure.
    """
    ext = Path(original_filename).suffix.lower()
    if ext not in ALLOWED_AUDIO_FORMATS:
        raise AudioValidationError(f"Unsupported format: {ext}. Allowed: {ALLOWED_AUDIO_FORMATS}")

    size_mb = os.path.getsize(file_path) / (1024 * 1024)
    if size_mb > MAX_FILE_SIZE_MB:
        raise AudioValidationError(f"File too large: {size_mb:.1f}MB > {MAX_FILE_SIZE_MB}MB limit")

    duration = get_audio_duration(file_path)
    if duration < AUDIO_MIN_DURATION_SEC:
        raise AudioValidationError(f"Audio too short: {duration:.0f}s < {AUDIO_MIN_DURATION_SEC}s minimum")
    if duration > AUDIO_MAX_DURATION_SEC:
        raise AudioValidationError(f"Audio too long: {duration:.0f}s > {AUDIO_MAX_DURATION_SEC}s maximum")

    rms = get_audio_rms(file_path)
    silence_threshold = 10 ** (AUDIO_SILENCE_RMS_DB / 20)
    if rms < silence_threshold:
        raise AudioValidationError(f"Audio is silent or near-silent (RMS: {rms:.4f})")

    return {"duration": duration, "format": ext, "size_mb": size_mb, "rms": rms}


def get_audio_duration(file_path: str) -> float:
    """Get audio duration in seconds via ffprobe."""
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        file_path
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    try:
        return float(result.stdout.strip())
    except ValueError:
        raise AudioValidationError(f"Invalid or corrupted audio file: unable to read duration")


def get_audio_rms(file_path: str) -> float:
    """Get audio RMS amplitude via ffmpeg."""
    cmd = [
        "ffmpeg", "-i", file_path,
        "-af", "volumedetect",
        "-f", "null", "-"
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    for line in result.stderr.splitlines():
        if "mean_volume" in line:
            try:
                db = float(line.split("mean_volume:")[1].split("dB")[0].strip())
                return 10 ** (db / 20)
            except (IndexError, ValueError):
                pass
    return 0.0


def convert_to_wav(input_path: str, output_path: str) -> str:
    """
    Convert audio to 16kHz mono 16-bit WAV via ffmpeg.
    Returns path to converted file.
    Raises AudioValidationError on failure.
    """
    cmd = [
        "ffmpeg", "-y", "-i", input_path,
        "-ar", "16000", "-ac", "1", "-sample_fmt", "s16",
        output_path
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if result.returncode != 0:
        raise AudioValidationError(f"ffmpeg conversion failed: {result.stderr[:200]}")
    return output_path