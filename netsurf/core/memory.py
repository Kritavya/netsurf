"""File-based memory storage for netsurf."""

import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from .config import get_config_dir


def get_memory_dir() -> Path:
    """Get the memory storage directory."""
    memory_dir = get_config_dir() / "memory"
    memory_dir.mkdir(parents=True, exist_ok=True)
    return memory_dir


def get_memory_file() -> Path:
    """Get the main memory file."""
    return get_memory_dir() / "memories.jsonl"


def store_memory(
    content: str,
    memory_type: str = "general",
    metadata: Optional[dict[str, Any]] = None,
) -> str:
    """Store a memory entry. Returns the memory ID."""
    memory_id = uuid.uuid4().hex[:12]
    
    entry = {
        "id": memory_id,
        "type": memory_type,
        "content": content,
        "timestamp": datetime.now().isoformat(),
        "metadata": metadata or {},
    }
    
    memory_file = get_memory_file()
    with open(memory_file, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
    
    return memory_id


def list_memories(
    memory_type: Optional[str] = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """List stored memories, optionally filtered by type."""
    memory_file = get_memory_file()
    memories = []
    
    if not memory_file.exists():
        return memories
    
    with open(memory_file, "r", encoding="utf-8") as f:
        for line in f:
            try:
                entry = json.loads(line.strip())
                if memory_type is None or entry.get("type") == memory_type:
                    memories.append(entry)
            except json.JSONDecodeError:
                continue
    
    return memories[-limit:]


def get_memory(memory_id: str) -> Optional[dict[str, Any]]:
    """Get a specific memory by ID."""
    memory_file = get_memory_file()
    
    if not memory_file.exists():
        return None
    
    with open(memory_file, "r", encoding="utf-8") as f:
        for line in f:
            try:
                entry = json.loads(line.strip())
                if entry.get("id") == memory_id:
                    return entry
            except json.JSONDecodeError:
                continue
    
    return None


def clear_memories(memory_type: Optional[str] = None) -> int:
    """Clear memories. If memory_type is None, clears all. Returns count cleared."""
    memory_file = get_memory_file()
    
    if not memory_file.exists():
        return 0
    
    if memory_type is None:
        # Clear all memories
        with open(memory_file, "r", encoding="utf-8") as f:
            count = sum(1 for _ in f)
        memory_file.unlink()
        return count
    
    # Clear only specific type
    kept = []
    cleared = 0
    
    with open(memory_file, "r", encoding="utf-8") as f:
        for line in f:
            try:
                entry = json.loads(line.strip())
                if entry.get("type") == memory_type:
                    cleared += 1
                else:
                    kept.append(line)
            except json.JSONDecodeError:
                kept.append(line)
    
    with open(memory_file, "w", encoding="utf-8") as f:
        f.writelines(kept)
    
    return cleared


def memory_count() -> int:
    """Get total count of stored memories."""
    memory_file = get_memory_file()
    
    if not memory_file.exists():
        return 0
    
    with open(memory_file, "r", encoding="utf-8") as f:
        return sum(1 for _ in f)
