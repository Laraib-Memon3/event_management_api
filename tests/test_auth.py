"""Tests for the authentication endpoints of the Corporate Event Management API."""

USER = {"username": "ayesha", "password": "secret123"}  # a valid user reused by the tests


def test_register_success_does_not_return_password(client):
    """Registering returns 201 with the id and username, and never any password data."""
    response = client.post("/auth/register", json=USER)
    assert response.status_code == 201
    body = response.json()
    assert body["username"] == "ayesha"
    assert "password" not in body
    assert "hashed_password" not in body


def test_register_duplicate_username_returns_409(client):
    """A username that already exists is rejected with 409."""
    client.post("/auth/register", json=USER)
    response = client.post("/auth/register", json=USER)
    assert response.status_code == 409


def test_register_invalid_data_returns_422(client):
    """A too-short username or password is rejected with 422."""
    assert client.post("/auth/register", json={"username": "ab", "password": "secret123"}).status_code == 422
    assert client.post("/auth/register", json={"username": "ayesha", "password": "123"}).status_code == 422


def test_login_success_returns_token(client):
    """Correct credentials return 200 with a bearer access token."""
    client.post("/auth/register", json=USER)
    response = client.post("/auth/login", data=USER)  # login uses form data, not JSON
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]  # a non-empty string


def test_login_wrong_password_returns_401(client):
    """A wrong password is rejected with 401."""
    client.post("/auth/register", json=USER)
    response = client.post("/auth/login", data={"username": "ayesha", "password": "wrong-password"})
    assert response.status_code == 401


def test_login_unknown_user_returns_401_with_same_message(client):
    """An unknown username gets the same 401 message as a wrong password, so usernames are not revealed."""
    client.post("/auth/register", json=USER)
    wrong_password = client.post("/auth/login", data={"username": "ayesha", "password": "wrong-password"})
    unknown_user = client.post("/auth/login", data={"username": "nobody", "password": "secret123"})
    assert unknown_user.status_code == 401
    assert unknown_user.json()["detail"] == wrong_password.json()["detail"]


def test_protected_route_rejects_invalid_token(client):
    """A made-up token is rejected with 401 on a protected route."""
    response = client.delete("/events/1", headers={"Authorization": "Bearer not-a-real-token"})
    assert response.status_code == 401


def test_protected_route_accepts_valid_token(client, auth_headers):
    """A real token passes authentication; the route then answers 404 because the event does not exist."""
    response = client.delete("/events/9999", headers=auth_headers)
    assert response.status_code == 404  # 404 (not 401) proves authentication succeeded
