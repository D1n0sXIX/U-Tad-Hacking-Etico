# D1n0 🦖
# Pre-OSCP | Creado con ayuda de IA

import csv
import json
from pathlib import Path
from typing import Dict, List


def _rel(path_str: str, project_root: Path) -> str:
    try:
        return str(Path(path_str).relative_to(project_root))
    except ValueError:
        return path_str


def _relativize_hop(hop: dict, project_root: Path) -> dict:
    hop = {**hop, "file": _rel(hop["file"], project_root)}
    if "resolved_file" in hop:
        hop["resolved_file"] = _rel(hop["resolved_file"], project_root)
    return hop


def _relativize_analysis(analysis: dict, project_root: Path) -> dict:
    return {
        "file": _rel(analysis["file"], project_root),
        "flows": [
            {
                "source_var": flow["source_var"],
                "source_kind": flow["source_kind"],
                "paths": [
                    [_relativize_hop(hop, project_root) for hop in path]
                    for path in flow["paths"]
                ],
            }
            for flow in analysis["flows"]
        ],
    }


def export_json(endpoints: List[dict], flows: Dict[str, dict], project_root: Path, output_path: Path):
    data = {
        "project_root": str(project_root),
        "endpoints": [{**e, "file": _rel(e["file"], project_root)} for e in endpoints],
        "flows": {route: _relativize_analysis(a, project_root) for route, a in flows.items()},
    }
    output_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def export_endpoints_csv(endpoints: List[dict], project_root: Path, output_path: Path):
    with output_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["router", "methods", "route", "dynamic", "file"])
        writer.writeheader()
        for e in endpoints:
            writer.writerow({
                "router":  e["router"],
                "methods": ",".join(e["methods"]),
                "route":   e["route"],
                "dynamic": e["dynamic"],
                "file":    _rel(e["file"], project_root),
            })


def export_flows_csv(flows: Dict[str, dict], project_root: Path, output_path: Path):
    """Una fila por hop (salto de fichero/llamada) dentro de cada camino trazado, para poder
    filtrar/grep desde una hoja de cálculo (ej. quedarse solo con status 'posible sink')."""
    fieldnames = [
        "route", "source_var", "source_kind", "path_index", "hop_index",
        "file", "var", "call", "status", "resolved_file",
    ]
    with output_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for route, analysis in flows.items():
            for flow in analysis["flows"]:
                for path_index, path in enumerate(flow["paths"]):
                    for hop_index, hop in enumerate(path):
                        writer.writerow({
                            "route":         route,
                            "source_var":    flow["source_var"],
                            "source_kind":   flow["source_kind"],
                            "path_index":    path_index,
                            "hop_index":     hop_index,
                            "file":          _rel(hop["file"], project_root),
                            "var":           hop["var"],
                            "call":          hop.get("call", ""),
                            "status":        hop["status"],
                            "resolved_file": _rel(hop["resolved_file"], project_root) if "resolved_file" in hop else "",
                        })
