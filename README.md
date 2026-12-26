# CampusGrid

**A REST API for reserving shared campus resources, such as lab equipment, media gear and rooms, without double bookings.**

[![CampusGrid CI](https://github.com/ayushkumar9122006/campus-grid-backend/actions/workflows/pytest.yml/badge.svg)](https://github.com/ayushkumar9122006/campus-grid-backend/actions/workflows/pytest.yml)

## The problem

Two people request the last oscilloscope for the same afternoon, at the same moment. If the server checks availability and then saves the booking as two separate steps, both requests can pass the check. CampusGrid does both in one database transaction, with the resource row locked.

## How a booking is made

```mermaid
sequenceDiagram
    participant C as Client
    participant S as BookingService
    participant D as PostgreSQL
    C->>S: POST /api/v1/bookings
    S->>D: SELECT resource FOR UPDATE
    Note over D: a second request for this<br/>resource waits here
    S->>D: count overlapping bookings
    alt a unit is free
        S->>D: insert booking and audit log
        S->>D: COMMIT
        S-->>C: 201 Created
    else fully booked
        S-->>C: 409 Conflict
    end
```

Two bookings overlap when `existing.start < new.end` and `existing.end > new.start`. Pending and approved bookings both count towards the resource's `total_quantity`. Approval repeats the check under the same lock.

## Features

- Catalogue of resources with quantity and status. Items that are not `available`, for example in maintenance, cannot be booked.
- Booking lifecycle: pending, approved, cancelled, returned.
- Bookings last between 5 minutes and 30 days.
- Audit entries saved in the same transaction as the booking change they describe.
- JWT sign-in, with passwords hashed by bcrypt.

| Role | Can do |
|---|---|
| Student | Browse resources, request bookings (they start as pending), and view, cancel or return their own |
| Faculty | Everything above, plus manage resources, approve bookings and read the audit log. Their own bookings are approved at once |
| Admin | Everything above, plus manage users and roles |

## Structure

```text
campus_grid/
  api/v1/endpoints/   HTTP routes and role checks
  services/           business rules, including the booking transaction
  repository/         database queries
  model/              SQLAlchemy tables
  schema/             Pydantic request and response models
  core/               settings, security, dependency injection
migrations/           Alembic
tests/                unit and integration tests
```

Built with FastAPI, SQLAlchemy 2, Pydantic 2, Alembic and `dependency-injector`.

## Run it

With Docker (API and PostgreSQL 16):

```bash
git clone https://github.com/ayushkumar9122006/campus-grid-backend.git
cd campus-grid-backend
docker compose up --build
```

Without Docker, using SQLite and Python 3.11 or newer:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

In `.env`, set `DB=sqlite` and choose your own `SECRET_KEY`. Then:

```bash
uvicorn campus_grid.main:app --reload
```

Interactive API documentation is at <http://localhost:8000/docs>.

## API

All paths start with `/api/v1`.

| Method and path | Access |
|---|---|
| `POST /auth/sign-up`, `POST /auth/sign-in` | Public |
| `GET /auth/me` | Signed in |
| `GET /resources`, `GET /resources/{id}` | Signed in |
| `POST /resources`, `PUT` and `DELETE /resources/{id}` | Faculty, admin |
| `POST /bookings`, `GET /bookings/my`, `GET /bookings/{id}` | Signed in; students see only their own |
| `GET /bookings` | Signed in; students get only their own |
| `POST /bookings/{id}/approve` | Faculty, admin |
| `POST /bookings/{id}/cancel`, `POST /bookings/{id}/return` | Owner, faculty, admin |
| `GET /users`, `GET` and `PATCH /users/{id}` | Admin |
| `GET /audit-logs` | Faculty, admin |

## Tests

```bash
ENV=test pytest
```

There are 28 tests covering the booking rules, role permissions, schemas and tokens.

## Limitations

- **The tests run on SQLite, which has no row locks.** They prove the overlap and capacity rules, but not the behaviour of truly simultaneous requests on PostgreSQL.
- CORS allows every origin, and a default `SECRET_KEY` is used if none is set. Change both before deploying.
- There is no frontend, notification or waiting list.

## Licence

Proprietary, all rights reserved. No open-source licence has been granted.
