from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker, declarative_base

DATABASE_URL = "sqlite:///./lab_tracker.db"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


from sqlalchemy import event

@event.listens_for(engine, "connect")
def enable_foreign_keys(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def migrate_database(target_engine=engine):
    Base.metadata.create_all(bind=target_engine)
    with target_engine.begin() as connection:
        columns = {
            column["name"]
            for column in inspect(connection).get_columns("submissions")
        }
        if "student_id" not in columns:
            connection.execute(
                text(
                    "ALTER TABLE submissions "
                    "ADD COLUMN student_id INTEGER REFERENCES users(id)"
                )
            )
        if "grade_scale" not in columns:
            connection.execute(
                text(
                    "ALTER TABLE submissions "
                    "ADD COLUMN grade_scale INTEGER NOT NULL DEFAULT 100"
                )
            )