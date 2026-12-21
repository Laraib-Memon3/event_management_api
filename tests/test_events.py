"""Tests for the event endpoints of the Corporate Event Management API."""

VALID_EVENT = {
    "title": "Python Workshop",
    "description": "Hands-on introduction to Python.",
    "date": "2026-11-20",
    "location": "Conference Room A",
    "max_capacity": 30,
}  # a valid request body reused by the tests


def test_create_event_success(client, auth_headers):
    """An authenticated user can create an event and receives 201 with the saved data."""
    response = client.post("/events", json=VALID_EVENT, headers=auth_headers)
    assert response.status_code == 201
    body = response.json()
    assert body["id"] > 0  # the database generated an id
    assert body["title"] == "Python Workshop"


def test_create_event_without_token_returns_401(client):
    """Creating an event without a token is rejected with 401."""
    response = client.post("/events", json=VALID_EVENT)
    assert response.status_code == 401