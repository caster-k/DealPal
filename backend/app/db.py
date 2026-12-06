from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from functools import lru_cache

from app.config import settings


class Base(DeclarativeBase):
    pass


@lru_cache
def get_engine():
    return create_engine(
        settings().database_url, pool_pre_ping=True, connect_args={"connect_timeout": 5}
    )


def SessionLocal():
    return sessionmaker(get_engine(), expire_on_commit=False)()


def get_db():
    with SessionLocal() as session:
        yield session
