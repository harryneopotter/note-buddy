import json
import re
from datetime import datetime, timedelta
from string import Template
import ollama
from src.config import OLLAMA_HOST, OLLAMA_MODEL
from src.models.schemas import TranscriptResponse, AnalysisResponse, ActionItem, CalendarEvent
from src.services.errors import AnalysisError


DAY_MAP = {
    "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
    "friday": 4, "saturday": 5, "sunday": 6,
}


def resolve_relative_date(relative_expr: str, now: datetime | None = None) -> str | None:
    """
    Deterministic conversion of relative date expressions to YYYY-MM-DD.

    Examples:
        "tomorrow"       -> "2026-05-07"
        "Friday"        -> "2026-05-08" (next coming Friday)
        "next Wednesday" -> "2026-05-13"
        "this Friday"   -> "2026-05-08"
        "in 3 days"     -> "2026-05-09"
    """
    if not relative_expr or relative_expr.lower() == "null":
        return None

    if now is None:
        now = datetime.now()

    expr = relative_expr.strip().lower()

    # Absolute date already (YYYY-MM-DD)
    if re.match(r"^\d{4}-\d{2}-\d{2}$", expr):
        return expr

    today_weekday = now.weekday()  # Monday=0, Sunday=6
    today_str = now.strftime("%Y-%m-%d")

    # "today"
    if expr == "today":
        return today_str

    # "tomorrow"
    if expr == "tomorrow":
        return (now + timedelta(days=1)).strftime("%Y-%m-%d")

    # "in X days/weeks"
    match = re.match(r"in (\d+) days?", expr)
    if match:
        days = int(match.group(1))
        return (now + timedelta(days=days)).strftime("%Y-%m-%d")

    match = re.match(r"in (\d+) weeks?", expr)
    if match:
        weeks = int(match.group(1))
        return (now + timedelta(weeks=weeks)).strftime("%Y-%m-%d")

    # IN_X_DAYS / IN_X_WEEKS (handles THIS_FRIDAY, NEXT_MONDAY, etc.)
    match = re.match(r"in_(\d+)_days?", expr)
    if match:
        return (now + timedelta(days=int(match.group(1)))).strftime("%Y-%m-%d")

    match = re.match(r"in_(\d+)_weeks?", expr)
    if match:
        return (now + timedelta(weeks=int(match.group(1)))).strftime("%Y-%m-%d")

    # THIS_DAYNAME, NEXT_DAYNAME, or bare DAYNAME (with underscore)
    # Extract day name - check for _ prefixed day names first
    day_name = None
    is_next = False

    for d in DAY_MAP:
        if f"this_{d}" == expr:
            day_name = d
            is_next = False
            break
        if f"next_{d}" == expr:
            day_name = d
            is_next = True
            break
        if expr == d:  # bare day name
            day_name = d
            break

    if day_name:
        target_weekday = DAY_MAP[day_name]
        if is_next:
            # NEXT_MONDAY = the Monday of next week
            days_ahead = target_weekday - today_weekday
            if days_ahead <= 0:
                days_ahead += 7
            days_ahead += 7  # add 7 for "next"
        else:
            # THIS_MONDAY or bare MONDAY = the coming occurrence
            days_ahead = target_weekday - today_weekday
            if days_ahead <= 0:
                days_ahead += 7
        return (now + timedelta(days=days_ahead)).strftime("%Y-%m-%d")

    return None


def _get_date_context() -> str:
    """Generate date context instructing LLM to NOT compute dates."""
    now = datetime.now()
    date_str = now.strftime("%Y-%m-%d")
    day_str = now.strftime("%A")
    return (
        f"Today's date is {date_str} ({day_str}).\n\n"
        "IMPORTANT: Do NOT compute dates yourself. Use these placeholders:\n"
        "  - For 'today': use the literal string 'TODAY'\n"
        "  - For 'tomorrow': use 'TOMORROW'\n"
        "  - For 'Friday/Monday/etc': use 'THIS_FRIDAY', 'NEXT_MONDAY', etc.\n"
        "  - For 'in X days': use 'IN_3_DAYS' format\n"
        "  - For absolute dates (YYYY-MM-DD): use that exact format\n"
        "  - If no date mentioned: use 'NULL'\n\n"
        "Date reference examples:\n"
        "  - 'by Friday' → deadline: 'THIS_FRIDAY'\n"
        "  - 'next Wednesday' → deadline: 'NEXT_WEDNESDAY'\n"
        "  - 'by tomorrow' → deadline: 'TOMORROW'\n"
        "  - 'in 2 weeks' → deadline: 'IN_2_WEEKS'\n"
        "  - 'sometime' → deadline: 'NULL'\n"
    )


PROMPT_TEMPLATE = Template('''$date_context

You are analyzing a call transcript. Output ONLY valid JSON with this structure:
{
  "summary": "2-3 sentence summary of the call",
  "action_items": [{"description": "...", "assignee": "Speaker X", "deadline": "DATE_REFERENCE"}],
  "calendar_events": [{"title": "...", "date": "DATE_REFERENCE", "time": "HH:MM or null", "duration_minutes": 30 or null}]
}
DATE_REFERENCE can be: TODAY, TOMORROW, THIS_FRIDAY, NEXT_WEDNESDAY, IN_3_DAYS, YYYY-MM-DD, or NULL.

Transcript:
$transcript

Output ONLY valid JSON. No explanations, no markdown.''')


class AnalysisService:
    def __init__(self):
        self.client = ollama.Client(host=OLLAMA_HOST)
        self.model = OLLAMA_MODEL

    def check_ollama_health(self) -> bool:
        """Check if Ollama server is reachable."""
        try:
            self.client.list()
            return True
        except Exception:
            return False

    def _resolve_date_ref(self, date_ref: str) -> str | None:
        """Convert a date reference string to YYYY-MM-DD."""
        if not date_ref or date_ref.upper() == "NULL":
            return None

        ref = date_ref.strip().upper()

        # Already a date
        if re.match(r"^\d{4}-\d{2}-\d{2}$", ref):
            return ref

        return resolve_relative_date(ref)

    def analyze(self, transcript: TranscriptResponse) -> AnalysisResponse:
        """
        Send transcript to Ollama for structured analysis.
        Returns AnalysisResponse with summary, action_items, calendar_events.
        """
        if not self.check_ollama_health():
            raise AnalysisError("Ollama server is not reachable")

        lines = []
        for seg in transcript.segments:
            lines.append(f"[{seg.speaker}]: {seg.text}")
        transcript_text = "\n".join(lines)

        prompt = PROMPT_TEMPLATE.substitute(
            date_context=_get_date_context(),
            transcript=transcript_text,
        )

        response = self.client.generate(
            model=self.model,
            prompt=prompt,
            options={
                "temperature": 0.2,
                "num_predict": 1024,
            },
        )

        raw = response["response"].strip()

        data = self._try_parse_json(raw)
        if data is None:
            raise AnalysisError(f"Failed to parse LLM response as JSON: {raw[:500]}")

        summary = data.get("summary", "")

        # Resolve date references in action_items
        action_items = []
        for a in data.get("action_items", []):
            deadline_ref = a.get("deadline", "NULL")
            resolved_deadline = self._resolve_date_ref(deadline_ref)
            action_items.append(ActionItem(
                description=a.get("description", ""),
                assignee=a.get("assignee", "Unknown"),
                deadline=resolved_deadline,
            ))

        # Resolve date references in calendar_events
        calendar_events = []
        for e in data.get("calendar_events", []):
            date_ref = e.get("date", "NULL")
            resolved_date = self._resolve_date_ref(date_ref)
            calendar_events.append(CalendarEvent(
                title=e.get("title", ""),
                date=resolved_date,
                time=e.get("time", "00:00"),
                duration_minutes=e.get("duration_minutes"),
            ))

        return AnalysisResponse(
            summary=summary,
            action_items=action_items,
            calendar_events=calendar_events,
        )

    def _try_parse_json(self, raw: str) -> dict | None:
        """Try multiple strategies to extract valid JSON from LLM response."""
        # Strategy 1: already valid JSON
        try:
            return json.loads(raw.strip())
        except json.JSONDecodeError:
            pass

        # Strategy 2: extract from ```json ... ``` or ``` ... ```
        for marker in ["```json", "```"]:
            if marker in raw:
                try:
                    chunk = raw.split(marker)[1].split("```")[0]
                    return json.loads(chunk.strip())
                except (json.JSONDecodeError, IndexError):
                    pass

        # Strategy 3: find first {...} block
        try:
            start = raw.index("{")
            end = raw.rindex("}") + 1
            return json.loads(raw[start:end])
        except (ValueError, json.JSONDecodeError):
            pass

        return None
