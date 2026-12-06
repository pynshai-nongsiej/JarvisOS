from __future__ import annotations

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _python_sources(directory: Path) -> list[Path]:
    return sorted(directory.rglob("*.py"))


def _imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module)
    return modules


def test_executor_never_imports_control_plane() -> None:
    for path in _python_sources(ROOT / "executor" / "src"):
        for module in _imported_modules(path):
            assert not (module == "jarvis" or module.startswith("jarvis.")), (
                f"{path} imports control-plane module {module}"
            )


def test_backend_never_imports_executor_internals() -> None:
    for path in _python_sources(ROOT / "backend" / "src"):
        for module in _imported_modules(path):
            assert not (
                module == "jarvis_executor" or module.startswith("jarvis_executor.")
            ), f"{path} imports executor internals {module}; use the process boundary"


def test_frontend_does_not_touch_os_apis() -> None:
    forbidden = re.compile(r"""from\s+["'](node:|child_process|fs|os)["']""")
    for suffix in ("*.ts", "*.tsx"):
        for path in (ROOT / "frontend" / "src").rglob(suffix):
            source = path.read_text(encoding="utf-8")
            assert not forbidden.search(source), f"{path} uses an OS API directly"


def test_no_obvious_secrets_in_shipped_sources() -> None:
    patterns = [
        re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
        re.compile(r"sk-[A-Za-z0-9]{20,}"),
        re.compile(r"AKIA[0-9A-Z]{16}"),
    ]
    directories = [
        ROOT / "backend" / "src",
        ROOT / "executor" / "src",
        ROOT / "frontend" / "src",
        ROOT / "contracts",
    ]
    for directory in directories:
        for path in directory.rglob("*"):
            if not path.is_file() or path.suffix not in {".py", ".ts", ".tsx", ".json", ".md"}:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            for pattern in patterns:
                assert not pattern.search(text), f"possible secret in {path}"
