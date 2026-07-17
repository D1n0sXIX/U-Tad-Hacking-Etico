# 🦖 d1n0s-e2e-endpointExtractor

Extrae los endpoints que un repo de tests E2E (Playwright / playwright-bdd / Cucumber)
**referencia y ejercita**, a partir del propio código de test — no del código del
servidor.

Complementa a [`d1n0s-web-endpointScanner`](../d1n0s-web-endpointScanner): ese lee cómo
un servidor **define** sus rutas; este lee qué endpoints **consume** un test suite,
útil cuando el código fuente de la app no está disponible o cuando el repo que tienes
delante es justo el de automatización de tests, no la app en sí.

Se ejecuta **desde fuera** del proyecto auditado: solo necesita la ruta a su raíz.

---

## Qué hace

- Busca `baseURL` en cualquier `playwright*.config.*` de la raíz del proyecto.
- Extrae llamadas HTTP en todo el código TS/JS del repo, sin necesidad de entender capas
  de abstracción propias (wrappers de API client, fixtures, page objects...): si en
  algún fichero hay una llamada real a `request.get(...)`, aparecerá, esté donde esté.
  Reconoce:
  - `algo.get/post/put/delete/patch/head/options('...')` (Playwright `request`, `axios`,
    wrappers propios — agnóstico al nombre del objeto).
  - `page.goto('...')`.
  - `fetch('...')`, con intento de detectar el método si aparece `method: '...'` cerca.
- Filtra ruido: un string que no empiece por `/`, `http://`/`https://` o contenga `${`
  no se considera candidato a endpoint (evita falsos positivos tipo `cache.get('key')`).

## Qué NO hace

- No traza flujo de datos ni resuelve imports — es una extracción plana, no un analyzer
  de flujo como `d1n0s-web-endpointScanner`.
- No entiende AST: es heurística de texto (regex), así que llamadas repartidas en varias
  líneas o construidas dinámicamente (`` `${base}${path}` `` con `path` como variable, no
  string literal) pueden no capturarse.
- No deduplica endpoints — lista cada ocurrencia con su fichero:línea (sobre-aproxima a
  propósito, es una herramienta de triage).

---

## Instalación

```bash
cd d1n0s-e2e-endpointExtractor
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Uso

```bash
.venv/bin/python3 main.py /ruta/al/repo-de-tests
```

**Flags:**

| Flag | Descripción |
|---|---|
| `--json <ruta>` | Guardar reporte completo (baseURL + endpoints) en JSON |
| `--csv <ruta>` | Guardar tabla de endpoints en CSV |

---

## Estructura

```
d1n0s-e2e-endpointExtractor/
├── main.py                  # entry point, argparse, orquesta el flujo
├── config.py                 # regex de llamadas HTTP, baseURL, filtro anti-ruido
├── modules/
│   └── extractor.py          # recorre el repo y extrae ocurrencias
├── output/
│   ├── console.py             # salida en consola con rich
│   └── exporters.py          # export a JSON y CSV
└── requirements.txt
```
