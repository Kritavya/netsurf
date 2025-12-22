"""Netsurf CLI - Production-grade, CLI-first autonomous web agent.

This is the main entry point for the netsurf command-line interface.
"""

import typer
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt, Confirm
import json

from . import __version__
from .commands import browser, config, memory, logs
from .core.config import init_config, config_exists, load_config, get_config_path
from .core.browser import (
    check_browser_status, discover_browsers, 
    set_consent_callback, set_choice_callback
)
from .core.logging import start_run, end_run, log_event, get_logs_dir
from .core.memory import get_memory_dir
from .agent.planner import create_plan, format_plan_as_json, format_plan_for_human
from .agent.analyzer import analyze_url, format_capability_map_as_json
from .agent.runner import run_agent, request_stop, is_running


# Create main app
app = typer.Typer(
    name="netsurf",
    help="Production-grade, CLI-first autonomous web agent",
    add_completion=False,
    no_args_is_help=True,
)

# Register subcommand groups
app.add_typer(browser.app, name="browser")
app.add_typer(config.app, name="config")
app.add_typer(memory.app, name="memory")
app.add_typer(logs.app, name="logs")

# Console for rich output
console = Console()


# Set up browser callbacks
def _browser_consent(message: str) -> bool:
    """Ask user for browser consent."""
    return Confirm.ask(f"[yellow]{message}[/yellow]")


def _browser_choice(message: str, options: list[str]) -> int:
    """Ask user to choose from options."""
    console.print(f"\n[yellow]{message}[/yellow]")
    for i, opt in enumerate(options):
        console.print(f"  [{i}] {opt}")
    try:
        choice = Prompt.ask("Choose", default="0")
        return int(choice)
    except ValueError:
        return 0


# Register browser callbacks
set_consent_callback(_browser_consent)
set_choice_callback(_browser_choice)


def version_callback(value: bool):
    """Print version and exit."""
    if value:
        console.print(f"netsurf version {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(
        None,
        "--version",
        "-v",
        callback=version_callback,
        is_eager=True,
        help="Show version and exit",
    ),
):
    """Netsurf - Production-grade, CLI-first autonomous web agent."""
    pass


@app.command()
def init():
    """Initialize netsurf for first-run setup."""
    console.print(Panel.fit(
        "[bold cyan]netsurf[/bold cyan] - Autonomous Web Agent",
        subtitle=f"v{__version__}",
    ))
    
    if config_exists():
        console.print("[yellow]⚠[/yellow] Configuration already exists")
        console.print(f"  Config: {get_config_path()}")
        
        reinit = typer.confirm("Reinitialize with default configuration?", default=False)
        if not reinit:
            console.print("[dim]Initialization skipped[/dim]")
            raise typer.Exit()
    
    init_config()
    console.print(f"[green]✓[/green] Configuration created at {get_config_path()}")
    
    logs_dir = get_logs_dir()
    memory_dir = get_memory_dir()
    console.print(f"[green]✓[/green] Logs directory: {logs_dir}")
    console.print(f"[green]✓[/green] Memory directory: {memory_dir}")
    
    browsers = discover_browsers()
    available = [b.name for b in browsers if b.is_available]
    
    if available:
        console.print(f"[green]✓[/green] Found browsers: {', '.join(available)}")
    else:
        console.print("[yellow]⚠[/yellow] No supported browsers found")
    
    console.print("\n[bold green]Initialization complete![/bold green]")
    console.print("\nNext steps:")
    console.print("  1. Configure LLM backend: [cyan]netsurf config llm-backend groq[/cyan]")
    console.print("  2. Set API key: [cyan]netsurf config api-key <key>[/cyan]")
    console.print("  3. Run the agent: [cyan]netsurf run \"<goal>\"[/cyan]")


@app.command()
def check(
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show detailed status"),
):
    """Verify system status: browsers, LLM connectivity, paths, permissions."""
    console.print("[bold]System Status Check[/bold]\n")
    
    issues = []
    
    if config_exists():
        console.print("[green]✓[/green] Configuration file exists")
        if verbose:
            console.print(f"  [dim]{get_config_path()}[/dim]")
    else:
        console.print("[red]✗[/red] Configuration not found")
        issues.append("Run 'netsurf init' to create configuration")
    
    browser_status = check_browser_status()
    available = browser_status.get("available", [])
    
    if available:
        console.print(f"[green]✓[/green] Browsers available: {', '.join(available)}")
    else:
        console.print("[red]✗[/red] No supported browsers found")
        issues.append("Install Chrome, Edge, or Brave")
    
    if browser_status.get("default"):
        console.print(f"[green]✓[/green] Default browser: {browser_status['default']}")
    else:
        console.print("[yellow]⚠[/yellow] No default browser set")
        if available:
            issues.append(f"Run 'netsurf browser set {available[0]}' to set default")
    
    cfg = load_config()
    llm = cfg.get("llm", {})
    
    if llm.get("backend"):
        console.print(f"[green]✓[/green] LLM backend: {llm['backend']}")
        
        backend = llm["backend"]
        if backend in ["groq", "openrouter"]:
            api_keys = llm.get("api_keys", {})
            if api_keys.get(backend):
                key = api_keys[backend]
                masked = key[:4] + "..." + key[-4:] if len(key) > 8 else "***"
                console.print(f"[green]✓[/green] API key configured ({masked})")
            else:
                console.print("[red]✗[/red] API key not set")
                issues.append(f"Run 'netsurf config api-key <key>' to set API key")
    else:
        console.print("[yellow]⚠[/yellow] LLM backend not configured")
        issues.append("Run 'netsurf config llm-backend groq' to set backend")
    
    if verbose:
        console.print(f"\n[bold]Directories:[/bold]")
        console.print(f"  Config: {get_config_path().parent}")
        console.print(f"  Logs: {get_logs_dir()}")
        console.print(f"  Memory: {get_memory_dir()}")
    
    if issues:
        console.print(f"\n[yellow]Found {len(issues)} issue(s):[/yellow]")
        for issue in issues:
            console.print(f"  • {issue}")
    else:
        console.print("\n[bold green]All checks passed![/bold green]")


@app.command()
def run(
    goal: str = typer.Argument(..., help="The goal for the agent to achieve"),
):
    """Run the full agent loop (Plan → Act → Verify)."""
    console.print(Panel.fit(
        f"[bold]Goal:[/bold] {goal}",
        title="🤖 netsurf agent",
        border_style="cyan",
    ))
    
    # Callbacks for user interaction
    def on_status(message: str):
        """Display status updates."""
        console.print(message)
    
    def on_input(prompt: str) -> str:
        """Get user input."""
        return Prompt.ask(f"[cyan]{prompt}[/cyan]")
    
    def on_confirm(prompt: str) -> bool:
        """Get user confirmation."""
        return Confirm.ask(prompt)
    
    # Run the agent
    result = run_agent(
        goal,
        on_status=on_status,
        on_input=on_input,
        on_confirm=on_confirm,
    )
    
    # Show result
    console.print("\n" + "─" * 50)
    console.print(f"[bold]Result:[/bold] {result.get('status', 'unknown')}")
    console.print(f"[bold]Run ID:[/bold] {result.get('run_id', 'N/A')}")
    
    if result.get("status") == "error":
        console.print(f"[red]Error: {result.get('error')}[/red]")
    elif result.get("execution"):
        exec_info = result["execution"]
        console.print(f"[bold]Steps:[/bold] {exec_info.get('steps_succeeded', 0)}/{exec_info.get('steps_executed', 0)} succeeded")


@app.command()
def plan(
    goal: str = typer.Argument(..., help="The goal to create a plan for"),
):
    """Run planner only and print structured plan."""
    console.print(f"[bold]Planning for goal:[/bold] {goal}\n")
    
    run_id = start_run()
    
    try:
        plan_result = create_plan(goal)
        
        # Show human-readable format
        console.print(format_plan_for_human(plan_result))
        
        # Also show JSON if verbose
        console.print("\n[dim]JSON output:[/dim]")
        console.print(format_plan_as_json(plan_result))
        
        end_run("completed")
    except Exception as e:
        end_run("error", str(e))
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(1)


@app.command()
def analyze(
    url: str = typer.Argument(..., help="The URL to analyze"),
):
    """Run analyzer only and print capability map."""
    console.print(f"[bold]Analyzing:[/bold] {url}\n")
    
    run_id = start_run()
    
    try:
        cap_map = analyze_url(url)
        
        # Check for errors
        if cap_map.get("status") == "error":
            console.print(f"[red]Error: {cap_map.get('error')}[/red]")
            end_run("error", cap_map.get("error"))
            raise typer.Exit(1)
        
        # Show summary first
        page_info = cap_map.get("page_info", {})
        console.print(f"[green]✓[/green] Page: {page_info.get('title', 'Unknown')}")
        console.print(f"[green]✓[/green] Domain: {page_info.get('domain', 'Unknown')}")
        
        caps = cap_map.get("capabilities", {})
        nav = caps.get("navigation", {})
        inter = caps.get("interactions", {})
        
        console.print(f"\n[bold]Capabilities:[/bold]")
        console.print(f"  Links: {len(nav.get('links', []))}")
        console.print(f"  Buttons: {len(nav.get('buttons', []))}")
        console.print(f"  Forms: {len(nav.get('forms', []))}")
        console.print(f"  Inputs: {len(inter.get('inputs', []))}")
        
        if cap_map.get("is_dynamic"):
            console.print("\n[yellow]⚠ Dynamic page (SPA) detected[/yellow]")
        
        # Full JSON
        console.print("\n[dim]Full JSON:[/dim]")
        console.print(format_capability_map_as_json(cap_map))
        
        end_run("completed")
    except Exception as e:
        end_run("error", str(e))
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(1)


@app.command()
def stop():
    """Interrupt running agent safely."""
    if is_running():
        if request_stop():
            console.print("[green]✓[/green] Stop requested - agent will halt at next safe point")
        else:
            console.print("[yellow]Could not request stop[/yellow]")
    else:
        console.print("[dim]No agent run in progress[/dim]")


if __name__ == "__main__":
    app()
