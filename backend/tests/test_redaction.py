from __future__ import annotations

from jarvis.security.redaction import redact_text, redact_value


def test_redacts_api_keys_and_bearer_tokens() -> None:
    text = "Authorization: Bearer abc123 api_key=super-secret sk-abcdefghijklmnop"
    redacted = redact_text(text)
    assert "abc123" not in redacted
    assert "super-secret" not in redacted
    assert "sk-abcdefghijklmnop" not in redacted


def test_redacts_sensitive_keys_recursively() -> None:
    payload = {
        "ok": "visible",
        "api_key": "secret",
        "nested": {"password": "hunter2", "value": "keep"},
    }
    redacted = redact_value(payload)
    assert redacted["ok"] == "visible"
    assert redacted["api_key"] == "[REDACTED]"
    assert redacted["nested"]["password"] == "[REDACTED]"  # noqa: S105 - test fixture
    assert redacted["nested"]["value"] == "keep"
