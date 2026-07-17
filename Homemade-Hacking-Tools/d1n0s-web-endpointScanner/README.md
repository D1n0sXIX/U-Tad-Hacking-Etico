# 🦖 d1n0s-web-endpointScanner

Mapea los endpoints de una app web a partir del código fuente, detectando automáticamente
la tecnología del proyecto, y traza el flujo de cada fuente de input (query param, body,
params de ruta) hasta donde llega — incluso si el dato salta a otro fichero a través de
un import.

Evolución de [`d1n0s-Next-endpointScanner`](../d1n0s-Next-endpointScanner), generalizada
para soportar cualquier framework mediante una arquitectura de adapters, en vez de estar
acoplada a las convenciones de un único framework.

Se ejecuta **desde fuera** del proyecto auditado: solo necesita la ruta a su raíz.

---

## Qué hace

- Detecta automáticamente la tecnología del proyecto leyendo `package.json`
  (`core/tech_detector.py`): NestJS, Next.js, Fastify o Express, con prioridad NestJS >
  Next > Fastify > Express (NestJS usa Express/Fastify por debajo, así que hay que
  descartarlo primero para no confundirlos).
- Enumera endpoints reales según el adapter correspondiente al framework detectado.
- Detecta fuentes de input por endpoint (query params, body, params de ruta dinámica),
  con el catálogo de patrones que define cada adapter.
- Traza esa variable a través de llamadas locales y, si hace falta, saltando de fichero
  vía resolución de imports (relativos y alias de `tsconfig`/`jsconfig`), hasta que llega
  a algo no resoluble (candidato a revisar a mano), se corta por ciclo, o se acaba el uso.
- Exporta a JSON (reporte completo) y CSV (tabla de endpoints / flujos aplanados por hop).

## Qué NO hace (todavía)

- No clasifica vulnerabilidades (SSRF, XSS, Stored XSS...). Solo entrega el mapa de
  endpoints + flujo de datos.
- Solo tiene implementado el adapter de **Next.js** (`adapters/nextjs/`, reutilizado de
  `d1n0s-Next-endpointScanner`). NestJS, Fastify y Express se detectan correctamente por
  `tech_detector`, pero al no tener adapter todavía el programa avisa y no continúa.

## Limitaciones conocidas (es heurística de texto, no un parser real)

- No resuelve scope real de funciones: puede producir caminos redundantes (sobre-aproxima,
  no sub-aproxima — preferible para una herramienta de triage). Se corta por detección de
  ciclo, no genera bucle infinito.
- No sigue llamadas anidadas de más de un nivel de paréntesis (`foo(bar(x))` solo
  reconoce `bar(x)`).
- No sigue el `extends` de `tsconfig.json`/`jsconfig.json` al resolver alias de import.
- El motor de trazado (`core/analyzer.py`) asume sintaxis JS/TS (imports, funciones,
  arrow functions) — un adapter para un lenguaje distinto de JS/TS necesitaría también su
  propio motor de trazado, no solo su propio detector de rutas y de sources.

---

## Arquitectura

```
d1n0s-web-endpointScanner/
├── main.py                      # entry point, argparse, detecta tecnología y despacha al adapter
├── core/                        # motor genérico, independiente de framework
│   ├── config.py                # IGNORED_DIRS compartido
│   ├── tech_detector.py         # detección de framework vía package.json
│   ├── import_resolver.py       # resuelve imports (relativos y alias tsconfig/jsconfig) a fichero real
│   └── analyzer.py              # traza el flujo de cada fuente de input, entre ficheros si hace falta
├── adapters/
│   ├── base.py                  # contrato que debe cumplir cada adapter (Endpoint, SourcePatterns, Adapter)
│   └── nextjs/                  # adapter Next.js — reutiliza d1n0s-Next-endpointScanner
│       ├── router_finder.py     # localiza raíces app/api y pages/api
│       ├── app_router.py        # escaneo App Router (route.js/ts) + path_to_route()
│       ├── pages_router.py      # escaneo Pages Router
│       ├── config.py            # regex/marcadores específicos de Next
│       └── sources.py           # fuentes de input reconocidas (searchParams, req.query, body...)
├── output/
│   ├── console.py               # salida en consola con rich (tabla + árbol de flujo)
│   └── exporters.py             # export a JSON y CSV
└── requirements.txt
```

Para añadir un framework nuevo: crear `adapters/<framework>/` cumpliendo el contrato de
`adapters/base.py` (`NAME`, `SOURCES`, `find_endpoints()`), añadir su firma a
`core/tech_detector.FRAMEWORK_SIGNATURES`, y registrarlo en `ADAPTERS` dentro de
`main.py`.

---

## Instalación

```bash
cd d1n0s-web-endpointScanner
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

> En Kali, usa `python3`/`pip3` explícitamente — `python`/`pip` suelen apuntar a Python 2.

**Dependencias:** solo [`rich`](https://github.com/Textualize/rich) (tabla + árbol de
flujo en consola). El resto del código es estándar de Python 3.

---

## Uso

```bash
.venv/bin/python3 main.py /ruta/al/proyecto
```

**Flags:**

| Flag | Descripción |
|---|---|
| `--no-flows` | Solo mapear endpoints, sin trazar flujo de input |
| `--json <ruta>` | Guardar reporte completo (endpoints + flujos) en JSON |
| `--csv-endpoints <ruta>` | Guardar tabla de endpoints en CSV |
| `--csv-flows <ruta>` | Guardar flujos (un hop por fila) en CSV — útil para filtrar por `status` en una hoja de cálculo |

Si el proyecto no tiene `package.json` o no coincide con ninguna firma conocida, el
programa avisa y no continúa. Si detecta un framework sin adapter implementado (NestJS,
Fastify, Express), también avisa en vez de fallar en silencio.
