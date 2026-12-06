import pytest
from pydantic import ValidationError

from app.config import Settings


def test_sqlite_rejected_by_default() -> None:
    with pytest.raises(ValidationError, match="SQLite is disabled by default"):
        Settings(database_url="sqlite:///./local.db", allow_sqlite=False)


def test_sqlite_allowed_with_explicit_opt_in() -> None:
    s = Settings(database_url="sqlite:///./local.db", allow_sqlite=True)
    assert s.database_url == "sqlite:///./local.db"
    assert s.allow_sqlite is True


def test_postgres_default_accepted(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("ENV", raising=False)
    s = Settings(_env_file=None)
    assert s.database_url.startswith("postgresql")
    assert s.env == "dev"
