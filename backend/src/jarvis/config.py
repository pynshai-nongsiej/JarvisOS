from __future__ import annotations

import os
from pathlib import Path
from typing import Annotated, Any

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


def default_data_dir() -> Path:
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA")
        if base:
            return Path(base) / "Jarvis"
    xdg = os.environ.get("XDG_DATA_HOME")
    if xdg:
        return Path(xdg) / "jarvis"
    return Path.home() / ".local" / "share" / "jarvis"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="JARVIS_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "JARVIS OS"
    version: str = "0.1.0"
    environment: str = "development"
    host: str = "127.0.0.1"
    port: int = 8765
    log_level: str = "INFO"

    data_dir: Path = Field(default_factory=default_data_dir)
    database_path: Path | None = None
    allowed_roots: Annotated[list[Path], NoDecode] = Field(
        default_factory=lambda: [Path.home()]
    )
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "tauri://localhost",
        ]
    )

    telemetry_interval_s: float = 1.0
    telemetry_history_size: int = 300
    executor_start_timeout_s: float = 10.0
    executor_timeout_s: float = 15.0
    kill_switch: bool = False

    @field_validator("allowed_roots", mode="before")
    @classmethod
    def _split_roots(cls, value: Any) -> Any:
        if isinstance(value, str):
            # Accept comma-separated lists and the platform path separator.
            normalized = value.replace(os.pathsep, ",")
            return [part.strip() for part in normalized.split(",") if part.strip()]
        return value

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: Any) -> Any:
        if isinstance(value, str):
            return [part.strip() for part in value.split(",") if part.strip()]
        return value

    @model_validator(mode="after")
    def _prepare_paths(self) -> Settings:
        self.data_dir = self.data_dir.expanduser().resolve()
        self.data_dir.mkdir(parents=True, exist_ok=True)
        if self.database_path is None:
            self.database_path = self.data_dir / "jarvis.db"
        self.database_path = self.database_path.expanduser().resolve()
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.allowed_roots = [Path(root).expanduser().resolve() for root in self.allowed_roots]
        return self

    @property
    def database(self) -> Path:
        assert self.database_path is not None
        return self.database_path
