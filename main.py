"""API endpoints and application entry point for the Corporate Event Management API.

Routes only receive requests and return responses; all business logic is in services.py.
"""

from fastapi import Depends, FastAPI, Query, status  # app class, dependency injection and HTTP status constants
from sqlalchemy.orm import Session  # type of the database session
from fastapi.security import OAuth2PasswordRequestForm  # reads the username/password login form

import models  # imported so SQLAlchemy knows the tables before they are created
import schemas  # request and response schemas
import services  # business logic and database operations
from db import create_table, get_db  # table creation and per-request database session
import datetime  # provides the date type used for the date filter
from typing import Optional  # marks a parameter as optional

create_table()  # create the tables in PostgreSQL if they do not exist yet

app = FastAPI(
    title="Corporate Event Management API",
    description=(
        "Internal Acme Corp API to create and manage events and register attendees.\n\n"
        "Reading events is public. Creating, updating and deleting events requires a token: "
        "register a user and log in under **Authentication**, then click **Authorize** at the top right."
    ),
    version="1.0.0",
    openapi_tags=[
        {
            "name": "Events",
            "description": (
                "Create, read, update and delete events. "
                "Reading is public; creating, updating and deleting require a token."
            ),
        },
        {
            "name": "Registrations",
            "description": (
                "Register employees for events and cancel registrations. "
                "Duplicate registrations and registrations beyond capacity return 409."
            ),
        },
        {
            "name": "Authentication",
            "description": "Register a user and log in to receive a JWT access token.",
        },
    ],
)  # the application object; this metadata appears in the Swagger docs


@app.post(
    "/events",
    response_model=schemas.EventResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Events"],
    summary="Create a new event",
    responses={401: {"description": "Authentication required or invalid token"}},
)
def create_event(
    event: schemas.EventCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(services.get_current_user),  # requires a valid token; otherwise 401
):
    """Create a new event from the validated request body and return it with its generated id."""
    return services.create_event(db, event)


@app.get(
    "/events",
    response_model=list[schemas.EventResponse],
    tags=["Events"],
    summary="Retrieve all events",
)
def list_events(
    skip: int = Query(0, ge=0, description="Number of events to skip"),
    limit: int = Query(10, ge=1, le=100, description="Maximum number of events to return"),
    title: Optional[str] = Query(None, description="Filter by title (partial, case-insensitive)"),
    date: Optional[datetime.date] = Query(None, description="Filter by event date (YYYY-MM-DD)"),
    db: Session = Depends(get_db),
):
    """Return a page of events, optionally filtered by title and date."""
    return services.get_events(db, skip, limit, title, date)


@app.get(
    "/events/{event_id}",
    response_model=schemas.EventResponse,
    tags=["Events"],
    summary="Retrieve a specific event",
    responses={404: {"description": "Event not found"}},
)
def get_event(event_id: int, db: Session = Depends(get_db)):
    """Return one event by id; responds with 404 if it does not exist."""
    return services.get_event(db, event_id)


@app.put(
    "/events/{event_id}",
    response_model=schemas.EventResponse,
    tags=["Events"],
    summary="Update an existing event",
    responses={
        401: {"description": "Authentication required or invalid token"},
        404: {"description": "Event not found"},
    },
)
def update_event(
    event_id: int,
    event: schemas.EventUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(services.get_current_user),  # requires a valid token; otherwise 401
):
    """Replace the fields of an existing event; responds with 404 if it does not exist."""
    return services.update_event(db, event_id, event)


@app.delete(
    "/events/{event_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Events"],
    summary="Delete an event",
    responses={
        401: {"description": "Authentication required or invalid token"},
        404: {"description": "Event not found"},
    },
)
def delete_event(
    event_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(services.get_current_user),  # requires a valid token; otherwise 401
):
    """Delete an event and its registrations; responds with 404 if it does not exist."""
    services.delete_event(db, event_id)


@app.post(
    "/events/{event_id}/registrations",
    response_model=schemas.RegistrationResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Registrations"],
    summary="Register for an event",
    responses={
        404: {"description": "Event not found"},
        409: {"description": "Duplicate registration or event capacity reached"},
    },
)
def create_registration(event_id: int, registration: schemas.RegistrationCreate, db: Session = Depends(get_db)):
    """Register an employee for an event; responds with 404 for a missing event or 409 for a duplicate or full event."""
    return services.create_registration(db, event_id, registration)


@app.get(
    "/events/{event_id}/registrations",
    response_model=list[schemas.RegistrationResponse],
    tags=["Registrations"],
    summary="View all registrations for an event",
    responses={404: {"description": "Event not found"}},
)
def list_event_registrations(
    event_id: int,
    skip: int = Query(0, ge=0, description="Number of registrations to skip"),
    limit: int = Query(10, ge=1, le=100, description="Maximum number of registrations to return"),
    db: Session = Depends(get_db),
):
    """Return a page of registrations for one event; responds with 404 if the event does not exist."""
    return services.get_event_registrations(db, event_id, skip, limit)


@app.delete(
    "/registrations/{registration_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Registrations"],
    summary="Cancel a registration",
    responses={404: {"description": "Registration not found"}},
)
def delete_registration(registration_id: int, db: Session = Depends(get_db)):
    """Cancel a registration; responds with 404 if it does not exist."""
    services.delete_registration(db, registration_id)


@app.post(
    "/auth/register",
    response_model=schemas.UserResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Authentication"],
    summary="Register a new user",
    responses={409: {"description": "Username already exists"}},
)
def register(user: schemas.UserCreate, db: Session = Depends(get_db)):
    """Create a new user; the password is stored only as a hash."""
    return services.create_user(db, user)


@app.post(
    "/auth/login",
    response_model=schemas.Token,
    tags=["Authentication"],
    summary="Log in and receive an access token",
    responses={401: {"description": "Incorrect username or password"}},
)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    """Check the username and password from the login form and return a signed access token."""
    user = services.authenticate_user(db, form_data.username, form_data.password)
    return schemas.Token(access_token=services.create_access_token(user.username))
