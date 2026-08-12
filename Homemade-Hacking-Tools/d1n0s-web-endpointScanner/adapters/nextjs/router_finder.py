# D1n0 🦖
# Pre-OSCP | Creado con ayuda de IA

from pathlib import Path
from typing import List, NamedTuple

from adapters.nextjs import config


class RouterRoot(NamedTuple):
    path: Path
    router_type: str  # "app" | "pages"


def _is_ignored(path: Path) -> bool:
    return any(part in config.IGNORED_DIRS for part in path.parts)


def find_router_roots(project_root: Path) -> List[RouterRoot]:
    """Busca todas las carpetas app/api y pages/api bajo project_root, a cualquier profundidad
    (cubre monorepos y el prefijo src/), ignorando node_modules/.next/.git."""
    roots = []
    for marker, router_type in (
        (config.APP_ROUTER_MARKER, "app"),
        (config.PAGES_ROUTER_MARKER, "pages"),
    ):
        for match in project_root.rglob(marker):
            if match.is_dir() and not _is_ignored(match):
                roots.append(RouterRoot(match, router_type))
    return roots
