import pytest
from sqlalchemy.orm import sessionmaker

from src.database.base import build_engine, build_session_factory, init_db


@pytest.fixture
def session_factory(tmp_path) -> sessionmaker:
    engine = build_engine(f"sqlite:///{tmp_path / 'test.db'}")
    init_db(engine)
    return build_session_factory(engine)
