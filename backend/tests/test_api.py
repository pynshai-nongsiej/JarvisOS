from __future__ import annotations

import time

from fastapi.testclient import TestClient


def test_health_reports_phase_and_executor(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["phase"] == "1B"
    assert payload["ai_core"] == "not_configured"
    assert payload["executor"]["running"] is True


def test_metrics_are_real(client: TestClient) -> None:
    response = client.get("/api/v1/system/metrics")
    assert response.status_code == 200
    payload = response.json()
    assert payload["memory"]["total"] > 0
    assert payload["cpu"]["cores_logical"] >= 1
    assert payload["process_count"] >= 1


def test_session_and_system_snapshot(client: TestClient) -> None:
    session = client.post("/api/v1/sessions", json={"title": "Test"}).json()
    response = client.post(f"/api/v1/sessions/{session['id']}/system-snapshot")
    assert response.status_code == 202
    task_id = response.json()["task"]["id"]

    deadline = time.time() + 15
    task = None
    while time.time() < deadline:
        task = client.get(f"/api/v1/tasks/{task_id}").json()
        if task["task"]["status"] in {"COMPLETED", "FAILED", "CANCELLED"}:
            break
        time.sleep(0.1)

    assert task is not None
    assert task["task"]["status"] == "COMPLETED"
    assert task["task"]["result"]["metrics"]["memory"]["total"] > 0
    assert task["task"]["result"]["processes"]["total"] >= 1
    assert len(task["steps"]) == 2
    assert all(step["status"] == "SUCCEEDED" for step in task["steps"])


def test_audit_chain_verifies(client: TestClient) -> None:
    response = client.get("/api/v1/audit/verify")
    assert response.status_code == 200
    assert response.json()["ok"] is True


def test_kill_switch_blocks_new_snapshots(client: TestClient) -> None:
    session = client.post("/api/v1/sessions", json={"title": "Kill"}).json()
    response = client.post("/api/v1/security/kill-switch")
    assert response.status_code == 200
    assert response.json()["kill_switch"] is True
    blocked = client.post(f"/api/v1/sessions/{session['id']}/system-snapshot")
    assert blocked.status_code == 423
    client.post("/api/v1/security/kill-switch/reset")


def test_help_command_is_honest_about_ai_core(client: TestClient) -> None:
    session = client.post("/api/v1/sessions", json={"title": "Help"}).json()
    response = client.post(
        f"/api/v1/sessions/{session['id']}/messages", json={"text": "/help"}
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["mode"] == "help"
    assert "Phase 1 commands" in payload["notice"]["content"]
