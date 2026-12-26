from getpass import getpass

from sqlalchemy.exc import IntegrityError

from database import SessionLocal, migrate_database
from models import User
from security import hash_password, normalize_email


def main():
    migrate_database()
    name = input("Teacher name: ").strip()
    if not name or len(name) > 100:
        raise SystemExit("Name must contain 1 to 100 characters")

    try:
        email = normalize_email(input("Teacher email: "))
    except ValueError as error:
        raise SystemExit(str(error)) from error

    password = getpass("Password (8-128 characters): ")
    if len(password) < 8 or len(password) > 128:
        raise SystemExit("Password must contain 8 to 128 characters")
    if password != getpass("Confirm password: "):
        raise SystemExit("Passwords do not match")

    db = SessionLocal()
    try:
        if db.query(User).filter(User.email == email).first() is not None:
            raise SystemExit("That email is already registered")
        db.add(
            User(
                name=name,
                email=email,
                password_hash=hash_password(password),
                role="teacher",
            )
        )
        try:
            db.commit()
        except IntegrityError as error:
            db.rollback()
            raise SystemExit("That email is already registered") from error
    finally:
        db.close()

    print(f"Teacher account created for {email}")


if __name__ == "__main__":
    main()
