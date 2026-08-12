# D1n0 🦖
# Pre-OSCP | Creado con ayuda de IA

import re
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from core.import_resolver import extract_imports, resolve_import

MAX_DEPTH = 6

# Llamadas de un solo nivel de paréntesis (no sigue llamadas anidadas tipo foo(bar(x)),
# heurística de texto, no un parser real). El grupo 1 opcional detecta si en realidad es
# una declaración ("function nombre(...)") para poder descartarla como llamada.
CALL_RE = re.compile(r"(function\s+)?([A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)*)\s*\(([^()]*)\)")

FUNC_DEF_TEMPLATE = r"(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s+{name}\s*\(([^)]*)\)"
ARROW_DEF_TEMPLATE = r"(?:export\s+)?const\s+{name}\s*=\s*(?:async\s*)?\(([^)]*)\)\s*=>"


# Devuelve (variable, tipo_de_fuente) por cada punto de entrada de input detectado.
# `source_patterns` es el módulo `sources.py` del adapter en uso (p.ej.
# adapters.nextjs.sources): debe exponer KIND_PATTERNS ([(kind, regex_compilada), ...],
# 1 grupo de captura = la variable) y DESTRUCTURE_RE (regex opcional para destructuring
# de body, o None si el framework no aplica).
def extract_sources(text: str, source_patterns) -> List[Tuple[str, str]]:
    sources = []
    for kind, pattern in source_patterns.KIND_PATTERNS:
        for var in pattern.findall(text):
            sources.append((var, kind))
    if source_patterns.DESTRUCTURE_RE is not None:
        for group in source_patterns.DESTRUCTURE_RE.findall(text):
            for raw in group.split(","):
                raw = raw.strip()
                if not raw:
                    continue
                key, _, alias = raw.partition(":")
                var = (alias or key).strip()
                if var:
                    sources.append((var, "body_field"))
    return sources


def _find_calls(text: str) -> List[Tuple[str, str]]:
    return [(name, args) for is_decl, name, args in CALL_RE.findall(text) if not is_decl]


def _arg_index_for_var(args_raw: str, var: str) -> Optional[int]:
    parts = [a.strip() for a in args_raw.split(",")]
    for i, part in enumerate(parts):
        if re.search(re.escape(var), part):
            return i
    return None


def _local_function_params(text: str, name: str) -> Optional[List[str]]:
    for template in (FUNC_DEF_TEMPLATE, ARROW_DEF_TEMPLATE):
        m = re.search(template.format(name=re.escape(name)), text)
        if m:
            params = []
            for p in m.group(1).split(","):
                p = p.strip().split("=")[0].strip()  # descarta valor por defecto
                if p:
                    params.append(p)
            return params
    return None


def trace_variable(
    file_path: Path,
    project_root: Path,
    var: str,
    depth: int = 0,
    visited: Optional[Set[Tuple[str, str]]] = None,
    max_depth: int = MAX_DEPTH,
) -> List[List[Dict]]:
    # Devuelve todas las cadenas (paths) que sigue 'var' desde file_path: cada path es una
    # lista ordenada de hops que termina en un sink no resoluble, un fichero sin más uso, o el
    # límite de profundidad. Salta de fichero cuando la llamada es una función importada
    # resoluble (vía import_resolver).
    #
    # Sin cambios respecto a d1n0s-Next-endpointScanner: es independiente del framework,
    # solo asume sintaxis JS/TS (imports, funciones, arrow functions).
    if visited is None:
        visited = set()

    text = file_path.read_text(encoding="utf-8", errors="ignore")
    seen: Set[Tuple[str, int]] = set()
    calls_using_var = []
    for name, args in _find_calls(text):
        idx = _arg_index_for_var(args, var)
        if idx is None or (name, idx) in seen:
            continue
        seen.add((name, idx))
        calls_using_var.append((name, args))

    if not calls_using_var:
        return [[{"file": str(file_path), "var": var, "status": "sin más uso en este fichero"}]]

    if depth >= max_depth:
        return [[{"file": str(file_path), "var": var, "status": "profundidad máxima alcanzada"}]]

    imports = {local: (original, specifier) for local, original, specifier in extract_imports(text)}
    paths: List[List[Dict]] = []

    for call_name, args in calls_using_var:
        idx = _arg_index_for_var(args, var)
        hop = {"file": str(file_path), "var": var, "call": call_name, "arg_index": idx}
        key = (str(file_path), call_name)

        if key in visited:
            hop["status"] = "ciclo detectado, se corta aquí"
            paths.append([hop])
            continue

        local_params = _local_function_params(text, call_name)
        if local_params is not None:
            if idx < len(local_params) and re.match(r"^\w+$", local_params[idx]):
                next_var = local_params[idx]
                hop["status"] = "función local, se sigue"
                for sub in trace_variable(file_path, project_root, next_var, depth + 1, visited | {key}, max_depth):
                    paths.append([hop] + sub)
            else:
                hop["status"] = "función local, parámetro no identificable (desestructurado/rest)"
                paths.append([hop])
            continue

        if call_name in imports:
            original_name, specifier = imports[call_name]
            target_file = resolve_import(file_path, project_root, specifier)
            if target_file is None:
                hop["status"] = f"import no resuelto ({specifier}) — revisar manualmente"
                paths.append([hop])
                continue

            target_text = target_file.read_text(encoding="utf-8", errors="ignore")
            target_params = _local_function_params(target_text, original_name)
            hop["resolved_file"] = str(target_file)
            if target_params is None or idx >= len(target_params) or not re.match(r"^\w+$", target_params[idx]):
                hop["status"] = "salta a otro fichero, parámetro no identificable"
                paths.append([hop])
                continue

            next_var = target_params[idx]
            hop["status"] = "salta a otro fichero"
            for sub in trace_variable(target_file, project_root, next_var, depth + 1, visited | {key}, max_depth):
                paths.append([hop] + sub)
            continue

        hop["status"] = "llamada externa / no resoluble — posible sink, revisar manualmente"
        paths.append([hop])

    return paths


# `source_patterns` = módulo sources.py del adapter en uso (ver extract_sources).
def analyze_endpoint(file_path: Path, project_root: Path, source_patterns) -> Dict:
    text = file_path.read_text(encoding="utf-8", errors="ignore")
    flows = []
    for var, kind in extract_sources(text, source_patterns):
        flows.append({
            "source_var": var,
            "source_kind": kind,
            "paths": trace_variable(file_path, project_root, var),
        })
    return {"file": str(file_path), "flows": flows}
