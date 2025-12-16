"""Memory commands for netsurf CLI."""

from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from ..core.memory import list_memories, clear_memories, memory_count


app = typer.Typer(help="Memory management commands")
console = Console()


@app.command("list")
def memory_list(
    limit: int = typer.Option(50, "--limit", "-n", help="Maximum entries to show"),
):
    """List stored memories."""
    memories = list_memories(limit=limit)
    
    if not memories:
        console.print("[dim]No memories stored[/dim]")
        return
    
    table = Table(title=f"Stored Memories ({len(memories)} entries)")
    table.add_column("ID", style="cyan", width=12)
    table.add_column("Type", style="yellow", width=10)
    table.add_column("Content", style="white", max_width=50)
    table.add_column("Timestamp", style="dim", width=20)
    
    for mem in memories:
        content = mem.get("content", "")
        if len(content) > 50:
            content = content[:47] + "..."
        
        table.add_row(
            mem.get("id", "?"),
            mem.get("type", "?"),
            content,
            mem.get("timestamp", "?")[:19],  # Trim microseconds
        )
    
    console.print(table)


@app.command("clear")
def memory_clear(
    all: bool = typer.Option(False, "--all", "-a", help="Clear all memories"),
    memory_type: Optional[str] = typer.Option(None, "--type", "-t", help="Clear only specific type"),
):
    """Clear stored memories."""
    if not all and memory_type is None:
        # Default: clear general memories
        count = clear_memories("general")
        console.print(f"[green]✓[/green] Cleared {count} general memories")
    elif all:
        count = clear_memories(None)
        console.print(f"[green]✓[/green] Cleared all {count} memories")
    else:
        count = clear_memories(memory_type)
        console.print(f"[green]✓[/green] Cleared {count} '{memory_type}' memories")
