"""Structured logging for netsurf with run ID tracking."""

import json
import logging
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from .config import get_config_dir


# Global run state
_current_run_id: Optional[str] = None
_current_run_start: Optional[datetime] = None


def get_logs_dir() -> Path:
    """Get the logs directory."""
    logs_dir = get_config_dir() / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    return logs_dir


def generate_run_id() -> str:
    """Generate a unique run ID."""
    return uuid.uuid4().hex[:12]


def get_current_run_id() -> Optional[str]:
    """Get the current run ID."""
    return _current_run_id


def start_run() -> str:
    """Start a new run and return the run ID."""
    global _current_run_id, _current_run_start
    _current_run_id = generate_run_id()
    _current_run_start = datetime.now()
    
    # Create initial log entry
    log_entry = {
        "run_id": _current_run_id,
        "event": "run_started",
        "timestamp": _current_run_start.isoformat(),
        "status": "running",
    }
    _write_log_entry(log_entry)
    
    return _current_run_id


def end_run(status: str = "completed", error: Optional[str] = None) -> None:
    """End the current run."""
    global _current_run_id, _current_run_start
    
    if _current_run_id is None:
        return
    
    log_entry = {
        "run_id": _current_run_id,
        "event": "run_ended",
        "timestamp": datetime.now().isoformat(),
        "status": status,
        "duration_seconds": (datetime.now() - _current_run_start).total_seconds() if _current_run_start else 0,
    }
    
    if error:
        log_entry["error"] = error
    
    _write_log_entry(log_entry)
    
    _current_run_id = None
    _current_run_start = None


def log_event(event: str, data: Optional[dict[str, Any]] = None) -> None:
    """Log an event for the current run."""
    log_entry = {
        "run_id": _current_run_id or "no_run",
        "event": event,
        "timestamp": datetime.now().isoformat(),
    }
    
    if data:
        log_entry["data"] = data
    
    _write_log_entry(log_entry)


def _write_log_entry(entry: dict[str, Any]) -> None:
    """Write a log entry to the log file."""
    log_file = get_logs_dir() / "netsurf.jsonl"
    with open(log_file, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")


def get_all_runs() -> list[dict[str, Any]]:
    """Get all run entries from logs."""
    log_file = get_logs_dir() / "netsurf.jsonl"
    runs = []
    
    if not log_file.exists():
        return runs
    
    run_data: dict[str, dict[str, Any]] = {}
    
    with open(log_file, "r", encoding="utf-8") as f:
        for line in f:
            try:
                entry = json.loads(line.strip())
                run_id = entry.get("run_id")
                if run_id and run_id != "no_run":
                    if run_id not in run_data:
                        run_data[run_id] = {
                            "run_id": run_id,
                            "started": None,
                            "ended": None,
                            "status": "unknown",
                        }
                    
                    if entry.get("event") == "run_started":
                        run_data[run_id]["started"] = entry.get("timestamp")
                        run_data[run_id]["status"] = "running"
                    elif entry.get("event") == "run_ended":
                        run_data[run_id]["ended"] = entry.get("timestamp")
                        run_data[run_id]["status"] = entry.get("status", "completed")
                        run_data[run_id]["duration"] = entry.get("duration_seconds")
                        if entry.get("error"):
                            run_data[run_id]["error"] = entry.get("error")
            except json.JSONDecodeError:
                continue
    
    return list(run_data.values())


def get_run_logs(run_id: str) -> list[dict[str, Any]]:
    """Get all log entries for a specific run."""
    log_file = get_logs_dir() / "netsurf.jsonl"
    entries = []
    
    if not log_file.exists():
        return entries
    
    with open(log_file, "r", encoding="utf-8") as f:
        for line in f:
            try:
                entry = json.loads(line.strip())
                if entry.get("run_id") == run_id:
                    entries.append(entry)
            except json.JSONDecodeError:
                continue
    
    return entries


def get_last_run_id() -> Optional[str]:
    """Get the most recent run ID."""
    runs = get_all_runs()
    if not runs:
        return None
    
    # Sort by started timestamp descending
    sorted_runs = sorted(
        [r for r in runs if r.get("started")],
        key=lambda r: r.get("started", ""),
        reverse=True,
    )
    
    return sorted_runs[0]["run_id"] if sorted_runs else None


def get_recent_logs(limit: int = 50) -> list[dict[str, Any]]:
    """Get the most recent log entries."""
    log_file = get_logs_dir() / "netsurf.jsonl"
    entries = []
    
    if not log_file.exists():
        return entries
    
    with open(log_file, "r", encoding="utf-8") as f:
        for line in f:
            try:
                entry = json.loads(line.strip())
                entries.append(entry)
            except json.JSONDecodeError:
                continue
    
    return entries[-limit:]
