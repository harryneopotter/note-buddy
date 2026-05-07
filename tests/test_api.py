import pytest

def test_health_endpoint(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

def test_status_unknown_job(client):
    response = client.get("/api/v1/status/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404

def test_result_unknown_job(client):
    response = client.get("/api/v1/result/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404

def test_integrate_todoist_mock(client):
    response = client.post(
        "/api/v1/integrate/todoist",
        json={"action_items": [{"description": "Test task", "assignee": "Speaker A", "deadline": "2025-01-15"}]},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True

def test_integrate_calendar_mock(client):
    response = client.post(
        "/api/v1/integrate/calendar",
        json={"events": [{"title": "Test Event", "date": "2025-01-20", "time": "14:00", "duration_minutes": 60}]},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
