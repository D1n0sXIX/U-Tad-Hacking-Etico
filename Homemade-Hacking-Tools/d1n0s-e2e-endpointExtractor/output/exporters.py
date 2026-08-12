# D1n0 🦖
# Pre-OSCP | Creado con ayuda de IA

import csv
import json
from pathlib import Path
from typing import List


def _rel(path_str: str, project_root: Path) -> str:
    try:
        return str(Path(path_str).relative_to(project_root))
    except ValueError:
        return path_str


def export_json(hits: List[dict], base_urls: List[dict], project_root: Path, output_path: Path):
    data = {
        "project_root": str(project_root),
        "base_urls": [{**b, "file": _rel(b["file"], project_root)} for b in base_urls],
        "endpoints": [{**h, "file": _rel(h["file"], project_root)} for h in hits],
    }
    output_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def export_csv(hits: List[dict], project_root: Path, output_path: Path):
    with output_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["kind", "method", "url", "file", "line"])
        writer.writeheader()
        for h in sorted(hits, key=lambda x: x["url"]):
            writer.writerow({
                "kind":   h["kind"],
                "method": h["method"],
                "url":    h["url"],
                "file":   _rel(h["file"], project_root),
                "line":   h["line"],
            })
