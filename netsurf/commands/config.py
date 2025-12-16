"""Configuration commands for netsurf CLI."""

from typing import Optional

import typer
from rich.console import Console
from rich.syntax import Syntax
import yaml

from ..core.config import (
    load_config,
    set_config_value,
    get_config_value,
)


app = typer.Typer(help="Configuration commands")
console = Console()


# Valid LLM backends
VALID_BACKENDS = ["groq", "openrouter", "ollama", "llama_cpp"]

# Valid VRAM modes  
VALID_VRAM_MODES = ["low", "medium", "high", "auto"]


@app.command("show")
def config_show():
    """Display current configuration."""
    config = load_config()
    yaml_str = yaml.dump(config, default_flow_style=False, sort_keys=False)
    syntax = Syntax(yaml_str, "yaml", theme="monokai", line_numbers=False)
    console.print(syntax)


@app.command("llm-backend")
def config_llm_backend(
    name: str = typer.Argument(..., help=f"LLM backend name ({', '.join(VALID_BACKENDS)})")
):
    """Set the LLM backend."""
    if name not in VALID_BACKENDS:
        console.print(f"[red]✗[/red] Invalid backend: {name}")
        console.print(f"Valid backends: {', '.join(VALID_BACKENDS)}")
        raise typer.Exit(1)
    
    set_config_value("llm.backend", name)
    console.print(f"[green]✓[/green] LLM backend set to [cyan]{name}[/cyan]")


@app.command("api-key")
def config_api_key(
    key: str = typer.Argument(..., help="API key for the LLM service")
):
    """Set the API key for LLM services."""
    # Mask the key for display
    masked = key[:4] + "..." + key[-4:] if len(key) > 8 else "***"
    
    set_config_value("llm.api_key", key)
    console.print(f"[green]✓[/green] API key set ({masked})")


@app.command("ollama-host")
def config_ollama_host(
    addr: str = typer.Argument(..., help="Ollama host address (e.g., http://localhost:11434)")
):
    """Set the Ollama host address."""
    set_config_value("llm.ollama_host", addr)
    console.print(f"[green]✓[/green] Ollama host set to [cyan]{addr}[/cyan]")


@app.command("llama-cpp-bin")
def config_llama_cpp_bin(
    path: str = typer.Argument(..., help="Path to llama.cpp binary")
):
    """Set the llama.cpp binary path."""
    set_config_value("llm.llama_cpp_bin", path)
    console.print(f"[green]✓[/green] llama.cpp binary path set to [cyan]{path}[/cyan]")


@app.command("llama-cpp-model")
def config_llama_cpp_model(
    path: str = typer.Argument(..., help="Path to llama.cpp model file")
):
    """Set the llama.cpp model file path."""
    set_config_value("llm.llama_cpp_model", path)
    console.print(f"[green]✓[/green] llama.cpp model path set to [cyan]{path}[/cyan]")


@app.command("planner-model")
def config_planner_model(
    name: str = typer.Argument(..., help="Model name for the planner agent")
):
    """Set the planner model."""
    set_config_value("llm.planner_model", name)
    console.print(f"[green]✓[/green] Planner model set to [cyan]{name}[/cyan]")


@app.command("analyzer-model")
def config_analyzer_model(
    name: str = typer.Argument(..., help="Model name for the analyzer agent")
):
    """Set the analyzer model."""
    set_config_value("llm.analyzer_model", name)
    console.print(f"[green]✓[/green] Analyzer model set to [cyan]{name}[/cyan]")


@app.command("vram-mode")
def config_vram_mode(
    mode: str = typer.Argument(..., help=f"VRAM mode ({', '.join(VALID_VRAM_MODES)})")
):
    """Set the VRAM usage mode."""
    if mode not in VALID_VRAM_MODES:
        console.print(f"[red]✗[/red] Invalid VRAM mode: {mode}")
        console.print(f"Valid modes: {', '.join(VALID_VRAM_MODES)}")
        raise typer.Exit(1)
    
    set_config_value("llm.vram_mode", mode)
    console.print(f"[green]✓[/green] VRAM mode set to [cyan]{mode}[/cyan]")
