# D1n0 🦖
# Pre-OSCP | Creado con ayuda de IA

from pathlib import Path

from rich import box
from rich.console import Console
from rich.markup import escape
from rich.panel import Panel
from rich.table import Table
from rich.tree import Tree

console = Console()

_STATUS_STYLE = {
    "llamada externa / no resoluble": "bold red",
    "import no resuelto": "yellow",
    "parámetro no identificable": "yellow",
    "ciclo detectado": "dim",
    "profundidad máxima alcanzada": "dim",
    "sin más uso en este fichero": "dim",
}


def banner(project_root: str):
    console.print(Panel(
        f"[bold white]d1n0s-web-endpointScanner[/bold white]\n"
        f"[dim]Mapeo de endpoints + trazado de flujo de input, multi-framework[/dim]\n\n"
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


def error(msg: str):
    console.print(f"[red][x][/red] {escape(msg)}")


def _rel(path_str: str, project_root: Path) -> str:
    try:
        return str(Path(path_str).relative_to(project_root))
    except ValueError:
        return path_str


def print_endpoints_table(endpoints: list, project_root: Path):
    if not endpoints:
        warning("No se han encontrado endpoints.")
        return

    table = Table(
        title=f"Endpoints detectados ({len(endpoints)})",
        box=box.SIMPLE_HEAD,
        border_style="dim",
        header_style="bold bright_blue",
        show_lines=False,
    )
    for col in ("Router", "Métodos", "Ruta", "Din.", "Fichero"):
        table.add_column(col, overflow="fold")

    for e in sorted(endpoints, key=lambda x: x["route"]):
        table.add_row(
            escape(e["router"]),
            escape(",".join(e["methods"])),
            escape(e["route"]),
            "sí" if e["dynamic"] else "",
            escape(_rel(e["file"], project_root)),
        )
    console.print(table)
    console.print()


def _style_for_status(status: str) -> str:
    for key, style in _STATUS_STYLE.items():
        if status.startswith(key):
            return style
    return "white"


def _hop_label(hop: dict, project_root: Path) -> str:
    style = _style_for_status(hop["status"])
    file_label = escape(_rel(hop["file"], project_root))
    var = escape(hop["var"])
    status = escape(hop["status"])
    call = hop.get("call")
    if call:
        return f"[{style}]{file_label} :: {escape(call)}({var}) -> {status}[/{style}]"
    return f"[{style}]{file_label} :: {var} -> {status}[/{style}]"


def print_endpoint_flows(route: str, analysis: dict, project_root: Path):
    if not analysis["flows"]:
        info(f"{route}: sin fuentes de input detectadas")
        return

    for flow in analysis["flows"]:
        tree = Tree(
            f"[bold]{escape(route)}[/bold] — fuente: "
            f"[cyan]{escape(flow['source_var'])}[/cyan] ({escape(flow['source_kind'])})"
        )
        for path in flow["paths"]:
            branch = tree
            for hop in path:
                branch = branch.add(_hop_label(hop, project_root))
        console.print(tree)
        console.print()
