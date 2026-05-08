import httpx
import json
from src.models.database import create_participant, get_participants
from src.config import LLAMA_CPP_MODEL

NAME_INFERENCE_HOST = "http://localhost:8083"  # no-grammar instance for name inference

NAME_INFERENCE_PROMPT = """Identify the speakers in this transcript. For each speaker label (Speaker A, Speaker B, etc.), infer their likely name from the conversation context. Output ONLY raw JSON:
{"participants": [{"speaker_label": "Speaker A", "inferred_name": "Name or null", "confidence": 0.0}]}

Transcript:
{transcript}"""


def _infer_names(transcript_text: str) -> list[dict]:
    prompt = NAME_INFERENCE_PROMPT.format(transcript=transcript_text)
    payload = {
        "model": LLAMA_CPP_MODEL,
        "messages": [
            {"role": "system", "content": "You identify speakers. Output ONLY raw JSON. No thinking. No markdown."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.1,
        "max_tokens": 150,
    }
    try:
        resp = httpx.post(f"{NAME_INFERENCE_HOST}/v1/chat/completions", json=payload, timeout=30.0)
        resp.raise_for_status()
        raw = resp.json()["choices"][0]["message"]["content"].strip()
        if raw.startswith("```"):
            for marker in ["```json", "```"]:
                if marker in raw:
                    raw = raw.split(marker)[1].split("```")[0]
        data = json.loads(raw)
        return data.get("participants", [])
    except Exception:
        return []


def run_participants(job_id: str, ctx: dict) -> dict:
    segments = ctx["asr"]["segments"]
    transcript_text = "\n".join(
        f"[{s.get('speaker','?')}]: {s.get('text','')}" for s in segments
    )

    seen = set()
    speaker_labels = []
    for seg in segments:
        sp = seg.get("speaker", "Speaker A")
        if sp not in seen:
            seen.add(sp)
            speaker_labels.append(sp)

    inferred = _infer_names(transcript_text)
    name_map = {p["speaker_label"]: p for p in inferred}

    participants = []
    for label in speaker_labels:
        match = name_map.get(label, {})
        resolved = match.get("inferred_name")
        confidence = match.get("confidence")
        method = "llm_inferred" if resolved and resolved != "null" else "diarization_only"
        p = create_participant(
            job_id,
            speaker_label=label,
            resolved_name=resolved if resolved and resolved != "null" else None,
            confidence=confidence,
            method=method,
        )
        participants.append(p)

    return {
        "participants": participants,
        "speaker_labels": speaker_labels,
    }
