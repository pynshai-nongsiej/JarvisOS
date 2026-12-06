from __future__ import annotations

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

ROOT = Path(__file__).resolve().parents[2]
CONTRACTS = ROOT / "contracts"


def _schemas() -> list[Path]:
    return sorted((CONTRACTS / "v1").glob("*.json"))


def _registry() -> Registry:
    registry = Registry()
    for path in _schemas():
        schema = json.loads(path.read_text(encoding="utf-8"))
        resource = Resource.from_contents(schema, default_specification=DRAFT202012)
        registry = registry.with_resource(schema["$id"], resource)
    return registry


def _fixture_name(schema_path: Path) -> str:
    # plan.v1.json -> plan.json
    return schema_path.name.replace(".v1", "")


@pytest.mark.parametrize("schema_path", _schemas(), ids=lambda path: path.name)
def test_schema_has_valid_fixture(schema_path: Path) -> None:
    fixture = CONTRACTS / "fixtures" / "valid" / _fixture_name(schema_path)
    assert fixture.exists(), f"missing valid fixture for {schema_path.name}"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    payload = json.loads(fixture.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema, registry=_registry())
    errors = sorted(validator.iter_errors(payload), key=lambda error: list(error.path))
    assert not errors, f"{fixture.name} should be valid: {[e.message for e in errors]}"


@pytest.mark.parametrize("schema_path", _schemas(), ids=lambda path: path.name)
def test_schema_rejects_invalid_fixture(schema_path: Path) -> None:
    fixture = CONTRACTS / "fixtures" / "invalid" / _fixture_name(schema_path)
    assert fixture.exists(), f"missing invalid fixture for {schema_path.name}"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    payload = json.loads(fixture.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema, registry=_registry())
    assert not validator.is_valid(payload), f"{fixture.name} should be rejected"


@pytest.mark.parametrize("schema_path", _schemas(), ids=lambda path: path.name)
def test_schema_itself_is_valid(schema_path: Path) -> None:
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)


def test_every_schema_has_both_fixtures() -> None:
    for schema_path in _schemas():
        name = _fixture_name(schema_path)
        assert (CONTRACTS / "fixtures" / "valid" / name).exists()
        assert (CONTRACTS / "fixtures" / "invalid" / name).exists()


def test_live_capability_manifests_match_contract() -> None:
    manifest_schema = json.loads(
        (CONTRACTS / "v1" / "tool-manifest.v1.json").read_text(encoding="utf-8")
    )
    validator = Draft202012Validator(manifest_schema, registry=_registry())
    manifests = Path(__file__).resolve().parents[2] / "backend" / "src" / "jarvis" / "security"
    for path in sorted((manifests / "manifests").glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        errors = list(validator.iter_errors(payload))
        assert not errors, f"{path.name} violates tool-manifest.v1: {[e.message for e in errors]}"
