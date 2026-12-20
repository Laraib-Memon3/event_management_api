"""API endpoints and application entry point for the Corporate Event Management API.

Routes only receive requests and return responses; all business logic is in services.py.
"""

from fastapi import Depends, FastAPI, status  # app class, dependency injection and HTTP status constants
from sqlalchemy.orm import Session  # type of the database session

import models  # imported so SQLAlchemy knows the tables before they are created
import schemas  # request and response schemas
import services  # business logic and database operations
from db import create_table, get_db  # table creation and per-request database session

create_table()  # create the tables in PostgreSQL if they do not exist yet

app = FastAPI(
    title="Corporate Event Management API",
    description="Internal Acme Corp API to create and manage events and register attendees.",
    version="1.0.0",
)  # the application object; title and description appear in the Swagger docs


@app.post(
    "/events",
    response_model=schemas.EventResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Events"],
    summary="Create a new event",
)
def create_event(event: schemas.EventCreate, db: Session = Depends(get_db)):
    """Create a new event from the validated request body and return it with its generated id."""
    return services.create_event(db, event)


@app.get(
    "/events",
    response_model=list[schemas.EventResponse],
    tags=["Events"],
    summary="Retrieve all events",
)
def list_events(db: Session = Depends(get_db)):
    """Return every event."""
    return services.get_events(db)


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
    responses={404: {"description": "Event not found"}},
)
def update_event(event_id: int, event: schemas.EventUpdate, db: Session = Depends(get_db)):
    """Replace the fields of an existing event; responds with 404 if it does not exist."""
    return services.update_event(db, event_id, event)


@app.delete(
    "/events/{event_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Events"],
    summary="Delete an event",
    responses={404: {"description": "Event not found"}},
)
def delete_event(event_id: int, db: Session = Depends(get_db)):
    """Delete an event and its registrations; responds with 404 if it does not exist."""
    services.delete_event(db, event_id)