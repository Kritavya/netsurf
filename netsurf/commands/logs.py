"""Logs commands for netsurf CLI."""

from typing import Optional

import typer
from rich.console import Console
from rich.table import Table
from rich.syntax import Syntax
import json

from ..core.logging import (
    get_all_runs,
    get_run_logs,
    get_last_run_id,
    get_recent_logs,
)


app = typer.Typer(help="Log viewing commands")
console = Console()


@app.callback(invoke_without_command=True)
def logs_default(
    ctx: typer.Context,
    run: Optional[str] = typer.Option(None, "--run", "-r", help="Show logs for specific run ID"),
    last: bool = typer.Option(False, "--last", "-l", help="Show logs for the last run"),
    limit: int = typer.Option(50, "--limit", "-n", help="Maximum entries to show"),
):
    """View logs. Shows recent logs by default."""
    # If a subcommand was invoked, skip
    if ctx.invoked_subcommand is not None:
        return
    
    if last:
        # Show logs for the last run
        last_run = get_last_run_id()
        if not last_run:
            console.print("[dim]No runs found[/dim]")
            return
        _display_run_logs(last_run)
        
    elif run:
        # Show logs for specific run
        _display_run_logs(run)
        
    else:
        # Show recent logs (summary of runs)
        runs = get_all_runs()
        
        if not runs:
            console.print("[dim]No runs recorded[/dim]")
            return
        
        table = Table(title="Run History")
        table.add_column("Run ID", style="cyan", width=14)
        table.add_column("Started", style="white", width=20)
        table.add_column("Status", style="green", width=12)
        table.add_column("Duration", style="dim", width=10)
        
        # Sort by started time, most recent first
        sorted_runs = sorted(
            runs,
            key=lambda r: r.get("started", ""),
            reverse=True,
        )[:limit]
        
        for r in sorted_runs:
            status = r.get("status", "unknown")
            status_style = {
                "completed": "green",
                "running": "yellow",
                "stopped": "yellow",
                "error": "red",
            }.get(status, "white")
            
            duration = r.get("duration")
            duration_str = f"{duration:.1f}s" if duration else "-"
            
            started = r.get("started", "-")
            if started and started != "-":
                started = started[:19]  # Trim microseconds
            
            table.add_row(
                r.get("run_id", "?"),
                started,
                f"[{status_style}]{status}[/{status_style}]",
                duration_str,
            )
        
        console.print(table)
        console.print("\n[dim]Use 'netsurf logs --run <id>' to see detailed logs[/dim]")


def _display_run_logs(run_id: str):
    """Display detailed logs for a specific run."""
    logs = get_run_logs(run_id)
    
    if not logs:
        console.print(f"[yellow]No logs found for run {run_id}[/yellow]")
        return
    
    console.print(f"[bold]Logs for run: [cyan]{run_id}[/cyan][/bold]\n")
    
    for entry in logs:
        timestamp = entry.get("timestamp", "?")[:19]
        event = entry.get("event", "?")
        
        # Color-code events
        event_colors = {
            "run_started": "green",
            "run_ended": "green",
            "run_error": "red",
            "run_interrupted": "yellow",
            "stop_requested": "yellow",
        }
        color = event_colors.get(event, "white")
        
        console.print(f"[dim]{timestamp}[/dim] [{color}]{event}[/{color}]")
        
        # Show additional data if present
        if "data" in entry:
            data_str = json.dumps(entry["data"], indent=2)
            syntax = Syntax(data_str, "json", theme="monokai", line_numbers=False)
            console.print(syntax)
        
        if "error" in entry:
            console.print(f"  [red]Error: {entry['error']}[/red]")
