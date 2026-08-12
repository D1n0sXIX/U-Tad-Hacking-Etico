# D1n0 🦖
# Pre-OSCP | Creado con ayuda de IA

import argparse
from pathlib import Path

from modules.router_finder import find_router_roots
from modules.app_router import scan_app_router
from modules.pages_router import scan_pages_router
from modules.analyzer import analyze_endpoint
from output import console, exporters


def parse_args():
    parser = argparse.ArgumentParser(
        prog="d1n0s-Next-endpointScanner",
        description="Enumera endpoints de una app Next.js (App Router y/o Pages Router) "
                     "y traza el flujo de sus fuentes de input, incluso entre ficheros.",
    )
    parser.add_argument("project_root", type=Path, help="Ruta a la raíz del proyecto Next.js")
    parser.add_argument("--no-flows", action="store_true", help="Solo mapear endpoints, sin trazar flujo")
    parser.add_argument("--json", type=Path, help="Guardar reporte completo (endpoints + flujos) en JSON")
    parser.add_argument("--csv-endpoints", type=Path, help="Guardar tabla de endpoints en CSV")
    parser.add_argument("--csv-flows", type=Path, help="Guardar flujos (un hop por fila) en CSV")
    return parser.parse_args()


def scan_endpoints(project_root: Path) -> list:
    endpoints = []
    for root in find_router_roots(project_root):
        if root.router_type == "app":
            endpoints.extend(scan_app_router(root))
        else:
            endpoints.extend(scan_pages_router(root))
    return endpoints


def run(args):
    project_root = args.project_root.resolve()
    if not project_root.is_dir():
        raise SystemExit(f"'{project_root}' no es un directorio válido")

    console.banner(str(project_root))

    console.section("Endpoints")
    endpoints = scan_endpoints(project_root)
    console.print_endpoints_table(endpoints, project_root)

    flows = {}
    if not args.no_flows:
        console.section("Flujo de input")
        for e in endpoints:
            analysis = analyze_endpoint(Path(e["file"]), project_root)
            flows[e["route"]] = analysis
            console.print_endpoint_flows(e["route"], analysis, project_root)

    if args.json:
        exporters.export_json(endpoints, flows, project_root, args.json)
        console.success(f"JSON guardado en {args.json}")

    if args.csv_endpoints:
        exporters.export_endpoints_csv(endpoints, project_root, args.csv_endpoints)
        console.success(f"CSV de endpoints guardado en {args.csv_endpoints}")

    if args.csv_flows:
        if args.no_flows:
            console.warning("--csv-flows ignorado porque se ha usado --no-flows")
        else:
            exporters.export_flows_csv(flows, project_root, args.csv_flows)
            console.success(f"CSV de flujos guardado en {args.csv_flows}")

    return endpoints, flows


if __name__ == "__main__":
    run(parse_args())
