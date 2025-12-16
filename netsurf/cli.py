"""Netsurf CLI - Production-grade, CLI-first autonomous web agent.

This is the main entry point for the netsurf command-line interface.
"""

import typer
from rich.console import Console
from rich.panel import Panel
import json

from . import __version__
from .commands import browser, config, memory, logs
from .core.config import init_config, config_exists, load_config, get_config_path
from .core.browser import check_browser_status, discover_browsers
from .core.logging import start_run, end_run, log_event, get_logs_dir
from .core.memory import get_memory_dir
from .agent.planner import create_plan, format_plan_as_json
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
        
        # Reinitialize?
        reinit = typer.confirm("Reinitialize with default configuration?", default=False)
        if not reinit:
            console.print("[dim]Initialization skipped[/dim]")
            raise typer.Exit()
    
    # Create config
    created = init_config()
    console.print(f"[green]✓[/green] Configuration created at {get_config_path()}")
    
    # Create directories
    logs_dir = get_logs_dir()
    memory_dir = get_memory_dir()
    console.print(f"[green]✓[/green] Logs directory: {logs_dir}")
    console.print(f"[green]✓[/green] Memory directory: {memory_dir}")
    
    # Show discovered browsers
    browsers = discover_browsers()
    available = [b.name for b in browsers if b.is_available]
    
    if available:
        console.print(f"[green]✓[/green] Found browsers: {', '.join(available)}")
    else:
        console.print("[yellow]⚠[/yellow] No supported browsers found")
    
    console.print("\n[bold green]Initialization complete![/bold green]")
    console.print("\nNext steps:")
    console.print("  1. Configure LLM backend: [cyan]netsurf config llm-backend <name>[/cyan]")
    console.print("  2. Set API key: [cyan]netsurf config api-key <key>[/cyan]")
    console.print("  3. Run the agent: [cyan]netsurf run \"<goal>\"[/cyan]")


@app.command()
def check(
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show detailed status"),
):
    """Verify system status: browsers, LLM connectivity, paths, permissions."""
    console.print("[bold]System Status Check[/bold]\n")
    
    issues = []
    
    # Check configuration
    if config_exists():
        console.print("[green]✓[/green] Configuration file exists")
        if verbose:
            console.print(f"  [dim]{get_config_path()}[/dim]")
    else:
        console.print("[red]✗[/red] Configuration not found")
        issues.append("Run 'netsurf init' to create configuration")
    
    # Check browsers
    browser_status = check_browser_status()
    available = browser_status.get("available", [])
    
    if available:
        console.print(f"[green]✓[/green] Browsers available: {', '.join(available)}")
    else:
        console.print("[red]✗[/red] No supported browsers found")
        issues.append("Install Chrome, Edge, Firefox, or Brave")
    
    if browser_status.get("default"):
        console.print(f"[green]✓[/green] Default browser: {browser_status['default']}")
    else:
        console.print("[yellow]⚠[/yellow] No default browser set")
        if available:
            issues.append(f"Run 'netsurf browser set {available[0]}' to set default")
    
    # Check LLM configuration
    cfg = load_config()
    llm = cfg.get("llm", {})
    
    if llm.get("backend"):
        console.print(f"[green]✓[/green] LLM backend: {llm['backend']}")
        
        backend = llm["backend"]
        if backend in ["groq", "openrouter"]:
            if llm.get("api_key"):
                masked = llm["api_key"][:4] + "..." + llm["api_key"][-4:] if len(llm.get("api_key", "")) > 8 else "***"
                console.print(f"[green]✓[/green] API key configured ({masked})")
            else:
                console.print("[red]✗[/red] API key not set")
                issues.append(f"Run 'netsurf config api-key <key>' to set API key")
        
        if verbose:
            if llm.get("planner_model"):
                console.print(f"  [dim]Planner model: {llm['planner_model']}[/dim]")
            if llm.get("analyzer_model"):
                console.print(f"  [dim]Analyzer model: {llm['analyzer_model']}[/dim]")
    else:
        console.print("[yellow]⚠[/yellow] LLM backend not configured")
        issues.append("Run 'netsurf config llm-backend <name>' to set backend")
    
    # Check directories
    if verbose:
        console.print(f"\n[bold]Directories:[/bold]")
        console.print(f"  Config: {get_config_path().parent}")
        console.print(f"  Logs: {get_logs_dir()}")
        console.print(f"  Memory: {get_memory_dir()}")
    
    # Summary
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
        title="netsurf agent",
        border_style="cyan",
    ))
    
    console.print("[yellow]⚠[/yellow] Agent execution is currently a stub\n")
    
    def on_progress(phase: str, data: dict):
        """Progress callback for visual feedback."""
        if phase == "started":
            console.print(f"[cyan]▶[/cyan] Run started: {data.get('run_id')}")
        elif phase == "planning":
            console.print("[cyan]▶[/cyan] Phase: Planning...")
        elif phase == "executing":
            console.print("[cyan]▶[/cyan] Phase: Executing...")
        elif phase == "verifying":
            console.print("[cyan]▶[/cyan] Phase: Verifying...")
        elif phase == "completed":
            console.print("[green]✓[/green] Run completed")
    
    result = run_agent(goal, on_progress=on_progress)
    
    console.print(f"\n[bold]Result:[/bold]")
    console.print(f"  Status: {result.get('status')}")
    console.print(f"  Run ID: {result.get('run_id')}")
    
    if result.get("status") == "error":
        console.print(f"  [red]Error: {result.get('error')}[/red]")


@app.command()
def plan(
    goal: str = typer.Argument(..., help="The goal to create a plan for"),
):
    """Run planner only and print structured JSON plan."""
    console.print(f"[bold]Planning for goal:[/bold] {goal}\n")
    console.print("[yellow]⚠[/yellow] Planner is currently a stub\n")
    
    run_id = start_run()
    
    try:
        plan_result = create_plan(goal)
        json_output = format_plan_as_json(plan_result)
        console.print(json_output)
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
    console.print("[yellow]⚠[/yellow] Analyzer is currently a stub\n")
    
    run_id = start_run()
    
    try:
        cap_map = analyze_url(url)
        json_output = format_capability_map_as_json(cap_map)
        console.print(json_output)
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
