from __future__ import annotations

import time
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from jarvis.api.app import create_app
from jarvis.config import Settings


@pytest.fixture()
def settings(tmp_path) -> Settings:
    return Settings(
        data_dir=tmp_path / "data",
        database_path=tmp_path / "data" / "jarvis.db",
        allowed_roots=[tmp_path],
        telemetry_interval_s=0.2,
        telemetry_history_size=20,
        environment="test",
    )


@pytest.fixture()
def client(settings: Settings) -> Iterator[TestClient]:
    app = create_app(settings)
    with TestClient(app) as test_client:
        deadline = time.time() + 10
        while time.time() < deadline:
            health = test_client.get("/api/v1/health").json()
            if health["telemetry"]["last_sample"]:
                break
            time.sleep(0.1)
        yield test_client
