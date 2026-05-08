from src.pipeline._llm import _call_llm, _build_transcript_text


def run_actions(job_id: str, ctx: dict) -> dict:
    transcript_text = _build_transcript_text(ctx)
    data = _call_llm(transcript_text)
    return {
        "action_items": data.get("action_items", []),
        "calendar_events": data.get("calendar_events", []),
        "_raw_llm_output": str(data),
    }
