from contextlib import AbstractContextManager
from datetime import datetime
from typing import Callable, List, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from campus_grid.model.booking import Booking, BookingStatus
from campus_grid.repository.base_repository import BaseRepository


class BookingRepository(BaseRepository[Booking]):
    def __init__(self, session_factory: Callable[..., AbstractContextManager[Session]]):
        super().__init__(session_factory, Booking)

    def count_overlapping_bookings(
        self,
        session: Session,
        resource_id: int,
        start_time: datetime,
        end_time: datetime,
        exclude_booking_id: Optional[int] = None,
    ) -> int:
        """Count active reservations overlapping with [start_time, end_time] for the resource."""
        stmt = select(func.count(Booking.id)).where(
            Booking.resource_id == resource_id,
            Booking.status.in_([BookingStatus.PENDING, BookingStatus.APPROVED]),
            Booking.start_time < end_time,
            Booking.end_time > start_time,
        )
        if exclude_booking_id is not None:
            stmt = stmt.where(Booking.id != exclude_booking_id)

        return session.scalar(stmt) or 0

    def get_by_id_locked(self, session: Session, booking_id: int) -> Optional[Booking]:
        """Lock the booking row and reload it, so status checks see the latest committed state."""
        stmt = select(Booking).where(Booking.id == booking_id).execution_options(populate_existing=True)
        # SQLite has no row locks and SQLAlchemy omits the clause there
        return session.scalar(stmt.with_for_update(of=Booking))

    def list_all_bookings(
        self,
        status: Optional[BookingStatus] = None,
        resource_id: Optional[int] = None,
        user_id: Optional[int] = None,
        offset: int = 0,
        limit: int = 20,
    ) -> List[Booking]:
        with self.session_factory() as session:
            stmt = select(Booking)
            if status is not None:
                stmt = stmt.where(Booking.status == status)
            if resource_id is not None:
                stmt = stmt.where(Booking.resource_id == resource_id)
            if user_id is not None:
                stmt = stmt.where(Booking.user_id == user_id)

            stmt = stmt.order_by(Booking.id.desc()).offset(offset).limit(limit)
            return list(session.scalars(stmt).all())
