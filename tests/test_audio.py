import pytest
from src.services.audio import validate_audio

def test_validate_audio_rejects_short(setup_test_audio, short_audio_path):
    from src.services.errors import AudioValidationError
    with pytest.raises(AudioValidationError) as exc:
        validate_audio(short_audio_path, "short.wav")
    assert "too short" in str(exc.value.message)

def test_validate_audio_accepts_valid(setup_test_audio, test_audio_path):
    result = validate_audio(test_audio_path, "test.wav")
    assert result["duration"] >= 178
    assert result["duration"] <= 182

def test_validate_audio_rejects_silent(setup_test_audio, silent_audio_path):
    from src.services.errors import AudioValidationError
    with pytest.raises(AudioValidationError) as exc:
        validate_audio(silent_audio_path, "silent.wav")
    assert "silent" in str(exc.value.message).lower()
