import json
import time
import httpx
from pathlib import Path

from src.config import LLAMA_CPP_HOST, LLAMA_CPP_MODEL, OLLAMA_HOST, OLLAMA_MODEL, LLM_BACKEND
from src.evals.dataset import load_dataset
from src.evals.scorer import EvalScore, aggregate


PROMPTS = {
    "baseline": {
        "system": "You analyze call transcripts. Output ONLY raw JSON. No markdown, no code fences, no thinking. Start directly with {.",
        "user": """You analyze call transcripts. Output ONLY raw JSON with this exact structure:
{{"summary": "...", "action_items": [{{"description": "...", "assignee": "Speaker X", "deadline": "DATE_REFERENCE"}}], "calendar_events": [{{"title": "...", "date": "DATE_REFERENCE", "time": "HH:MM or null", "duration_minutes": 30 or null}}]}}
Use date references: TOMORROW, THIS_FRIDAY, NEXT_MONDAY, IN_3_DAYS, or YYYY-MM-DD.
No markdown, no code fences. Start directly with {{.

Transcript:
{transcript}""",
    },
    "fewshot": {
        "system": "You extract structured data from call transcripts. Output ONLY valid JSON.",
        "user": """Here is an example of the expected output format:

Input:
[Speaker A]: Hi, can you review my PR by Friday?
[Speaker B]: Sure, I will also schedule the demo for next Tuesday at 3pm.

Output:
{{"summary": "Speaker A asked for a PR review, and Speaker B agreed and will schedule a demo.", "action_items": [{{"description": "Review the PR", "assignee": "Speaker B", "deadline": "THIS_FRIDAY"}}], "calendar_events": [{{"title": "Demo", "date": "NEXT_TUESDAY", "time": "15:00", "duration_minutes": 30}}]}}

Now process this transcript. Output ONLY raw JSON. No markdown, no code fences.

Transcript:
{transcript}""",
    },
    "role-strict": {
        "system": "You are an executive assistant extracting action items from meeting transcripts for your manager. Accuracy is critical.",
        "user": """Analyze this call transcript. Extract:
1. A 2-3 sentence summary
2. All action items — each with a clear description, the person responsible (the DOER, not the requester), and the deadline if mentioned
3. Any calendar events mentioned (meetings, calls, reviews) with date, time, and duration

Rules:
- An action item belongs to the person who AGREES to do the work, not the person who asks for it
- If Speaker A says "Can you do X?" and Speaker B says "Sure" — assignee is Speaker B
- Deadlines: use TOMORROW, THIS_FRIDAY, NEXT_MONDAY, or YYYY-MM-DD format
- Calendar events: only include if a specific date or day is mentioned

Output ONLY valid JSON:
{{"summary": "...", "action_items": [{{"description": "...", "assignee": "Speaker X", "deadline": "DATE_REFERENCE"}}], "calendar_events": [{{"title": "...", "date": "DATE_REFERENCE", "time": "HH:MM", "duration_minutes": 30}}]}}

No markdown, no code fences. Start directly with {{.

Transcript:
{transcript}""",
    },
    "karaka_v1": {
        "system": "You are a structural linguist extracting action items using the Pāṇinian Kāraka framework. Every action must have an Agent (kartā), Object (karma), and Locus (adhikaraṇa — time/deadline).",
        "user": """Analyze this call transcript using the Pāṇinian Kāraka system.

For every action item, identify these mandatory roles:
- Kartā (Agent): Who performs the action? (the DOER, not the requester)
- Karma (Object): What specific goal or deliverable?
- Adhikaraṇa (Locus): WHEN or WHERE does this occur? (deadline, date, or location — REQUIRED for every action)
- Karaṇa (Instrument): What tool or method? (optional, e.g. "email", "Slack", "Jira")

CRITICAL RULES:
- Every action MUST have an adhikaraṇa (time reference). If none is explicitly stated, infer the most likely deadline from context.
- Kartā is the person who AGREES to do the work, not the person who asks for it.
- If Speaker A says "Can you do X by Friday?" and Speaker B says "Sure" — kartā is Speaker B, adhikaraṇa is THIS_FRIDAY.

Output ONLY valid JSON with this exact structure:
{{"summary": "...", "action_items": [{{"description": "...", "assignee": "Speaker X", "deadline": "DATE_REFERENCE"}}], "calendar_events": [{{"title": "...", "date": "DATE_REFERENCE", "time": "HH:MM or null", "duration_minutes": 30 or null}}]}}

DEADLINE RULES:
- Always provide a deadline. Use TOMORROW, THIS_FRIDAY, NEXT_MONDAY, IN_3_DAYS, or YYYY-MM-DD format.
- If a meeting or event date is mentioned that relates to the action, use that date.
- Only use null as absolute last resort — first try to infer from context.

No markdown, no code fences. Start directly with {{.

Transcript:
{transcript}""",
    },
    "natural-dates": {
        "system": "You analyze call transcripts. Output ONLY raw JSON. No markdown, no code fences.",
        "user": """Extract the following from this transcript as JSON:
- summary: 2-3 sentences
- action_items: list of objects with description, assignee, and deadline (use actual dates in YYYY-MM-DD format based on today being 2026-05-08)
- calendar_events: list of objects with title, date (YYYY-MM-DD), time (HH:MM), and duration_minutes

Output ONLY valid JSON with this exact structure:
{{"summary": "...", "action_items": [{{"description": "...", "assignee": "Speaker X", "deadline": "2026-05-09"}}], "calendar_events": [{{"title": "...", "date": "2026-05-11", "time": "14:00", "duration_minutes": 60}}]}}

Transcript:
{transcript}""",
    },
}


def call_llm(transcript: str, prompt_key: str) -> tuple[str, dict]:
    prompt_config = PROMPTS[prompt_key]
    user_prompt = prompt_config["user"].format(transcript=transcript)

    payload = {
        "model": LLAMA_CPP_MODEL,
        "messages": [
            {"role": "system", "content": prompt_config["system"]},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.1,
        "max_tokens": 512,
    }
    resp = httpx.post(f"{LLAMA_CPP_HOST}/v1/chat/completions", json=payload, timeout=120.0)
    resp.raise_for_status()
    data = resp.json()
    content = data["choices"][0]["message"]["content"].strip()
    timings = data.get("timings", {})
    return content, timings


def parse_json(raw: str) -> dict | None:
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


def run_eval(prompt_key: str = "baseline", dataset_path: str | None = None) -> list[dict]:
    entries = load_dataset(dataset_path)
    print(f"Running eval with prompt='{prompt_key}', {len(entries)} entries")
    scores = []
    all_timings = []
    header = f"  {'Entry':<12} {'Status':>10} {'Wall':>7} {'Chars':>6} {'pTok':>6} {'gTok':>6} {'pSpd':>7} {'gSpd':>7}"
    print(header)
    print("  " + "-" * len(header.strip()))
    for entry in entries:
        print(f"  {entry.id:<12}", end="", flush=True)
        start = time.time()
        try:
            raw, timings = call_llm(entry.transcript, prompt_key)
            elapsed = time.time() - start
            parsed = parse_json(raw)
            score = EvalScore(entry, raw, parsed)
            scores.append(score)
            all_timings.append(timings)
            status = "OK" if parsed else "PARSE_FAIL"
            p_n = timings.get("prompt_n", 0)
            g_n = timings.get("predicted_n", 0)
            p_ps = timings.get("prompt_per_second", 0)
            g_ps = timings.get("predicted_per_second", 0)
            print(f"{status:>10} {elapsed:>6.1f}s {len(raw):>6} {p_n:>6} {g_n:>6} {p_ps:>6.1f}t {g_ps:>6.1f}t")
        except Exception as e:
            elapsed = time.time() - start
            score = EvalScore(entry, str(e), None)
            scores.append(score)
            all_timings.append({})
            print(f"{'ERROR':>10} {elapsed:>6.1f}s")

    # Aggregate timings
    timing_summary = {}
    if all_timings:
        valid = [t for t in all_timings if t]
        if valid:
            for key in ["prompt_n", "predicted_n", "prompt_ms", "predicted_ms"]:
                vals = [t.get(key, 0) for t in valid]
                timing_summary[f"avg_{key}"] = round(sum(vals) / len(vals), 1)
                timing_summary[f"total_{key}"] = sum(vals)
            p_spd = [t.get("prompt_per_second", 0) for t in valid if t.get("prompt_per_second")]
            g_spd = [t.get("predicted_per_second", 0) for t in valid if t.get("predicted_per_second")]
            if p_spd:
                timing_summary["avg_prompt_speed"] = round(sum(p_spd) / len(p_spd), 1)
            if g_spd:
                timing_summary["avg_gen_speed"] = round(sum(g_spd) / len(g_spd), 1)

    results = aggregate(scores)
    results["prompt"] = prompt_key
    results["timing"] = timing_summary
    results["entries"] = [
        {
            "id": s.entry_id,
            "parse_success": s.parse_success,
            "summary_score": round(s.summary, 3),
            "action_precision": round(s.action_precision, 3),
            "action_recall": round(s.action_recall, 3),
            "raw_output": s.raw_output,
            "timing": all_timings[i] if i < len(all_timings) else {},
            "actions": [
                {
                    "expected_desc": a.expected.description,
                    "desc_match": round(a.description_match, 3),
                    "assignee_ok": a.assignee_match,
                    "deadline_ok": a.deadline_match,
                    "predicted": a.predicted,
                }
                for a in s.actions
            ],
        }
        for i, s in enumerate(scores)
    ]
    return results


def main():
    import argparse
    parser = argparse.ArgumentParser(description="CTAE eval harness")
    parser.add_argument("--prompt", choices=list(PROMPTS.keys()), default="baseline")
    parser.add_argument("--dataset", type=str, default=None)
    parser.add_argument("--output", type=str, default=None)
    args = parser.parse_args()

    results = run_eval(args.prompt, args.dataset)

    if args.output:
        path = Path(args.output)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(args.output, "w") as f:
            json.dump(results, f, indent=2)
        print(f"\nResults saved to {args.output}")

    print(f"\n=== SUMMARY (prompt={results['prompt']}) ===")
    for key in ["parse_success_rate", "summary_similarity", "action_f1", "action_precision", "action_recall", "action_description_match", "assignee_accuracy", "deadline_accuracy"]:
        print(f"  {key}: {results.get(key, 'N/A')}")
    print(f"  entries: {results.get('num_entries', 0)}")
    t = results.get("timing", {})
    if t:
        print(f"  --- timing ---")
        print(f"  avg_prompt_tokens:   {t.get('avg_prompt_n', 'N/A')}")
        print(f"  avg_gen_tokens:      {t.get('avg_predicted_n', 'N/A')}")
        print(f"  avg_prompt_speed:    {t.get('avg_prompt_speed', 'N/A')} t/s")
        print(f"  avg_gen_speed:       {t.get('avg_gen_speed', 'N/A')} t/s")
        print(f"  avg_prompt_time:     {t.get('avg_prompt_ms', 'N/A')} ms")
        print(f"  avg_gen_time:        {t.get('avg_predicted_ms', 'N/A')} ms")

    return results


if __name__ == "__main__":
    main()
