"""Eval dataset: ground-truth entries for pipeline scoring.

Each entry has a transcript snippet and the expected structured output
(summary, action_items, calendar_events) that the pipeline should produce.
"""

import json
from pathlib import Path
from typing import Optional

from pydantic import BaseModel


class ExpectedAction(BaseModel):
    description: str
    assignee: str
    deadline: Optional[str] = None


class ExpectedEvent(BaseModel):
    title: str
    date: Optional[str] = None
    time: Optional[str] = None
    duration_minutes: Optional[int] = None


class EvalEntry(BaseModel):
    id: str
    transcript: str
    expected_summary: str
    expected_actions: list[ExpectedAction] = []
    expected_events: list[ExpectedEvent] = []


# Baseline eval dataset: 5 real-call scenarios
BASELINE_DATASET: list[EvalEntry] = [
    EvalEntry(
        id="eval-001",
        transcript="""[Speaker A]: Hey, can you send me the Q3 report by Friday?
[Speaker B]: Sure, I will email it by Thursday.""",
        expected_summary="Speaker A requested the Q3 report and Speaker B agreed to send it.",
        expected_actions=[
            ExpectedAction(
                description="Send Q3 report",
                assignee="Speaker B",
                deadline="THIS_THURSDAY",
            ),
        ],
        expected_events=[],
    ),
    EvalEntry(
        id="eval-002",
        transcript="""[Speaker A]: We need to ship the login page by this Friday.
[Speaker B]: Got it. I'll also schedule the sprint review for next Monday at 2pm, 60 minutes.
[Speaker A]: Great. And can you email the design specs to the team by tomorrow?
[Speaker B]: Sure, I'll send them out.""",
        expected_summary="The team discussed shipping the login page, scheduling a sprint review, and distributing design specs.",
        expected_actions=[
            ExpectedAction(
                description="Ship the login page",
                assignee="Speaker B",
                deadline="THIS_FRIDAY",
            ),
            ExpectedAction(
                description="Email the design specs to the team",
                assignee="Speaker B",
                deadline="TOMORROW",
            ),
        ],
        expected_events=[
            ExpectedEvent(
                title="Sprint Review",
                date="NEXT_MONDAY",
                time="14:00",
                duration_minutes=60,
            ),
        ],
    ),
    EvalEntry(
        id="eval-003",
        transcript="""[Speaker A]: The client wants the new pricing page done by next Wednesday.
[Speaker B]: I can work on it, but I'll need the asset files from the design team.
[Speaker A]: I'll ask them to send the assets by tomorrow.
[Speaker B]: Perfect. Once I have those, I can finish the page by the deadline.""",
        expected_summary="A discussion about designing a pricing page for a client with a deadline and a dependency on design assets.",
        expected_actions=[
            ExpectedAction(
                description="Request assets from the design team",
                assignee="Speaker A",
                deadline="TOMORROW",
            ),
            ExpectedAction(
                description="Build the pricing page",
                assignee="Speaker B",
                deadline="NEXT_WEDNESDAY",
            ),
        ],
        expected_events=[],
    ),
    EvalEntry(
        id="eval-004",
        transcript="""[Speaker A]: The deployment is scheduled for this Friday at 10am.
[Speaker B]: I have a conflict at that time. Can we move it to Monday?
[Speaker A]: Monday at 10am works. Let me update the calendar invite.
[Speaker B]: Thanks. And I need to finalize the release notes by Thursday.
[Speaker A]: Good idea. Get those done and I'll review them.""",
        expected_summary="A discussion about rescheduling a deployment and finalizing release notes.",
        expected_actions=[
            ExpectedAction(
                description="Update the calendar invite",
                assignee="Speaker A",
                deadline="THIS_FRIDAY",
            ),
            ExpectedAction(
                description="Finalize the release notes",
                assignee="Speaker B",
                deadline="THIS_THURSDAY",
            ),
        ],
        expected_events=[
            ExpectedEvent(
                title="Deployment",
                date="NEXT_MONDAY",
                time="10:00",
                duration_minutes=30,
            ),
        ],
    ),
    EvalEntry(
        id="eval-005",
        transcript="""[Speaker A]: All right, let's wrap up. Action items from this call:
[Speaker A]: I will draft the partnership agreement by tomorrow.
[Speaker B]: And I will review the Q2 numbers and present them at the all-hands on Friday.
[Speaker A]: Perfect. Also, let's set a follow-up meeting for two weeks from today, same time.
[Speaker B]: I'll send the invite.""",
        expected_summary="The team wrapped up the call with action items including a partnership agreement, Q2 review, and a follow-up meeting.",
        expected_actions=[
            ExpectedAction(
                description="Draft the partnership agreement",
                assignee="Speaker A",
                deadline="TOMORROW",
            ),
            ExpectedAction(
                description="Review Q2 numbers and present at all-hands",
                assignee="Speaker B",
                deadline="THIS_FRIDAY",
            ),
            ExpectedAction(
                description="Send follow-up meeting invite",
                assignee="Speaker B",
                deadline="IN_14_DAYS",
            ),
        ],
        expected_events=[
            ExpectedEvent(
                title="Follow-up meeting",
                date="IN_14_DAYS",
            ),
        ],
    ),
]


def load_dataset(path: Optional[str] = None) -> list[EvalEntry]:
    """Load eval dataset from JSON file, or return baseline dataset."""
    if path and Path(path).exists():
        with open(path) as f:
            raw = json.load(f)
        return [EvalEntry(**entry) for entry in raw]
    return BASELINE_DATASET


def save_dataset(entries: list[EvalEntry], path: str) -> None:
    with open(path, "w") as f:
        json.dump([entry.model_dump() for entry in entries], f, indent=2)
