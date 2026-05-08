from enum import Enum
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class JobStatus(str, Enum):
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class ActionType(str, Enum):
    EMAIL = "email"
    TASK = "task"
    CALENDAR = "calendar"
    FOLLOW_UP_REMINDER = "follow_up_reminder"


class ActionStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    DENIED = "denied"
    ALWAYS_APPROVED = "always_approved"
    ALWAYS_DENIED = "always_denied"
    EXECUTED = "executed"


class DecisionType(str, Enum):
    APPROVED = "approved"
    DENIED = "denied"
    ALWAYS_APPROVED = "always_approved"
    ALWAYS_DENIED = "always_denied"


class JobCreate(BaseModel):
    audio_filename: str
    original_format: str


class JobResponse(BaseModel):
    id: str
    status: JobStatus
    created_at: str
    audio_path: Optional[str] = None
    error_message: Optional[str] = None


class TranscriptSegment(BaseModel):
    start: float
    end: float
    text: str
    speaker: str


class TranscriptResponse(BaseModel):
    segments: list[TranscriptSegment]
    full_text: dict[str, str]  # speaker -> concatenated text


class ActionItem(BaseModel):
    description: str
    assignee: str
    deadline: Optional[str] = None  # YYYY-MM-DD


class CalendarEvent(BaseModel):
    title: str
    date: str  # YYYY-MM-DD
    time: str  # HH:MM
    duration_minutes: Optional[int] = None


# ---- Action Review Schemas ----

class ExtractedAction(BaseModel):
    """Action as extracted from LLM and stored in DB."""
    id: str
    job_id: str
    type: ActionType
    description: str
    assignee: str
    recipient: Optional[str] = None
    subject: Optional[str] = None
    body: Optional[str] = None
    deadline: Optional[str] = None
    reminder_date: Optional[str] = None
    status: ActionStatus
    inferred_from: Optional[str] = None
    created_at: str
    decided_at: Optional[str] = None
    decided_by: Optional[str] = None


class DecisionRequest(BaseModel):
    decision: Optional[DecisionType] = None
    job_id: str


class DecisionLogEntry(BaseModel):
    id: str
    action_id: str
    job_id: str
    decision: DecisionType
    rule_created: bool
    rule_pattern: Optional[str] = None
    timestamp: str


class RuleEntry(BaseModel):
    id: str
    pattern: str
    action_type: Optional[ActionType] = None
    assignee: Optional[str] = None
    decision: DecisionType
    hit_count: int
    created_at: str


class JobActionsResponse(BaseModel):
    job_id: str
    actions: list[ExtractedAction]


class ActionsExecutorResponse(BaseModel):
    success: bool
    message: str
    mock: bool = True
    external_ids: Optional[list[str]] = None


class AnalysisResponse(BaseModel):
    summary: str
    action_items: list[ActionItem]
    calendar_events: list[CalendarEvent]


class JobResultResponse(BaseModel):
    job: JobResponse
    transcript: TranscriptResponse
    analysis: AnalysisResponse


class StatusResponse(BaseModel):
    job_id: str
    status: JobStatus
    progress: Optional[int] = None
    queue_position: Optional[int] = None
    error: Optional[str] = None


class UploadResponse(BaseModel):
    job_id: str
    message: str


class TodoistRequest(BaseModel):
    action_items: list[ActionItem]


class CalendarRequest(BaseModel):
    events: list[CalendarEvent]


class IntegrationResponse(BaseModel):
    success: bool
    message: str
    external_ids: Optional[list[str]] = None


# ---- Pipeline Stage Schemas ----

class StageStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    SKIPPED = "skipped"


class StageRun(BaseModel):
    id: str
    job_id: str
    stage_name: str
    status: StageStatus
    model_version: Optional[str] = None
    prompt_id: Optional[str] = None
    prompt_content: Optional[str] = None
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    duration_ms: Optional[int] = None
    output_hash: Optional[str] = None
    error_message: Optional[str] = None


class Participant(BaseModel):
    id: str
    job_id: str
    speaker_label: str
    resolved_name: Optional[str] = None
    confidence: Optional[float] = None
    method: Optional[str] = None  # "diarization_only", "llm_inferred", "hybrid"


class StageIngestOutput(BaseModel):
    audio_path: str
    duration_sec: float
    format: str
    size_mb: float
    rms: float


class StageAsrOutput(BaseModel):
    segments: list[TranscriptSegment]
    language: str
    model_used: str


class StageSpeakerOutput(BaseModel):
    segments: list[TranscriptSegment]
    full_text: dict[str, str]


class StageInsightOutput(BaseModel):
    summary: str


class StageActionOutput(BaseModel):
    action_items: list[ActionItem]
    calendar_events: list[CalendarEvent]
    raw_llm_output: str


class StageNormalizedOutput(BaseModel):
    action_items: list[ActionItem]
    calendar_events: list[CalendarEvent]
    normalization_log: list[str]


class StageValidatedOutput(BaseModel):
    action_items: list[ActionItem]
    calendar_events: list[CalendarEvent]
    validation_flags: list[str]
    confidence: float