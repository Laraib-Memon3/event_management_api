"""Business logic and database operations for the Corporate Event Management API.

Routes in main.py call these functions; no database or business logic lives in the routes.
"""

from fastapi import HTTPException, status  # HTTPException turns an error into an HTTP response with a status code
from sqlalchemy.orm import Session  # type of the database session passed into every function

import models  # database tables (Event, Registration)
import schemas  # validated request data (EventCreate, EventUpdate)


def create_event(db: Session, event_data: schemas.EventCreate) -> models.Event:
    """Create a new event and save it to the database.

    Input: db (database session) and event_data (validated EventCreate schema).
    Output: the saved Event object, including its generated id.
    Why: keeps the database insert logic out of the route.
    """
    event = models.Event(**event_data.model_dump())  # copy every schema field into a new Event row object
    db.add(event)  # stage the new row
    db.commit()  # save it permanently
    db.refresh(event)  # reload the row so the generated id is available
    return event


def get_events(db: Session) -> list[models.Event]:
    """Return all events.

    Input: db (database session).
    Output: a list of Event objects (empty if there are none).
    Why: supports GET /events.
    """
    return db.query(models.Event).all()  # select every row in the Events table


def get_event(db: Session, event_id: int) -> models.Event:
    """Return one event by id, or raise 404 if it does not exist.

    Input: db (database session) and event_id.
    Output: the matching Event object.
    Why: one shared lookup that every feature reuses, so the "not found" rule is written once.
    """
    event = db.get(models.Event, event_id)  # look up a row by primary key; returns None if missing
    if event is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Event with id {event_id} not found")
    return event


def update_event(db: Session, event_id: int, event_data: schemas.EventUpdate) -> models.Event:
    """Replace the fields of an existing event.

    Input: db (database session), event_id and event_data (validated EventUpdate schema).
    Output: the updated Event object.
    Why: supports PUT /events/{id}; raises 404 if the event does not exist.
    """
    event = get_event(db, event_id)  # raises 404 if the event is missing
    for field, value in event_data.model_dump().items():
        setattr(event, field, value)  # overwrite each column with the new value
    db.commit()  # save the changes
    db.refresh(event)  # reload the row with its saved values
    return event


def delete_event(db: Session, event_id: int) -> None:
    """Delete an event (and its registrations).

    Input: db (database session) and event_id.
    Output: none.
    Why: supports DELETE /events/{id}; raises 404 if the event does not exist.
    """
    event = get_event(db, event_id)  # raises 404 if the event is missing
    db.delete(event)  # stage the deletion; the cascade also removes its registrations
    db.commit()  # save the deletion