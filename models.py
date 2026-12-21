"""Database models (ORM tables) for the Corporate Event Management API.

Each class here maps to one table in the database. SQLAlchemy uses these
definitions to create the tables and to read/write rows as Python objects.
"""

from db import Base  # shared parent class that registers our models with SQLAlchemy

from sqlalchemy import Integer, Column, String, Date, ForeignKey  # column types, Column constructor and foreign key
from sqlalchemy.orm import relationship  # links two models so we can move between them in Python


class Event(Base):
    """ORM model for the "Events" table; one instance represents one event row.

    Input: field values (title, description, date, location, max_capacity) when creating an event.
    Output: an Event object that SQLAlchemy can save to / load from the database.
    Why: gives us a typed Python representation of an event instead of raw SQL.
    """

    __tablename__ = "Events"  # name of the table in the database
    id = Column(Integer, primary_key=True, index=True)  # unique event ID; indexed for fast lookups
    title = Column(String, nullable=False, index=True)  # event title; required, indexed for title search
    description = Column(String)  # short summary of the event; optional
    date = Column(Date, nullable=False, index=True)  # day the event takes place; required, indexed for date filtering
    location = Column(String, nullable=False)  # where the event is held; required
    max_capacity = Column(Integer, nullable=False)  # maximum number of attendees allowed; required

    # one event has many registrations; deleting an event also deletes its registrations
    registrations = relationship("Registration", back_populates="event", cascade="all, delete-orphan")


class Registration(Base):
    """ORM model for the "Registrations" table; one instance represents one employee registered for one event.

    Input: event_id, attendee_name and attendee_email when registering for an event.
    Output: a Registration object that SQLAlchemy can save to / load from the database.
    Why: tracks who is registered for which event, so we can enforce capacity and duplicate rules.
    """

    __tablename__ = "Registrations"  # name of the table in the database
    id = Column(Integer, primary_key=True, index=True)  # unique registration ID; indexed for fast lookups
    # the event registered for; must exist in Events
    event_id = Column(Integer, ForeignKey("Events.id"), nullable=False, index=True)
    attendee_name = Column(String, nullable=False)  # employee's full name; required
    # employee's email; identifies the employee for the duplicate check
    attendee_email = Column(String, nullable=False, index=True)

    # many registrations belong to one event; this is the other side of Event.registrations
    event = relationship("Event", back_populates="registrations")


class User(Base):
    """ORM model for the "Users" table; one instance represents one user who can log in.

    Input: username and hashed_password when creating a user.
    Output: a User object that SQLAlchemy can save to / load from the database.
    Why: login and token authentication need stored users; passwords are kept only as hashes.
    """

    __tablename__ = "Users"  # name of the table in the database
    id = Column(Integer, primary_key=True, index=True)  # unique user ID; indexed for fast lookups
    username = Column(String, unique=True, nullable=False, index=True)  # login name; must be unique and is required
    hashed_password = Column(String, nullable=False)  # one-way hash of the password; the real password is never stored
