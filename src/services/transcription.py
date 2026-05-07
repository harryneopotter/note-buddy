import os
import whisperx
from src.config import (
    OLLAMA_HOST, OLLAMA_MODEL, WHISPER_MODEL, WHISPER_DEVICE, HF_TOKEN,
    WHISPER_COMPUTE_TYPE, MAX_CONCURRENT_JOBS, OMP_NUM_THREADS
)
from src.models.schemas import TranscriptResponse, TranscriptSegment
from src.services.errors import TranscriptionError


_model_cache = None

class TranscriptionService:
    def __init__(self):
        global _model_cache
        os.environ["OMP_NUM_THREADS"] = str(OMP_NUM_THREADS)
        if not HF_TOKEN:
            raise TranscriptionError("HF_TOKEN is required for diarization. Set it in .env")

        if _model_cache is None:
            _model_cache = whisperx.load_model(
                WHISPER_MODEL,
                device=WHISPER_DEVICE,
                compute_type=WHISPER_COMPUTE_TYPE,
            )
        self.model = _model_cache
        self.hf_token = HF_TOKEN
    
    def transcribe(self, audio_path: str) -> TranscriptResponse:
        try:
            result = self.model.transcribe(audio_path, language=None, task="transcribe")
            
            try:
                model_a, metadata = whisperx.load_align_model(
                    language_code=result["language"],
                    device=WHISPER_DEVICE,
                )
                aligned = whisperx.align(
                    result["segments"],
                    model_a,
                    metadata,
                    audio_path,
                    device=WHISPER_DEVICE,
                )
                segments_to_use = aligned["segments"]
            except Exception:
                segments_to_use = result["segments"]
            
            try:
                diarize_model = whisperx.DiarizationPipeline(
                    use_auth_token=self.hf_token,
                    device=WHISPER_DEVICE,
                )
                diarize_segments = diarize_model(audio_path)
                aligned_segments = whisperx.assign_word_speakers(
                    diarize_segments,
                    segments_to_use,
                )
            except Exception:
                for seg in segments_to_use:
                    seg["speaker"] = "Speaker A"
                aligned_segments = segments_to_use
            
            # Build response
            segments = []
            full_text = {}
            
            for seg in aligned_segments:
                speaker = seg.get("speaker", "Speaker A")
                text = seg.get("text", "").strip()
                
                if not text:
                    continue
                
                segments.append(TranscriptSegment(
                    start=seg.get("start", 0.0),
                    end=seg.get("end", 0.0),
                    text=text,
                    speaker=speaker,
                ))
                
                if speaker not in full_text:
                    full_text[speaker] = ""
                full_text[speaker] += " " + text
            
            return TranscriptResponse(segments=segments, full_text=full_text)
            
        except Exception as e:
            raise TranscriptionError(f"Transcription failed: {str(e)}")
