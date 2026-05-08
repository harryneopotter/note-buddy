def run_validate(job_id: str, ctx: dict) -> dict:
    actions = ctx["normalize"]["action_items"]
    events = ctx["normalize"]["calendar_events"]
    flags = []
    total_confidence = 1.0

    for a in actions:
        desc = a.get("description", "")
        assignee = a.get("assignee", "")
        deadline = a.get("deadline", "")

        if not desc or len(desc) < 5:
            flags.append(f"action description too short: '{desc}'")
            total_confidence *= 0.7
        if not assignee:
            flags.append(f"action missing assignee")
            total_confidence *= 0.8
        if deadline and not _is_valid_date(deadline):
            flags.append(f"deadline '{deadline}' is not a valid date")
            total_confidence *= 0.6

    for e in events:
        title = e.get("title", "")
        date = e.get("date", "")
        if not title:
            flags.append("event has no title")
            total_confidence *= 0.5
        if date and not _is_valid_date(date):
            flags.append(f"event date '{date}' is not valid")
            total_confidence *= 0.7

    return {
        "action_items": actions,
        "calendar_events": events,
        "validation_flags": flags,
        "confidence": round(total_confidence, 3),
    }


def _is_valid_date(d: str) -> bool:
    import re
    return bool(re.match(r"^\d{4}-\d{2}-\d{2}$", d))
