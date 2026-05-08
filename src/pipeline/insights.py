from src.pipeline._llm import _call_llm, _build_transcript_text


def run_insights(job_id: str, ctx: dict) -> dict:
    transcript_text = _build_transcript_text(ctx)
    data = _call_llm(transcript_text)
    return {
        "summary": data.get("summary", ""),
        "_raw_llm": data,
    }
