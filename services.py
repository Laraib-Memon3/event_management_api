"""Business logic and database operations for the Corporate Event Management API.

Routes in main.py call these functions; no database or business logic lives in the routes.
"""

from fastapi import Depends, HTTPException, status  # HTTPException turns an error into an HTTP response with a status code
from sqlalchemy import func  # type of the database session passed into every function
from sqlalchemy.orm import Session
from fastapi.security import OAuth2PasswordBearer  # reads the bearer token from the Authorization header
from db import get_db  # per-request database session, used as a dependency

import models  # database tables (Event, Registration)
import schemas  # validated request data (EventCreate, EventUpdate)
from sqlalchemy import func  # SQL functions such as lower() and count()
import datetime  # provides the date type used for the date filter
from typing import Optional  # marks a parameter as optional

import os  # reads environment variables such as SECRET_KEY
import bcrypt  # hashes and verifies passwords
import jwt  # creates and decodes JSON Web Tokens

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

def get_events(
    db: Session,
    skip: int = 0,
    limit: int = 10,
    title: Optional[str] = None,
    date: Optional[datetime.date] = None,
) -> list[models.Event]:
    """Return a page of events, optionally filtered by title and date.

    Input: db (database session), skip (records to jump over), limit (maximum records to return),
    title (partial, case-insensitive match) and date (exact event date); both filters are optional.
    Output: a list of Event objects (empty if none match).
    Why: supports GET /events with pagination and search; filters and pagination can be combined.
    """
    query = db.query(models.Event)  # start with all events
    if title:
        query = query.filter(models.Event.title.ilike(f"%{title}%"))  # partial, case-insensitive title match
    if date:
        query = query.filter(models.Event.date == date)  # exact date match
    return query.order_by(models.Event.id).offset(skip).limit(limit).all()  # stable order, then paginate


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

    

def create_registration(db: Session, event_id: int, registration_data: schemas.RegistrationCreate) -> models.Registration:
    """Register an employee for an event after checking the business rules.

    Input: db (database session), event_id (from the URL) and registration_data (validated RegistrationCreate schema).
    Output: the saved Registration object, including its generated id.
    Why: enforces three rules: the event must exist (404), the employee cannot register
    twice for the same event (409), and the event cannot exceed its maximum capacity (409).
    """
    event = get_event(db, event_id)  # rule 1: raises 404 if the event does not exist

    # rule 2: the same email (ignoring upper/lower case) cannot register twice for this event
    existing = (
        db.query(models.Registration)
        .filter(
            models.Registration.event_id == event_id,
            func.lower(models.Registration.attendee_email) == registration_data.attendee_email.lower(),
        )
        .first()
    )
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This employee is already registered for this event")

    # rule 3: the number of registrations so far must stay below the event's maximum capacity
    registered_count = db.query(models.Registration).filter(models.Registration.event_id == event_id).count()
    if registered_count >= event.max_capacity:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Event has reached its maximum capacity")

    registration = models.Registration(event_id=event_id, **registration_data.model_dump())  # build the new row
    db.add(registration)  # stage the new row
    db.commit()  # save it permanently
    db.refresh(registration)  # reload the row so the generated id is available
    return registration


def get_event_registrations(db: Session, event_id: int, skip: int = 0, limit: int = 10) -> list[models.Registration]:
    """Return a page of registrations for one event.

    Input: db (database session), event_id, skip (records to jump over) and limit (maximum records to return).
    Output: a list of Registration objects (empty if nobody has registered yet).
    Why: supports GET /events/{id}/registrations with pagination; raises 404 if the event does not exist.
    """
    get_event(db, event_id)  # raises 404 if the event does not exist
    return (
        db.query(models.Registration)
        .filter(models.Registration.event_id == event_id)
        .order_by(models.Registration.id)  # stable order so pages do not overlap
        .offset(skip)
        .limit(limit)
        .all()
    )

def delete_registration(db: Session, registration_id: int) -> None:
    """Cancel (delete) a registration.

    Input: db (database session) and registration_id.
    Output: none.
    Why: supports DELETE /registrations/{id}; raises 404 if the registration does not exist.
    """
    registration = db.get(models.Registration, registration_id)  # look up by primary key; None if missing
    if registration is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Registration with id {registration_id} not found")
    db.delete(registration)  # stage the deletion
    db.commit()  # save the deletion




SECRET_KEY = os.getenv("SECRET_KEY")  # secret used to sign tokens; loaded from .env, never hard-coded
ALGORITHM = "HS256"  # signing algorithm used for the tokens
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))  # how long a token stays valid

if not SECRET_KEY:
    raise RuntimeError("SECRET_KEY is missing; add it to the .env file")  # stop early instead of signing with no key


def hash_password(password: str) -> str:
    """Return a bcrypt hash of a plain-text password.

    Input: password (plain text).
    Output: the hash as a string; it cannot be reversed back to the password.
    Why: passwords must never be stored as plain text.
    """
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, hashed_password: str) -> bool:
    """Check a plain-text password against a stored hash.

    Input: password (plain text) and hashed_password (from the database).
    Output: True if they match, otherwise False.
    Why: lets login confirm the password without ever storing or recovering it.
    """
    return bcrypt.checkpw(password.encode("utf-8"), hashed_password.encode("utf-8"))


def create_user(db: Session, user_data: schemas.UserCreate) -> models.User:
    """Create a new user with a hashed password.

    Input: db (database session) and user_data (validated UserCreate schema).
    Output: the saved User object.
    Why: supports POST /auth/register; raises 409 if the username is already taken.
    """
    existing = db.query(models.User).filter(models.User.username == user_data.username).first()
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username already exists")
    user = models.User(username=user_data.username, hashed_password=hash_password(user_data.password))
    db.add(user)  # stage the new row
    db.commit()  # save it permanently
    db.refresh(user)  # reload the row so the generated id is available
    return user


def authenticate_user(db: Session, username: str, password: str) -> models.User:
    """Check a username and password and return the matching user.

    Input: db (database session), username and password (plain text).
    Output: the User object when the credentials are correct.
    Why: supports POST /auth/login; raises 401 with one message for both a wrong username and a wrong password.
    """
    user = db.query(models.User).filter(models.User.username == username).first()
    if user is None or not verify_password(password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},  # tells clients the API uses bearer tokens
        )
    return user


def create_access_token(username: str) -> str:
    """Create a signed JWT for a user.

    Input: username (stored in the token as its subject).
    Output: the encoded token string.
    Why: the client sends this token with later requests to prove who it is; it expires automatically.
    """
    expires_at = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {"sub": username, "exp": expires_at}  # sub = who the token belongs to, exp = when it stops working
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)



oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")  # where clients log in; also adds the Authorize button to Swagger


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> models.User:
    """Return the logged-in user identified by the bearer token, or raise 401.

    Input: token (read from the Authorization header) and db (database session).
    Output: the User object the token belongs to.
    Why: used as a dependency to protect routes; a missing, invalid or expired token gives 401.
    """
    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"},  # tells clients the API uses bearer tokens
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])  # checks the signature and the expiry time
    except jwt.InvalidTokenError:
        raise credentials_error  # tampered, malformed or expired token
    username = payload.get("sub")  # the username stored when the token was created
    if username is None:
        raise credentials_error
    user = db.query(models.User).filter(models.User.username == username).first()
    if user is None:
        raise credentials_error  # token is valid but its user no longer exists
    return user