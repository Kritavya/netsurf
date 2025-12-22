"""Configuration management for netsurf."""

import os
from pathlib import Path
from typing import Any, Optional

import yaml


def get_config_dir() -> Path:
    """Get the netsurf configuration directory."""
    config_dir = Path.home() / ".netsurf"
    config_dir.mkdir(parents=True, exist_ok=True)
    return config_dir


def get_config_path() -> Path:
    """Get the path to the config file."""
    return get_config_dir() / "config.yaml"


def get_default_config() -> dict[str, Any]:
    """Return the default configuration."""
    return {
        "version": "0.1.0",
        "llm": {
            "backend": None,  # groq, openrouter, ollama, llama_cpp
            "api_keys": {},   # Per-backend API keys: {"groq": "key1", "openrouter": "key2"}
            "ollama_host": "http://localhost:11434",
            "llama_cpp_bin": None,
            "llama_cpp_model": None,
            "planner_model": None,
            "analyzer_model": None,
            "vram_mode": "auto",  # low, medium, high, auto
        },
        "browser": {
            "default": None,
            "remote_port": 9222,
        },
        "agent": {
            "max_steps": 50,
            "timeout": 300,
        },
    }


def load_config() -> dict[str, Any]:
    """Load configuration from file, or return defaults if not found."""
    config_path = get_config_path()
    if config_path.exists():
        with open(config_path, "r", encoding="utf-8") as f:
            config = yaml.safe_load(f)
            if config is None:
                return get_default_config()
            # Migrate old config: api_key -> api_keys
            if "llm" in config and "api_key" in config["llm"]:
                old_key = config["llm"].pop("api_key")
                if old_key and "api_keys" not in config["llm"]:
                    config["llm"]["api_keys"] = {}
                    backend = config["llm"].get("backend")
                    if backend:
                        config["llm"]["api_keys"][backend] = old_key
            if "llm" in config and "api_keys" not in config["llm"]:
                config["llm"]["api_keys"] = {}
            return config
    return get_default_config()


def save_config(config: dict[str, Any]) -> None:
    """Save configuration to file."""
    config_path = get_config_path()
    with open(config_path, "w", encoding="utf-8") as f:
        yaml.dump(config, f, default_flow_style=False, sort_keys=False)


def get_config_value(key: str) -> Optional[Any]:
    """Get a configuration value by dot-separated key path."""
    config = load_config()
    keys = key.split(".")
    value = config
    for k in keys:
        if isinstance(value, dict) and k in value:
            value = value[k]
        else:
            return None
    return value


def set_config_value(key: str, value: Any) -> None:
    """Set a configuration value by dot-separated key path."""
    config = load_config()
    keys = key.split(".")
    
    # Navigate to parent
    target = config
    for k in keys[:-1]:
        if k not in target:
            target[k] = {}
        target = target[k]
    
    # Set the value
    target[keys[-1]] = value
    save_config(config)


def get_api_key_for_backend(backend: Optional[str] = None) -> Optional[str]:
    """Get API key for a specific backend, or current backend if not specified."""
    if backend is None:
        backend = get_config_value("llm.backend")
    if backend is None:
        return None
    api_keys = get_config_value("llm.api_keys") or {}
    return api_keys.get(backend)


def set_api_key_for_backend(backend: str, key: str) -> None:
    """Set API key for a specific backend."""
    config = load_config()
    if "llm" not in config:
        config["llm"] = {}
    if "api_keys" not in config["llm"]:
        config["llm"]["api_keys"] = {}
    config["llm"]["api_keys"][backend] = key
    save_config(config)


def remove_api_key_for_backend(backend: str) -> bool:
    """Remove API key for a specific backend. Returns True if removed."""
    config = load_config()
    api_keys = config.get("llm", {}).get("api_keys", {})
    if backend in api_keys:
        del api_keys[backend]
        save_config(config)
        return True
    return False


def init_config() -> bool:
    """Initialize configuration file. Returns True if created, False if exists."""
    config_path = get_config_path()
    if config_path.exists():
        return False
    
    save_config(get_default_config())
    return True


def config_exists() -> bool:
    """Check if configuration file exists."""
    return get_config_path().exists()
