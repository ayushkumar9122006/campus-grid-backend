import pytest

from campus_grid.create_admin import create_admin
from campus_grid.main import AppCreator

SLOT = {"start_time": "2030-01-01T10:00:00Z", "end_time": "2030-01-01T12:00:00Z"}


def _resource(client, headers, **extra):
    payload = {"name": "Regression Rig", "category": "lab_equipment", "total_quantity": 1, **extra}
    resp = client.post("/api/v1/resources", json=payload, headers=headers)
    assert resp.status_code == 201
    return resp.json()


@pytest.mark.parametrize("role", ["faculty", "admin"])
def test_sign_up_cannot_grant_elevated_role(client, role):
    resp = client.post(
        "/api/v1/auth/sign-up", json={"email": "sneaky@campus.edu", "password": "Password123!", "role": role}
    )
    assert resp.status_code == 403


def test_sign_up_rejects_password_over_bcrypt_limit(client):
    resp = client.post("/api/v1/auth/sign-up", json={"email": "long@campus.edu", "password": "a" * 73})
    assert resp.status_code == 422


def test_create_admin_creates_and_promotes(client):
    container = AppCreator().container
    create_admin(container, "root@campus.edu", "Password123!")
    create_admin(container, "student1@campus.edu")
    for email in ("root@campus.edu", "student1@campus.edu"):
        resp = client.post("/api/v1/auth/sign-in", json={"email": email, "password": "Password123!"})
        assert resp.json()["user"]["role"] == "admin"


def test_overlap_detected_across_timezones(client, faculty_auth_headers, student_auth_headers):
    rig = _resource(client, faculty_auth_headers)
    first = {"start_time": "2030-01-01T15:30:00+05:30", "end_time": "2030-01-01T17:30:00+05:30"}
    resp = client.post("/api/v1/bookings", json={"resource_id": rig["id"], **first}, headers=student_auth_headers)
    assert resp.status_code == 201
    resp = client.post("/api/v1/bookings", json={"resource_id": rig["id"], **SLOT}, headers=student_auth_headers)
    assert resp.status_code == 409


def test_my_bookings_only_returns_own_for_staff(client, faculty_auth_headers, student_auth_headers):
    rig = _resource(client, faculty_auth_headers)
    client.post("/api/v1/bookings", json={"resource_id": rig["id"], **SLOT}, headers=student_auth_headers)
    assert client.get("/api/v1/bookings/my", headers=faculty_auth_headers).json()["total_count"] == 0
    assert client.get("/api/v1/bookings", headers=faculty_auth_headers).json()["total_count"] == 1


def test_booking_response_includes_names(client, faculty_auth_headers, student_auth_headers):
    rig = _resource(client, faculty_auth_headers)
    created = client.post("/api/v1/bookings", json={"resource_id": rig["id"], **SLOT}, headers=student_auth_headers)
    booking_url = f"/api/v1/bookings/{created.json()['id']}"
    approved = client.post(f"{booking_url}/approve", headers=faculty_auth_headers)
    fetched = client.get(booking_url, headers=student_auth_headers)
    for resp in (created, approved, fetched):
        assert resp.json()["resource_name"] == "Regression Rig"
        assert resp.json()["user_email"] == "student1@campus.edu"


def test_resource_quantity_and_status_rules(client, faculty_auth_headers):
    rig = _resource(client, faculty_auth_headers, total_quantity=3, available_quantity=0)
    assert rig["available_quantity"] == 0
    url = f"/api/v1/resources/{rig['id']}"

    def put(**changes):
        return client.put(url, json=changes, headers=faculty_auth_headers)

    assert put(status="avalable").status_code == 422
    assert put(available_quantity=4).status_code == 422
    assert put(available_quantity=3).status_code == 200
    assert put(total_quantity=2).json()["available_quantity"] == 2
    assert put(status="maintenance").json()["status"] == "maintenance"
