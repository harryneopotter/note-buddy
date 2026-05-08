from src.services.transcription import TranscriptionService

_svc_asr = None


def run_asr(job_id: str, ctx: dict) -> dict:
    global _svc_asr
    if _svc_asr is None:
        _svc_asr = TranscriptionService()
    audio_path = ctx["ingest"]["audio_path"]
    transcript = _svc_asr.transcribe(audio_path)
    return {
        "segments": [s.model_dump() for s in transcript.segments],
        "full_text": transcript.full_text,
    }
