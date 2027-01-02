"""Create an admin, or promote an existing user: python -m campus_grid.create_admin admin@campus.edu"""

import argparse
import getpass
import os

from pydantic import ValidationError

from campus_grid.core.container import Container
from campus_grid.core.security import get_password_hash
from campus_grid.model.user import User, UserRole
from campus_grid.schema.user_schema import UserRegister


def create_admin(container: Container, email: str, password: str | None = None) -> str:
    users = container.user_repository()
    existing = users.get_by_email(email)
    if existing:
        users.update(existing.id, {"role": UserRole.ADMIN, "is_active": True})
        return f"{existing.email} is now an admin"

    if password is None:
        password = os.getenv("ADMIN_PASSWORD") or getpass.getpass("Password: ")
    valid = UserRegister(email=email, password=password)
    users.create(User(email=valid.email, hashed_password=get_password_hash(valid.password), role=UserRole.ADMIN))
    return f"Created admin {valid.email}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Create an admin account or promote an existing user.")
    parser.add_argument("email")
    args = parser.parse_args()

    container = Container()
    container.db().create_database()
    try:
        print(create_admin(container, args.email))
    except ValidationError as exc:
        raise SystemExit("\n".join(error["msg"] for error in exc.errors()))


if __name__ == "__main__":
    main()
