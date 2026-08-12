# D1n0 🦖
# Pre-OSCP | Creado con ayuda de IA

# Determina qué adapter usar para un proyecto, a partir de sus ficheros.
#
# Fase 1: solo ecosistema JS/TS. Señal principal: dependencias declaradas en package.json
# (más fiable que adivinar por estructura de carpetas). El orden de FRAMEWORK_SIGNATURES
# importa: los primeros descartan falsos positivos de los siguientes (p.ej. NestJS usa
# Express o Fastify por debajo, así que un proyecto Nest también tiene 'express' o
# 'fastify' en dependencies — hay que comprobar 'nestjs' antes que esos dos).

import json
from pathlib import Path
from typing import NamedTuple, Optional


class FrameworkSignature(NamedTuple):
    adapter_name: str        # debe coincidir con Adapter.NAME (ver adapters/base.py)
    packages: tuple          # basta con que uno de estos aparezca en dependencies/devDependencies
    marker_file: Optional[str]  # fichero de confirmación secundaria en la raíz del proyecto, o None
    # marker_file no se usa todavía en detect() — reservado para cuando haga falta
    # desambiguar colisiones reales (p.ej. custom server Express dentro de un proyecto Next)


FRAMEWORK_SIGNATURES = (
    FrameworkSignature("nestjs",  ("@nestjs/core",), "nest-cli.json"),
    FrameworkSignature("nextjs",  ("next",),          None),
    FrameworkSignature("fastify", ("fastify",),       None),
    FrameworkSignature("express", ("express",),       None),
)


def _read_dependencies(project_root: Path) -> dict:
    package_json = project_root / "package.json"
    try:
        data = json.loads(package_json.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}

    deps = {}
    deps.update(data.get("dependencies", {}) or {})
    deps.update(data.get("devDependencies", {}) or {})
    return deps


def detect(project_root: Path) -> Optional[str]:
    deps = _read_dependencies(project_root)
    if not deps:
        return None

    for sig in FRAMEWORK_SIGNATURES:
        if any(pkg in deps for pkg in sig.packages):
            return sig.adapter_name

    return None
