# D1n0 🦖
# Pre-OSCP | Creado con ayuda de IA

import argparse
from pathlib import Path

import adapters.nextjs as nextjs_adapter
from core import tech_detector
from core.analyzer import analyze_endpoint
from output import console, exporters

# Registro de adapters disponibles, uno por tecnología detectada en core.tech_detector.
ADAPTERS = {
    nextjs_adapter.NAME: nextjs_adapter,
}


def parse_args():
    parser = argparse.ArgumentParser(
        prog="d1n0s-web-endpointScanner",
        description="Enumera endpoints de una app web (detecta el framework automáticamente) "
                     "y traza el flujo de sus fuentes de input, incluso entre ficheros.",
    )
    parser.add_argument("project_root", type=Path, help="Ruta a la raíz del proyecto")
    parser.add_argument("--no-flows", action="store_true", help="Solo mapear endpoints, sin trazar flujo")
    parser.add_argument("--json", type=Path, help="Guardar reporte completo (endpoints + flujos) en JSON")
    parser.add_argument("--csv-endpoints", type=Path, help="Guardar tabla de endpoints en CSV")
    parser.add_argument("--csv-flows", type=Path, help="Guardar flujos (un hop por fila) en CSV")
    return parser.parse_args()


def run(args):
    project_root = args.project_root.resolve()
    if not project_root.is_dir():
        raise SystemExit(f"'{project_root}' no es un directorio válido")

    tech = tech_detector.detect(project_root)
    if tech is None:
        raise SystemExit("No se ha podido determinar la tecnología del proyecto (¿hay package.json?)")
    if tech not in ADAPTERS:
        raise SystemExit(f"Detectado '{tech}' pero todavía no hay adapter implementado para él")

    adapter = ADAPTERS[tech]

    console.banner(str(project_root))

    console.section("Endpoints")
    endpoints = adapter.find_endpoints(project_root)
    console.print_endpoints_table(endpoints, project_root)

    flows = {}
    if not args.no_flows:
        console.section("Flujo de input")
        for e in endpoints:
            analysis = analyze_endpoint(Path(e["file"]), project_root, adapter.SOURCES)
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
