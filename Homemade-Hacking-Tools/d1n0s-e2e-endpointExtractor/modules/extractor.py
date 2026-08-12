# D1n0 🦖
# Pre-OSCP | Creado con ayuda de IA

from pathlib import Path
from typing import List

import config


def _is_ignored(path: Path) -> bool:
    return any(part in config.IGNORED_DIRS for part in path.parts)


def _line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def _iter_source_files(project_root: Path):
    for path in project_root.rglob("*"):
        if not path.is_file() or _is_ignored(path):
            continue
        if path.suffix in config.SCAN_EXTENSIONS:
            yield path


def find_base_urls(project_root: Path) -> List[dict]:
    found = []
    for cfg_file in project_root.rglob(config.CONFIG_FILE_GLOB):
        if _is_ignored(cfg_file):
            continue
        text = cfg_file.read_text(encoding="utf-8", errors="ignore")
        for m in config.BASE_URL_RE.finditer(text):
            found.append({
                "file": str(cfg_file),
                "line": _line_of(text, m.start()),
                "base_url": m.group(1),
            })
    return found


def extract_calls(project_root: Path) -> List[dict]:
    hits = []
    for file in _iter_source_files(project_root):
        text = file.read_text(encoding="utf-8", errors="ignore")

        for m in config.HTTP_CALL_RE.finditer(text):
            method, url = m.group(1).upper(), m.group(2)
            if not config.looks_like_endpoint(url):
                continue
            hits.append({"kind": "http_call", "method": method, "url": url,
                          "file": str(file), "line": _line_of(text, m.start())})

        for m in config.GOTO_RE.finditer(text):
            url = m.group(1)
            if not config.looks_like_endpoint(url):
                continue
            hits.append({"kind": "goto", "method": "GET", "url": url,
                          "file": str(file), "line": _line_of(text, m.start())})

        for m in config.FETCH_RE.finditer(text):
            url = m.group(1)
            if not config.looks_like_endpoint(url):
                continue
            tail = text[m.end():m.end() + 200]
            hint = config.FETCH_METHOD_HINT_RE.search(tail)
            method = hint.group(1).upper() if hint else "GET"
            hits.append({"kind": "fetch", "method": method, "url": url,
                          "file": str(file), "line": _line_of(text, m.start())})

    return hits
