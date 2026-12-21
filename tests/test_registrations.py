"""Tests for the registration endpoints and business rules of the Corporate Event Management API."""

import pytest  # provides the @pytest.fixture decorator


@pytest.fixture()
def event_id(client, auth_headers):
    """Create an event with a capacity of 2 and return its id.

    Input: the client and auth_headers fixtures.
    Output: the id of the new event.
    Why: every registration test needs an existing event; capacity 2 keeps the capacity test short.
    """
    event = {
        "title": "Python Workshop",
        "description": "Hands-on introduction to Python.",
        "date": "2026-11-20",
        "location": "Conference Room A",
        "max_capacity": 2,
    }
    return client.post("/events", json=event, headers=auth_headers).json()["id"]


def register(client, event_id, name="Ayesha Khan", email="ayesha@acme.com"):
    """Register an attendee for an event through the API and return the response.

    Input: client, event_id, and optional attendee name and email.
    Output: the HTTP response of POST /events/{id}/registrations.
    Why: avoids repeating the same request in every test.
    """
    return client.post(f"/events/{event_id}/registrations", json={"attendee_name": name, "attendee_email": email})


def test_register_success(client, event_id):
    """Registering for an existing event returns 201 with the saved registration."""
    response = register(client, event_id)
    assert response.status_code == 201
    body = response.json()
    assert body["event_id"] == event_id
    assert body["attendee_email"] == "ayesha@acme.com"


def test_duplicate_registration_returns_409(client, event_id):
    """The same employee cannot register twice for the same event."""
    register(client, event_id)
    response = register(client, event_id)
    assert response.status_code == 409


def test_duplicate_registration_ignores_email_case(client, event_id):
    """The duplicate check treats upper and lower case emails as the same employee."""
    register(client, event_id, email="ayesha@acme.com")
    response = register(client, event_id, email="AYESHA@acme.com")
    assert response.status_code == 409


def test_registration_beyond_capacity_returns_409(client, event_id):
    """An event with capacity 2 rejects the third registration."""
    assert register(client, event_id, email="one@acme.com").status_code == 201
    assert register(client, event_id, email="two@acme.com").status_code == 201
    response = register(client, event_id, email="three@acme.com")
    assert response.status_code == 409


def test_register_for_missing_event_returns_404(client):
    """Registering for an event that does not exist returns 404."""
    response = register(client, 9999)
    assert response.status_code == 404


def test_register_with_invalid_email_returns_422(client, event_id):
    """A malformed email address is rejected with 422."""
    response = register(client, event_id, email="not-an-email")
    assert response.status_code == 422


def test_register_with_missing_name_returns_422(client, event_id):
    """A request without the required attendee name is rejected with 422."""
    response = client.post(f"/events/{event_id}/registrations", json={"attendee_email": "ayesha@acme.com"})
    assert response.status_code == 422


def test_list_registrations_success(client, event_id):
    """All registrations for an event are returned."""
    register(client, event_id, email="one@acme.com")
    register(client, event_id, email="two@acme.com")
    response = client.get(f"/events/{event_id}/registrations")
    assert response.status_code == 200
    assert len(response.json()) == 2


def test_list_registrations_for_missing_event_returns_404(client):
    """Listing registrations of an event that does not exist returns 404."""
    response = client.get("/events/9999/registrations")
    assert response.status_code == 404


def test_cancel_registration_success(client, event_id):
    """Cancelling a registration returns 204 and removes it from the event's list."""
    registration_id = register(client, event_id).json()["id"]
    response = client.delete(f"/registrations/{registration_id}")
    assert response.status_code == 204
    assert client.get(f"/events/{event_id}/registrations").json() == []


def test_cancel_missing_registration_returns_404(client):
    """Cancelling a registration that does not exist returns 404."""
    response = client.delete("/registrations/9999")
    assert response.status_code == 404


def test_cancelling_frees_a_spot(client, event_id):
    """After a registration is cancelled, a new employee can take the freed spot."""
    first_id = register(client, event_id, email="one@acme.com").json()["id"]
    register(client, event_id, email="two@acme.com")
    assert register(client, event_id, email="three@acme.com").status_code == 409  # event is full
    client.delete(f"/registrations/{first_id}")
    assert register(client, event_id, email="three@acme.com").status_code == 201  # spot is free again


def test_deleting_event_removes_its_registrations(client, event_id, auth_headers):
    """Deleting an event also deletes its registrations, so the event's list is no longer reachable."""
    register(client, event_id)
    assert client.delete(f"/events/{event_id}", headers=auth_headers).status_code == 204
    assert client.get(f"/events/{event_id}/registrations").status_code == 404
