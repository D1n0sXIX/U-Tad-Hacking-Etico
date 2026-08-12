# D1n0 🦖
# Pre-OSCP | Creado con ayuda de IA

# Contrato que debe cumplir cada paquete adapters/<framework>/.
# No es una interfaz estricta (Python + duck typing), pero fija la forma que main.py
# espera para poder tratar todos los adapters igual. Sirve de referencia al añadir uno
# nuevo (Express, Fastify, NestJS...).

from pathlib import Path
from typing import List, Protocol, TypedDict


class Endpoint(TypedDict):
    # Endpoint ya normalizado, independiente del framework de origen. Dict (no dataclass)
    # porque output/console.py y output/exporters.py acceden por clave (e["route"], ...)
    # y se reutilizan tal cual del tool original — cambiar eso está fuera de alcance ahora.
    router: str        # etiqueta libre del adapter (en Next: "app" | "pages")
    route: str
    methods: List[str]  # lista, no un único método: un mismo fichero/handler puede exportar varios (GET+POST)
    file: str            # str, no Path — así lo espera el output layer
    dynamic: bool         # tiene segmentos de ruta dinámicos (params) — semántica libre por adapter
    # TODO: los adapters de code-based routing (Express/Fastify: la ruta se registra con
    # app.get('/x', handler) en cualquier fichero, no 1 fichero = 1 endpoint como en Next)
    # van a necesitar algo más para ubicar el handler exacto dentro del fichero — ¿línea?
    # ¿nombre de función? Pendiente de decidir cuando toque ese adapter (probablemente un
    # campo opcional adicional, no rediseñar esto).


class SourcePatterns(Protocol):
    # Contrato de <adapter>/sources.py — ver adapters/nextjs/sources.py como referencia
    # ya implementada.
    KIND_PATTERNS: list          # [(kind: str, regex_compilada), ...] — 1 grupo de captura: la variable
    DESTRUCTURE_RE: object       # re.Pattern opcional para destructuring de body, o None


class Adapter(Protocol):
    # Contrato de adapters/<framework>/ como paquete.

    NAME: str  # "nextjs", "express", ... — debe coincidir con la clave usada en
               # core.tech_detector.FRAMEWORK_SIGNATURES y en el registro ADAPTERS de main.py

    SOURCES: SourcePatterns

    def find_endpoints(self, project_root: Path) -> List[Endpoint]:
        # Enumera los endpoints del proyecto. Único método de discovery que main.py
        # necesita conocer — cómo se localizan (recorrido de ficheros, grep de llamadas,
        # parseo de decoradores...) es responsabilidad interna del adapter.
        ...
