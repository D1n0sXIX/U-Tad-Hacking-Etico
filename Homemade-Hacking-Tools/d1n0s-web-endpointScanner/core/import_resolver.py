# D1n0 🦖
# Pre-OSCP | Creado con ayuda de IA

import json
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

CANDIDATE_EXTENSIONS = (".ts", ".tsx", ".js", ".jsx")
INDEX_FILENAMES = tuple(f"index{ext}" for ext in CANDIDATE_EXTENSIONS)

# Matchea strings completos (se conservan) o comentarios // y /* */ (se descartan),
# para poder leer tsconfig.json aunque sea JSONC (comentarios + comas finales).
_JSONC_RE = re.compile(r'"(?:\\.|[^"\\])*"|(//[^\n]*)|(/\*.*?\*/)', re.DOTALL)

# import {a, b as c} from 'x'  /  import Default from 'x'
_IMPORT_RE = re.compile(r"import\s+(?:\{([^}]*)\}|(\w+))\s+from\s+['\"]([^'\"]+)['\"]")


def _strip_jsonc(text: str) -> str:
    text = _JSONC_RE.sub(lambda m: "" if (m.group(1) or m.group(2)) else m.group(0), text)
    return re.sub(r",\s*([\]}])", r"\1", text)


def _load_paths_config(project_root: Path) -> Tuple[Path, Dict[str, List[str]]]:
    """Lee tsconfig.json o jsconfig.json y devuelve (base_dir, paths). No sigue 'extends'."""
    for name in ("tsconfig.json", "jsconfig.json"):
        config_file = project_root / name
        if not config_file.is_file():
            continue
        try:
            data = json.loads(_strip_jsonc(config_file.read_text(encoding="utf-8", errors="ignore")))
        except json.JSONDecodeError:
            continue
        compiler_options = data.get("compilerOptions", {})
        base_url = compiler_options.get("baseUrl", ".")
        return config_file.parent / base_url, compiler_options.get("paths", {})
    return project_root, {}


def _match_alias(specifier: str, paths: Dict[str, List[str]]) -> Optional[str]:
    """Busca en 'paths' la entrada que matchea el specifier (soporta comodín 'algo/*')."""
    for pattern, targets in paths.items():
        if not targets:
            continue
        target = targets[0]
        if pattern.endswith("/*") and specifier.startswith(pattern[:-1]):
            suffix = specifier[len(pattern) - 1:]
            return target.replace("*", suffix)
        if pattern == specifier:
            return target
    return None


def _try_resolve(base: Path) -> Optional[Path]:
    if base.suffix and base.is_file():
        return base
    for ext in CANDIDATE_EXTENSIONS:
        candidate = base.parent / (base.name + ext)
        if candidate.is_file():
            return candidate
    if base.is_dir():
        for index_name in INDEX_FILENAMES:
            candidate = base / index_name
            if candidate.is_file():
                return candidate
    return None


def resolve_import(importer_file: Path, project_root: Path, specifier: str) -> Optional[Path]:
    """Resuelve un specifier de import a un fichero real. Devuelve None si es un paquete
    externo (node_modules) o un alias que no está configurado en tsconfig/jsconfig."""
    if specifier.startswith("."):
        base = (importer_file.parent / specifier).resolve()
        return _try_resolve(base)

    base_dir, paths = _load_paths_config(project_root)
    mapped = _match_alias(specifier, paths)
    if mapped is None:
        return None
    base = (base_dir / mapped).resolve()
    return _try_resolve(base)


def extract_imports(text: str) -> List[Tuple[str, str, str]]:
    """Devuelve (nombre_local, nombre_original, specifier) por cada símbolo importado.
    nombre_original es el nombre exportado real en el fichero destino (relevante cuando
    se usa 'as'); para imports por defecto se usa 'default' ya que el nombre no viene
    fijado por el export."""
    imports = []
    for named, default, specifier in _IMPORT_RE.findall(text):
        if default:
            imports.append((default, "default", specifier))
        for part in named.split(","):
            part = part.strip()
            if not part:
                continue
            if " as " in part:
                original, _, alias = part.partition(" as ")
                imports.append((alias.strip(), original.strip(), specifier))
            else:
                imports.append((part, part, specifier))
    return imports
