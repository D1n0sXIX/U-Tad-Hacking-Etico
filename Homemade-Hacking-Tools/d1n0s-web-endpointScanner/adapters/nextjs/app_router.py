# D1n0 🦖
# Pre-OSCP | Creado con ayuda de IA

from typing import List

from adapters.nextjs import config
from adapters.nextjs.router_finder import RouterRoot


def path_to_route(parts) -> str:
    """Convierte segmentos de carpeta en una ruta URL, descartando route groups '(nombre)'
    (agrupan ficheros pero no aparecen en la URL final)."""
    segments = [p for p in parts if not (p.startswith("(") and p.endswith(")"))]
    return "/api/" + "/".join(segments) if segments else "/api"


def _extract_methods(text: str) -> List[str]:
    found = set(config.METHOD_FUNC_RE.findall(text)) | set(config.METHOD_CONST_RE.findall(text))
    return sorted(found)


def scan_app_router(root: RouterRoot) -> List[dict]:
    endpoints = []
    for route_file in root.path.rglob("route.*"):
        if route_file.suffix not in config.APP_ROUTER_FILE_SUFFIXES:
            continue
        if any(part in config.IGNORED_DIRS for part in route_file.parts):
            continue

        rel_dir = route_file.parent.relative_to(root.path)
        parts = [] if str(rel_dir) == "." else list(rel_dir.parts)
        text = route_file.read_text(encoding="utf-8", errors="ignore")

        endpoints.append({
            "router":  "app",
            "route":   path_to_route(parts),
            "methods": _extract_methods(text) or ["?"],
            "file":    str(route_file),
            "dynamic": any(p.startswith("[") for p in parts),
        })
    return endpoints
