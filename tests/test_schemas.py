import pytest
from src.models.schemas import JobStatus, AnalysisResponse, ActionItem, TranscriptResponse, TranscriptSegment

def test_job_status_enum():
    assert JobStatus.QUEUED.value == "queued"
    assert JobStatus.PROCESSING.value == "processing"
    assert JobStatus.COMPLETED.value == "completed"
    assert JobStatus.FAILED.value == "failed"

def test_analysis_response_model():
    resp = AnalysisResponse(
        summary="Test summary",
        action_items=[ActionItem(description="Do X", assignee="Speaker A", deadline="2025-01-15")],
        calendar_events=[],
    )
    data = resp.model_dump()
    assert data["summary"] == "Test summary"
    assert len(data["action_items"]) == 1
    assert data["action_items"][0]["deadline"] == "2025-01-15"

def test_transcript_response_model():
    resp = TranscriptResponse(
        segments=[
            TranscriptSegment(start=0.0, end=2.5, text="Hello world", speaker="Speaker A")
        ],
        full_text={"Speaker A": "Hello world"},
    )
    assert len(resp.segments) == 1
    assert resp.full_text["Speaker A"] == "Hello world"
