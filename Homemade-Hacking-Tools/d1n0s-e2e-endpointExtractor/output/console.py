# D1n0 🦖
# Pre-OSCP | Creado con ayuda de IA

from pathlib import Path

from rich import box
from rich.console import Console
from rich.markup import escape
from rich.panel import Panel
from rich.table import Table

console = Console()


def banner(project_root: str):
    console.print(Panel(
        f"[bold white]d1n0s-e2e-endpointExtractor[/bold white]\n"
        f"[dim]Extrae endpoints referenciados en código de test (Playwright/BDD)[/dim]\n\n"
        f"[green]Proyecto:[/green] [bold]{escape(project_root)}[/bold]",
        border_style="bright_blue",
        expand=False,
    ))
    console.print()


def section(name: str):
    console.rule(f"[bold bright_blue]{escape(name.upper())}[/bold bright_blue]")
    console.print()


def info(msg: str):
    console.print(f"[cyan][*][/cyan] {escape(msg)}")


def success(msg: str):
    console.print(f"[green][+][/green] {escape(msg)}")


def warning(msg: str):
    console.print(f"[yellow][!][/yellow] {escape(msg)}")


def _rel(path_str: str, project_root: Path) -> str:
    try:
        return str(Path(path_str).relative_to(project_root))
    except ValueError:
        return path_str


def print_base_urls(base_urls: list, project_root: Path):
    if not base_urls:
        info("No se ha encontrado baseURL en ningún playwright*.config.*")
        return
    for b in base_urls:
        info(f"baseURL={b['base_url']}  ({_rel(b['file'], project_root)}:{b['line']})")
    console.print()


def print_endpoints_table(hits: list, project_root: Path):
    if not hits:
        warning("No se han encontrado llamadas a endpoints.")
        return

    table = Table(
        title=f"Endpoints referenciados ({len(hits)} ocurrencias)",
        box=box.SIMPLE_HEAD,
        border_style="dim",
        header_style="bold bright_blue",
        show_lines=False,
    )
    for col in ("Tipo", "Método", "URL/Path", "Fichero:Línea"):
        table.add_column(col, overflow="fold")

    for h in sorted(hits, key=lambda x: x["url"]):
        table.add_row(
            escape(h["kind"]),
            escape(h["method"]),
            escape(h["url"]),
            escape(f"{_rel(h['file'], project_root)}:{h['line']}"),
        )
    console.print(table)
    console.print()
