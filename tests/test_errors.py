import pytest
from src.services.errors import (
    AudioValidationError,
    TranscriptionError,
    AnalysisError,
    QueueError,
    StorageError,
    ConfigurationError,
)

def test_audio_validation_error():
    e = AudioValidationError("File too large", status_code=413)
    assert e.message == "File too large"
    assert e.status_code == 413

def test_transcription_error():
    e = TranscriptionError("Model load failed")
    assert e.status_code == 500

def test_analysis_error():
    e = AnalysisError("Invalid JSON")
    assert e.status_code == 500

def test_queue_error():
    e = QueueError("Redis down", status_code=503)
    assert e.status_code == 503

def test_storage_error():
    e = StorageError("Disk full")
    assert e.status_code == 500

def test_configuration_error():
    e = ConfigurationError("Missing HF_TOKEN")
    assert e.status_code == 500