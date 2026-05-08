import json
import httpx
from src.config import LLAMA_CPP_HOST, LLAMA_CPP_MODEL, OLLAMA_HOST, OLLAMA_MODEL, LLM_BACKEND

SUMMARY_PROMPT = """Analyze this call transcript using the Pāṇinian Kāraka system.

For every action item, identify these mandatory roles:
- Kartā (Agent): Who performs the action? (the DOER, not the requester)
- Karma (Object): What specific goal or deliverable?
- Adhikaraṇa (Locus): WHEN or WHERE does this occur? (deadline — REQUIRED for every action)

CRITICAL RULES:
- Every action MUST have an adhikaraṇa (time reference). Infer the most likely deadline from context.
- Kartā is the person who AGREES to do the work, not the person who asks for it.
- If Speaker A says "Can you do X by Friday?" and Speaker B says "Sure" — kartā is Speaker B, adhikaraṇa is THIS_FRIDAY.

Output ONLY valid JSON with this exact structure:
{{"summary": "2-3 sentence summary", "action_items": [{{"description": "...", "assignee": "Speaker X", "deadline": "DATE_REFERENCE"}}], "calendar_events": [{{"title": "...", "date": "DATE_REFERENCE", "time": "HH:MM or null", "duration_minutes": 30 or null}}]}}

Deadlines: use TOMORROW, THIS_FRIDAY, NEXT_MONDAY, IN_3_DAYS, or YYYY-MM-DD. Never use null unless absolutely impossible to infer.
No markdown, no code fences. Start directly with {{.

Transcript:
{transcript}"""

_extraction_cache = {}


def _call_llm(transcript_text: str) -> dict:
    cache_key = hash(transcript_text)
    if cache_key in _extraction_cache:
        return _extraction_cache[cache_key]

    if LLM_BACKEND == "llama_cpp":
        prompt = SUMMARY_PROMPT.format(transcript=transcript_text)
        payload = {
            "model": LLAMA_CPP_MODEL,
            "messages": [
                {"role": "system", "content": "You analyze call transcripts. Output ONLY raw JSON. No markdown, no code fences."},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.1,
            "max_tokens": 512,
        }
        resp = httpx.post(f"{LLAMA_CPP_HOST}/v1/chat/completions", json=payload, timeout=120.0)
        resp.raise_for_status()
        raw = resp.json()["choices"][0]["message"]["content"].strip()
    else:
        import ollama
        client = ollama.Client(host=OLLAMA_HOST)
        prompt = SUMMARY_PROMPT.format(transcript=transcript_text)
        resp = client.generate(model=OLLAMA_MODEL, prompt=prompt, options={"temperature": 0.1})
        raw = resp["response"].strip()

    parsed = _parse_json(raw)
    _extraction_cache[cache_key] = parsed or {}
    return _extraction_cache[cache_key]


def _parse_json(raw: str) -> dict | None:
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass
    for marker in ["```json", "```"]:
        if marker in raw:
            try:
                chunk = raw.split(marker)[1].split("```")[0]
                return json.loads(chunk.strip())
            except (json.JSONDecodeError, IndexError):
                pass
    try:
        start = raw.index("{")
        end = raw.rindex("}") + 1
        return json.loads(raw[start:end])
    except (ValueError, json.JSONDecodeError):
        pass
    return None


def _build_transcript_text(ctx: dict) -> str:
    segments = ctx["asr"]["segments"]
    lines = [f"[{s.get('speaker','?')}]: {s.get('text','')}" for s in segments]
    return "\n".join(lines)
