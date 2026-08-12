# D1n0 🦖
# Pre-OSCP | Creado con ayuda de IA

from typing import List

from adapters.nextjs import config
from adapters.nextjs.router_finder import RouterRoot
from adapters.nextjs.app_router import path_to_route


def scan_pages_router(root: RouterRoot) -> List[dict]:
    endpoints = []
    for file in root.path.rglob("*"):
        if not file.is_file():
            continue
        if file.suffix not in config.PAGES_ROUTER_FILE_SUFFIXES or file.name.endswith(".d.ts"):
            continue
        if any(part in config.IGNORED_DIRS for part in file.parts):
            continue

        rel_dir = file.parent.relative_to(root.path)
        dir_parts = [] if str(rel_dir) == "." else list(rel_dir.parts)
        # "index.js" representa la propia carpeta, cualquier otro nombre añade un segmento más
        parts = dir_parts if file.stem == "index" else dir_parts + [file.stem]

        endpoints.append({
            "router":  "pages",
            "route":   path_to_route(parts),
            "methods": ["? (revisar req.method dentro del handler)"],
            "file":    str(file),
            "dynamic": any(p.startswith("[") for p in parts),
        })
    return endpoints
