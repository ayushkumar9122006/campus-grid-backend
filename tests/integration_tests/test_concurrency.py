"""Simultaneous requests need real row locks, so these run only when TEST_DATABASE_URL points at PostgreSQL."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from campus_grid.core.config import configs

pytestmark = pytest.mark.skipif(
    not configs.DATABASE_URI.startswith("postgres"), reason="needs TEST_DATABASE_URL set to PostgreSQL"
)

SLOT = {"start_time": "2030-01-01T10:00:00Z", "end_time": "2030-01-01T12:00:00Z"}


def _simultaneously(*calls):
    barrier = Barrier(len(calls))

    def run(call):
        barrier.wait()
        return call()

    with ThreadPoolExecutor(len(calls)) as pool:
        return list(pool.map(run, calls))


def _create_rig(client, headers, quantity):
    payload = {"name": "Contested Rig", "category": "lab_equipment", "total_quantity": quantity}
    return client.post("/api/v1/resources", json=payload, headers=headers).json()["id"]


@pytest.mark.parametrize("quantity", [1, 3])
def test_simultaneous_bookings_never_exceed_capacity(client, faculty_auth_headers, student_auth_headers, quantity):
    payload = {"resource_id": _create_rig(client, faculty_auth_headers, quantity), **SLOT}
    calls = [lambda: client.post("/api/v1/bookings", json=payload, headers=student_auth_headers)] * 10
    codes = sorted(resp.status_code for resp in _simultaneously(*calls))
    assert codes == [201] * quantity + [409] * (10 - quantity)


def test_simultaneous_approvals_succeed_once(client, faculty_auth_headers, student_auth_headers):
    payload = {"resource_id": _create_rig(client, faculty_auth_headers, 1), **SLOT}
    booking_id = client.post("/api/v1/bookings", json=payload, headers=student_auth_headers).json()["id"]
    calls = [lambda: client.post(f"/api/v1/bookings/{booking_id}/approve", headers=faculty_auth_headers)] * 5
    codes = sorted(resp.status_code for resp in _simultaneously(*calls))
    assert codes == [200, 422, 422, 422, 422]
