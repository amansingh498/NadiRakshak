from pathlib import Path

import pytest
from alembic.config import Config

from alembic import command


def test_alembic_upgrade_downgrade_and_no_drift(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "migration_test.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("ALLOW_SQLITE", "true")
    monkeypatch.setenv("DATABASE_URL", db_url)

    # Clear cached settings so alembic/env.py picks up temp DATABASE_URL
    from app.config import get_settings

    get_settings.cache_clear()

    backend_dir = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)

    command.upgrade(cfg, "head")
    command.check(cfg)
    command.downgrade(cfg, "-1")
    command.upgrade(cfg, "head")
    command.check(cfg)

    get_settings.cache_clear()
