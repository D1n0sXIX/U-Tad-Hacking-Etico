# D1n0 🦖
# Pre-OSCP | Creado con ayuda de IA

# Adapter Next.js — cumple el contrato de adapters/base.py reutilizando tal cual los
# módulos de d1n0s-Next-endpointScanner.

from pathlib import Path
from typing import List

from adapters.nextjs import sources
from adapters.nextjs.app_router import scan_app_router
from adapters.nextjs.pages_router import scan_pages_router
from adapters.nextjs.router_finder import find_router_roots

NAME = "nextjs"
SOURCES = sources


def find_endpoints(project_root: Path) -> List[dict]:
    endpoints = []
    for root in find_router_roots(project_root):
        if root.router_type == "app":
            endpoints.extend(scan_app_router(root))
        else:
            endpoints.extend(scan_pages_router(root))
    return endpoints
