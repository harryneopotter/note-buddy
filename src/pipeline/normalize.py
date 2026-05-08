import re
from datetime import datetime, timedelta

DAY_MAP = {
    "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
    "friday": 4, "saturday": 5, "sunday": 6,
}


def _resolve_date(ref: str) -> str | None:
    if not ref or ref.upper() == "NULL" or ref.upper() == "NONE":
        return None
    ref = ref.strip().upper()
    if re.match(r"^\d{4}-\d{2}-\d{2}$", ref):
        return ref
    now = datetime.now()
    expr = ref.lower()
    if expr == "today":
        return now.strftime("%Y-%m-%d")
    if expr == "tomorrow":
        return (now + timedelta(days=1)).strftime("%Y-%m-%d")
    m = re.match(r"in_?(\d+)_?(days|weeks)?", expr)
    if m:
        n = int(m.group(1))
        unit = m.group(2) or "days"
        delta = timedelta(weeks=n) if "week" in unit else timedelta(days=n)
        return (now + delta).strftime("%Y-%m-%d")
    for day_name, idx in DAY_MAP.items():
        if expr in (f"this_{day_name}", day_name, f"next_{day_name}"):
            is_next = expr.startswith("next_")
            days_ahead = idx - now.weekday()
            if days_ahead <= 0:
                days_ahead += 7
            if is_next:
                days_ahead += 7
            return (now + timedelta(days=days_ahead)).strftime("%Y-%m-%d")
    return ref


def run_normalize(job_id: str, ctx: dict) -> dict:
    actions = ctx["actions"]["action_items"]
    events = ctx["actions"]["calendar_events"]
    log = []

    for a in actions:
        if a.get("deadline"):
            resolved = _resolve_date(a["deadline"])
            if resolved:
                log.append(f"deadline '{a['deadline']}' -> '{resolved}'")
                a["deadline"] = resolved
            else:
                log.append(f"deadline '{a['deadline']}' could not be resolved")
        if a.get("assignee", "").upper() == "PRIMARY_USER":
            a["assignee"] = ctx.get("primary_user", "PRIMARY_USER")
            log.append(f"assignee normalized to PRIMARY_USER")

    for e in events:
        if e.get("date"):
            resolved = _resolve_date(e["date"])
            if resolved:
                log.append(f"event date '{e['date']}' -> '{resolved}'")
                e["date"] = resolved
        if e.get("time") in (None, "", "null"):
            e["time"] = "00:00"
            log.append(f"event time defaulted to 00:00")
        if e.get("duration_minutes") in (None, "", "null"):
            e["duration_minutes"] = 30
            log.append(f"event duration defaulted to 30min")

    return {
        "action_items": actions,
        "calendar_events": events,
        "normalization_log": log,
    }
