# CampusGrid

**A REST API for reserving shared campus resources, such as lab equipment, media gear and rooms, without double bookings.**

[![CampusGrid CI](https://github.com/ayushkumar9122006/campus-grid-backend/actions/workflows/pytest.yml/badge.svg)](https://github.com/ayushkumar9122006/campus-grid-backend/actions/workflows/pytest.yml)
[![Code Quality](https://github.com/ayushkumar9122006/campus-grid-backend/actions/workflows/formatter.yml/badge.svg)](https://github.com/ayushkumar9122006/campus-grid-backend/actions/workflows/formatter.yml)

[Screenshots](#screenshots) · [Workflows](#workflows) · [Run it](#run-it) · [API](#api) · [Contributing](#contributing)

## The problem

Two people request the last oscilloscope for the same afternoon, at the same moment. If the server checks availability and then saves the booking as two separate steps, both requests can pass the check. CampusGrid does both in one database transaction, with the resource row locked.

## Screenshots

**Two students want the same oscilloscope.** The first request is accepted:

![Swagger UI showing a 201 response with a pending booking](docs/screenshots/booking-created.png)

The second overlaps it by an hour and is refused:

![Swagger UI showing a 409 response: double-booking prevented](docs/screenshots/booking-conflict.png)

<details>
<summary>More: audit log and all endpoints</summary>

![Swagger UI showing audit log entries](docs/screenshots/audit-log.png)

![Swagger UI listing every CampusGrid endpoint](docs/screenshots/api-overview.png)

</details>

## Workflows

### Making a booking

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

### Booking lifecycle

```mermaid
stateDiagram-v2
    [*] --> pending: student books
    [*] --> approved: faculty or admin books
    pending --> approved: faculty or admin approves
    pending --> cancelled: cancel
    approved --> cancelled: cancel
    approved --> returned: return
    cancelled --> [*]
    returned --> [*]
```

### Continuous integration

GitHub Actions runs these on every pull request to `main` and every push to it.

| Workflow | Checks |
|---|---|
| [`pytest.yml`](.github/workflows/pytest.yml) | Tests on SQLite with Python 3.11 and 3.12. Tests on PostgreSQL 16, including simultaneous requests, and that migrations match the models |
| [`formatter.yml`](.github/workflows/formatter.yml) | Formatting with Black and import order with isort |

## Features

- Catalogue of resources with quantity and status. Items that are not `available`, for example in maintenance, cannot be booked.
- Booking lifecycle: pending, approved, cancelled, returned.
- Bookings last between 5 minutes and 30 days. Times are stored in UTC; a time sent without an offset is read as UTC.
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

### Create the first admin

Public sign-up only creates student accounts. Create an admin from the command line, then use `PATCH /api/v1/users/{id}` to give others a role:

```bash
python -m campus_grid.create_admin admin@campus.edu
```

With Docker:

```bash
docker compose exec api python -m campus_grid.create_admin admin@campus.edu
```

If the email is already registered, that account is promoted.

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
pytest
```

This uses an in-memory SQLite database and skips the three tests that need real row locks. To run all 39, point `TEST_DATABASE_URL` at an **empty, disposable** PostgreSQL database, because the tests drop every table:

```bash
TEST_DATABASE_URL=postgresql://user:password@localhost:5432/campusgrid_test pytest
```

## Contributing

Bug reports and pull requests are welcome.

1. Open an [issue](https://github.com/ayushkumar9122006/campus-grid-backend/issues) first for anything larger than a small fix.
2. Fork the repository and create a branch, for example `fix/booking-overlap`.
3. Make the change and add a test that fails without it. If you change a model, add a migration with `alembic revision --autogenerate -m "describe it"`.
4. Run the same checks as CI:

   ```bash
   pip install black isort
   black campus_grid tests -l 120
   isort campus_grid tests -l 120 --profile black
   pytest
   ```

5. Open a pull request to `main` saying what changed and why.

Never commit a `.env` file or real credentials.

## Limitations

- CORS allows every origin, and a default `SECRET_KEY` is used if none is set. Change both before deploying.
- There is no frontend, notification or waiting list.

## Licence

Proprietary, all rights reserved. No open-source licence has been granted.
