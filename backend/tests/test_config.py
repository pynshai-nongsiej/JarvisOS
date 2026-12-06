from __future__ import annotations

import os
from pathlib import Path

from jarvis.config import Settings


def test_csv_environment_lists_are_parsed(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv(
        "JARVIS_ALLOWED_ROOTS", f"{tmp_path}{os.pathsep}{tmp_path / 'nested'}"
    )
    monkeypatch.setenv("JARVIS_CORS_ORIGINS", "http://a.test,http://b.test")

    settings = Settings(data_dir=tmp_path / "data")

    assert settings.allowed_roots == [tmp_path.resolve(), (tmp_path / "nested").resolve()]
    assert settings.cors_origins == ["http://a.test", "http://b.test"]


def test_database_path_defaults_inside_data_dir(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path / "data")
    assert settings.database == (tmp_path / "data" / "jarvis.db").resolve()
    assert settings.database.parent.exists()
