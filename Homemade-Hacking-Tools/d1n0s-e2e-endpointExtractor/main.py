# D1n0 🦖
# Pre-OSCP | Creado con ayuda de IA

import argparse
from pathlib import Path

from modules.extractor import extract_calls, find_base_urls
from output import console, exporters


def parse_args():
    parser = argparse.ArgumentParser(
        prog="d1n0s-e2e-endpointExtractor",
        description="Extrae endpoints referenciados en código de test E2E (Playwright/BDD): "
                     "llamadas request.*/axios.*, page.goto() y fetch().",
    )
    parser.add_argument("project_root", type=Path, help="Ruta a la raíz del repo de tests")
    parser.add_argument("--json", type=Path, help="Guardar reporte completo en JSON")
    parser.add_argument("--csv", type=Path, help="Guardar tabla de endpoints en CSV")
    return parser.parse_args()


def run(args):
    project_root = args.project_root.resolve()
    if not project_root.is_dir():
        raise SystemExit(f"'{project_root}' no es un directorio válido")

    console.banner(str(project_root))

    console.section("Base URL")
    base_urls = find_base_urls(project_root)
    console.print_base_urls(base_urls, project_root)

    console.section("Endpoints")
    hits = extract_calls(project_root)
    console.print_endpoints_table(hits, project_root)

    if args.json:
        exporters.export_json(hits, base_urls, project_root, args.json)
        console.success(f"JSON guardado en {args.json}")

    if args.csv:
        exporters.export_csv(hits, project_root, args.csv)
        console.success(f"CSV guardado en {args.csv}")

    return hits, base_urls


if __name__ == "__main__":
    run(parse_args())
