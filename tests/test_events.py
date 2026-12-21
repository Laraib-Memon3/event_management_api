"""Tests for the event endpoints of the Corporate Event Management API."""

import pytest  # used for parametrized tests

VALID_EVENT = {
    "title": "Python Workshop",
    "description": "Hands-on introduction to Python.",
    "date": "2026-11-20",
    "location": "Conference Room A",
    "max_capacity": 30,
}  # a valid request body reused by the tests


def create_event(client, headers, **overrides):
    """Create an event through the API and return the response.

    Input: client, auth headers and optional fields that replace the defaults in VALID_EVENT.
    Output: the HTTP response of POST /events.
    Why: avoids repeating the same request in every test.
    """
    return client.post("/events", json={**VALID_EVENT, **overrides}, headers=headers)


def test_create_event_success(client, auth_headers):
    """An authenticated user can create an event and receives 201 with the saved data."""
    response = create_event(client, auth_headers)
    assert response.status_code == 201
    body = response.json()
    assert body["id"] > 0  # the database generated an id
    assert body["title"] == "Python Workshop"


def test_create_event_without_token_returns_401(client):
    """Creating an event without a token is rejected with 401."""
    response = client.post("/events", json=VALID_EVENT)
    assert response.status_code == 401


@pytest.mark.parametrize(
    "overrides",
    [
        {"title": ""},  # empty title
        {"date": "2026-13-45"},  # impossible date
        {"max_capacity": 0},  # capacity must be greater than zero
        {"location": ""},  # empty location
    ],
)
def test_create_event_invalid_data_returns_422(client, auth_headers, overrides):
    """Invalid event data is rejected with 422."""
    response = create_event(client, auth_headers, **overrides)
    assert response.status_code == 422


def test_create_event_missing_required_field_returns_422(client, auth_headers):
    """A request without the required title is rejected with 422."""
    body = {key: value for key, value in VALID_EVENT.items() if key != "title"}
    response = client.post("/events", json=body, headers=auth_headers)
    assert response.status_code == 422


def test_list_events_is_public(client, auth_headers):
    """Anyone, even without a token, can list events."""
    create_event(client, auth_headers)
    create_event(client, auth_headers, title="Team Lunch")
    response = client.get("/events")  # no auth headers on purpose
    assert response.status_code == 200
    assert len(response.json()) == 2


def test_get_event_success(client, auth_headers):
    """A single event can be retrieved by id."""
    event_id = create_event(client, auth_headers).json()["id"]
    response = client.get(f"/events/{event_id}")
    assert response.status_code == 200
    assert response.json()["title"] == "Python Workshop"


def test_get_event_not_found_returns_404(client):
    """Requesting an event that does not exist returns 404."""
    response = client.get("/events/9999")
    assert response.status_code == 404


def test_update_event_success(client, auth_headers):
    """An authenticated user can update an event; the new values are returned."""
    event_id = create_event(client, auth_headers).json()["id"]
    updated = {**VALID_EVENT, "title": "Advanced Python", "max_capacity": 50}
    response = client.put(f"/events/{event_id}", json=updated, headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["title"] == "Advanced Python"
    assert response.json()["max_capacity"] == 50


def test_update_event_not_found_returns_404(client, auth_headers):
    """Updating an event that does not exist returns 404."""
    response = client.put("/events/9999", json=VALID_EVENT, headers=auth_headers)
    assert response.status_code == 404


def test_update_event_without_token_returns_401(client, auth_headers):
    """Updating an event without a token is rejected with 401."""
    event_id = create_event(client, auth_headers).json()["id"]
    response = client.put(f"/events/{event_id}", json=VALID_EVENT)
    assert response.status_code == 401


def test_delete_event_success(client, auth_headers):
    """An authenticated user can delete an event; it is gone afterwards."""
    event_id = create_event(client, auth_headers).json()["id"]
    response = client.delete(f"/events/{event_id}", headers=auth_headers)
    assert response.status_code == 204
    assert client.get(f"/events/{event_id}").status_code == 404


def test_delete_event_without_token_returns_401(client, auth_headers):
    """Deleting an event without a token is rejected with 401, and the event remains."""
    event_id = create_event(client, auth_headers).json()["id"]
    response = client.delete(f"/events/{event_id}")
    assert response.status_code == 401
    assert client.get(f"/events/{event_id}").status_code == 200


def test_pagination_limits_and_skips_events(client, auth_headers):
    """skip and limit return the requested page of events."""
    for number in range(3):
        create_event(client, auth_headers, title=f"Event {number}")
    assert len(client.get("/events?limit=2").json()) == 2  # first page
    assert len(client.get("/events?skip=2&limit=2").json()) == 1  # only one event left


def test_invalid_pagination_returns_422(client):
    """Pagination values outside the allowed range are rejected with 422."""
    assert client.get("/events?limit=0").status_code == 422
    assert client.get("/events?skip=-1").status_code == 422


def test_filter_events_by_title_is_case_insensitive(client, auth_headers):
    """The title filter matches part of the title, ignoring upper/lower case."""
    create_event(client, auth_headers, title="Python Workshop")
    create_event(client, auth_headers, title="Team Lunch")
    response = client.get("/events?title=python")
    assert response.status_code == 200
    titles = [event["title"] for event in response.json()]
    assert titles == ["Python Workshop"]


def test_filter_events_by_date(client, auth_headers):
    """The date filter returns only events on that exact date."""
    create_event(client, auth_headers, title="November Event", date="2026-11-20")
    create_event(client, auth_headers, title="December Event", date="2026-12-05")
    response = client.get("/events?date=2026-12-05")
    assert response.status_code == 200
    titles = [event["title"] for event in response.json()]
    assert titles == ["December Event"]
