# event_management_api# Corporate Event Management API

A REST API for Acme Corp's internal event system, built with **FastAPI**, **PostgreSQL**, **SQLAlchemy** and **Pydantic**.
Employees can create and manage events, register for events and cancel registrations.

## Features

- Event CRUD: create, list, retrieve, update and delete events
- Event registration with business rules: no duplicate registration, no registration beyond capacity,
  no registration for non-existent events
- Pydantic validation for every request
- Pagination (`skip`, `limit`) and search by title and date
- JWT authentication: creating, updating and deleting events requires a token; reading stays public
- Automatic API documentation (Swagger UI)
- Unit tests with pytest

## Tech stack

FastAPI, PostgreSQL, SQLAlchemy, Pydantic, PyJWT, bcrypt, pytest

## Project structure

| File | Purpose |
|---|---|
| `db.py` | Database connection and configuration (engine, session, `get_db`) |
| `models.py` | SQLAlchemy database models (`Event`, `Registration`, `User`) |
| `schemas.py` | Pydantic schemas for request validation and responses |
| `services.py` | Business logic and database operations |
| `main.py` | API endpoints and application entry point |
| `tests/` | pytest unit tests |
| `.env.example` | Template for the required environment variables |

Routes in `main.py` only receive requests and return responses; all logic lives in `services.py`.

## Installation

### 1. Prerequisites

- Python 3.10 or newer
- PostgreSQL 16 or newer (pgAdmin 4 is optional but convenient)
- Git

### 2. Clone the repository

```bash
git clone https://github.com/Laraib-Memon3/event_management_api.git
cd event_management_api
```

### 3. Create and activate a virtual environment

Windows (PowerShell):

```powershell
python -m venv venv
venv\Scripts\Activate.ps1
```

macOS / Linux:

```bash
python3 -m venv venv
source venv/bin/activate
```

### 4. Install dependencies

```bash
python -m pip install -r requirements.txt
```

## Database configuration

1. Create an empty PostgreSQL database named `event_management_db` (for example in pgAdmin 4:
   right-click **Databases → Create → Database**).
2. Copy `.env.example` to `.env`:

   ```bash
   copy .env.example .env        # Windows
   cp .env.example .env          # macOS / Linux
   ```

3. Open `.env` and set:
   - `SQLALCHEMY_DATABASE_URL`: your PostgreSQL user, password, host, port and database name.
     Keep the `postgresql+psycopg2://` prefix. If your password contains special characters such as `@` or `#`,
     URL-encode them.
   - `SECRET_KEY`: a long random string. Generate one with
     `python -c "import secrets; print(secrets.token_hex(32))"`.
   - `ACCESS_TOKEN_EXPIRE_MINUTES`: how long a login token stays valid (default 30).

The tables are created automatically when the application starts.

## Running the application

```bash
python -m uvicorn main:app --reload
```

- API: http://127.0.0.1:8000
- Interactive documentation (Swagger UI): http://127.0.0.1:8000/docs

## Authentication

Reading events and all registration endpoints are public. Creating, updating and deleting events requires a token.

1. Register a user with `POST /auth/register`, body: `{"username": "ayesha", "password": "secret123"}`.
2. In Swagger UI, click **Authorize**, enter the username and password, and click **Authorize**.
   Or call `POST /auth/login` and send the returned token as `Authorization: Bearer <token>`.
3. Without a valid token, protected endpoints return `401 Unauthorized`.

## API endpoints

| Method | Endpoint | Description | Auth |
|---|---|---|---|
| POST | `/events` | Create a new event | Required |
| GET | `/events` | List events (`skip`, `limit`, `title`, `date`) | Public |
| GET | `/events/{id}` | Retrieve a specific event | Public |
| PUT | `/events/{id}` | Update an event | Required |
| DELETE | `/events/{id}` | Delete an event and its registrations | Required |
| POST | `/events/{id}/registrations` | Register for an event | Public |
| GET | `/events/{id}/registrations` | List registrations for an event | Public |
| DELETE | `/registrations/{id}` | Cancel a registration | Public |
| POST | `/auth/register` | Create a user | Public |
| POST | `/auth/login` | Log in and receive an access token | Public |

Examples: `GET /events?skip=0&limit=10`, `GET /events?title=python`, `GET /events?date=2026-11-20`.
Filters and pagination can be combined.

## Status codes

| Code | Meaning |
|---|---|
| 200 | Successful retrieval or update |
| 201 | Resource created |
| 204 | Successful deletion |
| 401 | Missing, invalid or expired token, or wrong login credentials |
| 404 | Event or registration does not exist |
| 409 | Duplicate registration, event at full capacity, or username already taken |
| 422 | Invalid request data |

## Running the tests

The tests use a temporary in-memory SQLite database, so they never touch your PostgreSQL data.

```bash
python -m pytest -v
```

The suite covers event CRUD, registrations and their business rules, validation errors, pagination and filters,
and authentication.

## Known limitation

The duplicate-registration check runs in the service layer. Two identical requests sent at exactly the same moment
could both pass the check. A production system would also add a unique database constraint on
(event, attendee email).