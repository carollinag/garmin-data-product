"""Engine, sessão e Base declarativa do SQLAlchemy.

Só SQLite por enquanto. Os repositórios em `repositories.py` são a única
fronteira usada pelas outras camadas — trocar para PostgreSQL é trocar a
`DATABASE_URL` e, se necessário, o engine aqui, sem tocar em Analytics/MCP.
"""

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from src.config.settings import get_settings


class Base(DeclarativeBase):
    pass


def build_engine(database_url: str | None = None):
    return create_engine(database_url or get_settings().database_url, echo=False)


def build_session_factory(engine=None) -> sessionmaker:
    return sessionmaker(bind=engine or build_engine(), expire_on_commit=False)


def init_db(engine=None) -> None:
    Base.metadata.create_all(engine or build_engine())


@contextmanager
def session_scope(session_factory: sessionmaker) -> Iterator[Session]:
    session = session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
