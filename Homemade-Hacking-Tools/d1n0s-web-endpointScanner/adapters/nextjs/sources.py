# D1n0 🦖
# Pre-OSCP | Creado con ayuda de IA

import re

# --- Fuentes de input reconocidas para Next.js (App Router y Pages Router) ---
# Extraído tal cual de d1n0s-Next-endpointScanner/modules/analyzer.py.
KIND_PATTERNS = [
    ("query_param", re.compile(r"(?:const|let|var)\s+(\w+)\s*=\s*[\w.]*searchParams\.get\(")),
    ("req_query",   re.compile(r"req\.query\.(\w+)")),
    ("route_param", re.compile(r"params\.(\w+)")),
    ("body_whole",  re.compile(r"(?:const|let|var)\s+(\w+)\s*=\s*await\s+[\w.]*\.(?:json|formData)\(\)")),
]

DESTRUCTURE_RE = re.compile(r"(?:const|let)\s*\{\s*([^}]+)\s*\}\s*=\s*await\s+[\w.]*\.(?:json|formData)\(\)")
