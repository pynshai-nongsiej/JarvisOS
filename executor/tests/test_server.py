from __future__ import annotations

from pathlib import Path

from jarvis_executor.paths import PathGuard
from jarvis_executor.server import handle_line
from jarvis_executor.tools.system import list_processes, read_metrics


def test_read_metrics_has_real_fields() -> None:
    result = read_metrics()
    assert result["cpu"]["cores_logical"] >= 1
    assert result["memory"]["total"] > 0
    assert result["disk"]["total"] > 0
    assert result["process_count"] >= 1
    assert isinstance(result["ts"], str)


def test_list_processes_limits_results() -> None:
    result = list_processes({"limit": 3, "sort_by": "memory"})
    assert len(result["processes"]) <= 3
    assert result["total"] >= 1


def test_handle_line_rejects_unknown_capability(tmp_path: Path) -> None:
    response = handle_line(
        '{"request_id":"r1","capability":"system.delete_everything","args":{}}',
        PathGuard([tmp_path]),
    )
    assert response["ok"] is False
    assert response["error"]["code"] == "UNKNOWN_CAPABILITY"


def test_handle_line_rejects_invalid_json(tmp_path: Path) -> None:
    response = handle_line("not json", PathGuard([tmp_path]))
    assert response["ok"] is False
    assert response["error"]["code"] == "INVALID_REQUEST"


def test_handle_line_allows_read_metrics(tmp_path: Path) -> None:
    response = handle_line(
        '{"request_id":"r1","capability":"system.read_metrics","args":{}}',
        PathGuard([tmp_path]),
    )
    assert response["ok"] is True
    assert response["request_id"] == "r1"
    assert "memory" in response["data"]
