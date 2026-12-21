"""Shared pytest fixtures for the Corporate Event Management API tests.

Every test gets a fresh in-memory SQLite database, so tests never touch the real PostgreSQL data
and never affect each other.
"""

import pytest  # test framework; provides the @pytest.fixture decorator
from fastapi.testclient import TestClient  # sends requests to the app without running a server
from sqlalchemy import create_engine  # creates the temporary test database engine
from sqlalchemy.orm import sessionmaker  # factory for test database sessions
from sqlalchemy.pool import StaticPool  # keeps one shared connection so the in-memory database survives

from db import Base, get_db  # Base knows all tables; get_db is the dependency we replace in tests
from main import app  # the FastAPI application under test


@pytest.fixture()
def client():
    """Provide a test client wired to a fresh, empty in-memory database.

    Input: none (pytest injects it into tests that list "client" as a parameter).
    Output: a TestClient whose requests use the temporary database.
    Why: isolates every test from the real database and from other tests.
    """
    # temporary in-memory database
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    # session factory for the test database
    testing_session_local = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)  # create every table in the temporary database

    def override_get_db():
        """Give each request a session on the test database instead of PostgreSQL."""
        db = testing_session_local()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db  # replace the real database session with the test one
    with TestClient(app) as test_client:
        yield test_client  # the test runs here
    app.dependency_overrides.clear()  # restore the app to its normal state
    Base.metadata.drop_all(bind=engine)  # discard all test data


@pytest.fixture()
def auth_headers(client):
    """Register a user, log in, and return the Authorization header for protected routes.

    Input: the client fixture.
    Output: a dictionary such as {"Authorization": "Bearer <token>"}.
    Why: event create, update and delete require a valid token.
    """
    client.post("/auth/register", json={"username": "tester", "password": "secret123"})  # create the test user
    # login uses form data, not JSON
    response = client.post("/auth/login", data={"username": "tester", "password": "secret123"})
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
