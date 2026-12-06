from __future__ import annotations

import os
import platform
import time
from datetime import UTC, datetime
from typing import Any

import psutil

from ..protocol import ExecutorError


def _iso_now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _safe_float(value: Any) -> float | None:
    try:
        return round(float(value), 2)
    except (TypeError, ValueError):
        return None


def _battery() -> dict[str, Any] | None:
    try:
        battery = psutil.sensors_battery()
    except (AttributeError, OSError):
        return None
    if battery is None:
        return None
    return {
        "percent": _safe_float(battery.percent),
        "plugged": bool(battery.power_plugged),
        "seconds_left": battery.secsleft if battery.secsleft >= 0 else None,
    }


def _temperature() -> dict[str, Any] | None:
    try:
        sensors = psutil.sensors_temperatures()
    except (AttributeError, OSError):
        return None
    for entries in sensors.values():
        for entry in entries:
            if entry.current is not None:
                return {
                    "celsius": _safe_float(entry.current),
                    "label": entry.label or "sensor",
                    "high": _safe_float(entry.high),
                }
    return None


def _load_average() -> dict[str, float] | None:
    getloadavg = getattr(os, "getloadavg", None)
    if getloadavg is None:
        return None
    try:
        one, five, fifteen = getloadavg()
    except OSError:
        return None
    return {"1m": round(one, 2), "5m": round(five, 2), "15m": round(fifteen, 2)}


def _disk() -> dict[str, Any]:
    path = os.path.abspath(os.sep)
    try:
        usage = psutil.disk_usage(path)
    except OSError:
        usage = psutil.disk_usage(os.getcwd())
        path = os.getcwd()
    return {
        "path": path,
        "total": usage.total,
        "used": usage.used,
        "free": usage.free,
        "percent": _safe_float(usage.percent),
    }


def _network() -> dict[str, Any]:
    counters = psutil.net_io_counters()
    return {
        "bytes_sent": counters.bytes_sent,
        "bytes_recv": counters.bytes_recv,
        "packets_sent": counters.packets_sent,
        "packets_recv": counters.packets_recv,
        "errors_in": counters.errin,
        "errors_out": counters.errout,
        "drops_in": counters.dropin,
        "drops_out": counters.dropout,
    }


def read_metrics(args: dict[str, Any] | None = None) -> dict[str, Any]:
    args = args or {}
    memory = psutil.virtual_memory()
    swap = psutil.swap_memory()
    return {
        "ts": _iso_now(),
        "host": {
            "hostname": platform.node(),
            "platform": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
            "python": platform.python_version(),
            "boot_time": datetime.fromtimestamp(psutil.boot_time(), UTC)
            .isoformat(timespec="seconds")
            .replace("+00:00", "Z"),
        },
        "cpu": {
            "percent": _safe_float(psutil.cpu_percent(interval=None)),
            "cores_physical": psutil.cpu_count(logical=False),
            "cores_logical": psutil.cpu_count(logical=True),
            "load": _load_average(),
        },
        "memory": {
            "total": memory.total,
            "available": memory.available,
            "used": memory.used,
            "percent": _safe_float(memory.percent),
        },
        "swap": {
            "total": swap.total,
            "used": swap.used,
            "free": swap.free,
            "percent": _safe_float(swap.percent),
        },
        "disk": _disk(),
        "network": _network(),
        "battery": _battery(),
        "temperature": _temperature(),
        "process_count": len(psutil.pids()),
        "uptime_s": int(time.time() - psutil.boot_time()),
    }


def list_processes(args: dict[str, Any] | None = None) -> dict[str, Any]:
    args = args or {}
    limit = args.get("limit", 10)
    if not isinstance(limit, int) or not 1 <= limit <= 50:
        raise ExecutorError("SCHEMA_VALIDATION_FAILED", "limit must be an integer from 1 to 50")
    sort_by = args.get("sort_by", "cpu")
    if sort_by not in {"cpu", "memory"}:
        raise ExecutorError("SCHEMA_VALIDATION_FAILED", "sort_by must be 'cpu' or 'memory'")

    rows: list[dict[str, Any]] = []
    for proc in psutil.process_iter(
        ["pid", "name", "username", "status", "cpu_percent", "memory_percent", "create_time"]
    ):
        try:
            info = proc.info
            rows.append(
                {
                    "pid": info["pid"],
                    "name": info["name"] or "unknown",
                    "username": info["username"],
                    "status": info["status"],
                    "cpu_percent": _safe_float(info["cpu_percent"]),
                    "memory_percent": _safe_float(info["memory_percent"]),
                    "created_at": (
                        datetime.fromtimestamp(info["create_time"], UTC)
                        .isoformat(timespec="seconds")
                        .replace("+00:00", "Z")
                        if info["create_time"]
                        else None
                    ),
                }
            )
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue
        except (KeyError, TypeError, ValueError):
            continue

    key = "cpu_percent" if sort_by == "cpu" else "memory_percent"
    rows.sort(key=lambda row: row.get(key) or 0, reverse=True)
    return {"processes": rows[:limit], "total": len(rows), "sort_by": sort_by}
