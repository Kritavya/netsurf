"""Browser management commands for netsurf CLI."""

import typer
from rich.console import Console
from rich.table import Table

from ..core.browser import (
    discover_browsers,
    get_default_browser,
    set_default_browser,
    connect_to_browser,
)


app = typer.Typer(help="Browser management commands")
console = Console()


@app.command("list")
def browser_list():
    """List discovered browsers on the system."""
    browsers = discover_browsers()
    default = get_default_browser()
    
    table = Table(title="Discovered Browsers")
    table.add_column("Browser", style="cyan")
    table.add_column("Status", style="green")
    table.add_column("Default", style="yellow")
    table.add_column("Path", style="dim")
    
    for browser in browsers:
        status = "✓ Available" if browser.is_available else "✗ Not Found"
        status_style = "green" if browser.is_available else "red"
        is_default = "★" if browser.name == default else ""
        path = browser.path or "-"
        
        table.add_row(
            browser.name.capitalize(),
            f"[{status_style}]{status}[/{status_style}]",
            is_default,
            path,
        )
    
    console.print(table)


@app.command("set")
def browser_set(name: str = typer.Argument(..., help="Browser name to set as default")):
    """Set the default browser."""
    success = set_default_browser(name)
    
    if success:
        console.print(f"[green]✓[/green] Default browser set to [cyan]{name}[/cyan]")
    else:
        console.print(f"[red]✗[/red] Browser '{name}' not found or not available")
        console.print("\nAvailable browsers:")
        browsers = discover_browsers()
        for b in browsers:
            if b.is_available:
                console.print(f"  • {b.name}")
        raise typer.Exit(1)


@app.command("connect")
def browser_connect(
    port: int = typer.Option(..., "--port", "-p", help="Remote debugging port"),
):
    """Attach to an existing browser via remote debugging port."""
    result = connect_to_browser(port)
    
    console.print(f"[yellow]⚠[/yellow] Browser connection is a stub")
    console.print(f"[dim]Would connect to browser at localhost:{port}[/dim]")
    console.print(f"\n[green]✓[/green] Remote port saved to configuration")
