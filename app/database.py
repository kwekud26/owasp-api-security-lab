from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings


def make_engine(settings: Settings):
    sqlite = settings.database_url.startswith("sqlite")
    engine = create_engine(
        settings.database_url, connect_args={"check_same_thread": False} if sqlite else {},
        pool_pre_ping=True, hide_parameters=True,
    )
    if sqlite:
        @event.listens_for(engine, "connect")
        def enable_foreign_keys(connection, _):
            # SQLite requires enabling referential integrity for every connection.
            connection.execute("PRAGMA foreign_keys=ON")
    return engine


def sessions(engine):
    return sessionmaker(bind=engine, class_=Session, expire_on_commit=False)
