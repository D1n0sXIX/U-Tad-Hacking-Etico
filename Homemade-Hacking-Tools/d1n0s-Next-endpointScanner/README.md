# 🦖 d1n0s-Next-endpointScanner

Mapea los endpoints de una app Next.js (App Router y/o Pages Router) a partir del código
fuente, y traza el flujo de cada fuente de input (query param, body, params de ruta
dinámica) hasta donde llega — incluso si el dato salta a otro fichero a través de un
import (relativo o con alias vía `tsconfig.json`/`jsconfig.json`).

Se ejecuta **desde fuera** del proyecto auditado: solo necesita la ruta a su raíz.

---

## Qué hace

- Enumera endpoints reales leyendo `route.js`/`route.ts` (App Router) y `pages/api/**`
  (Pages Router), incluyendo rutas dinámicas (`[id]`), catch-all (`[...slug]`) y route
  groups (`(marketing)`).
- Detecta fuentes de input por endpoint: `searchParams.get()`, `req.query.x`,
  `req.json()`/`formData()` (incluido destructuring), y params de ruta dinámica.
- Traza esa variable a través de llamadas locales y, si hace falta, saltando de fichero
  vía resolución de imports (relativos y alias de `tsconfig`/`jsconfig`), hasta que llega
  a algo no resoluble (candidato a revisar a mano), se corta por ciclo, o se acaba el uso.
- Exporta a JSON (reporte completo) y CSV (tabla de endpoints / flujos aplanados por hop).

## Qué NO hace (todavía)

No clasifica vulnerabilidades (SSRF, XSS, Stored XSS...). Esto es fase 1: solo entrega el
mapa de endpoints + flujo de datos. La clasificación es una fase futura que consumiría
esta salida. Ver `MEMORIA.md` para el detalle de decisiones y progreso.

## Limitaciones conocidas (es heurística de texto, no un parser real)

- No resuelve scope real de funciones: al seguir un parámetro dentro de una función local
  puede volver a encontrarse consigo mismo si otra llamada usa una variable con el mismo
  nombre en otro punto del fichero. Se corta por detección de ciclo, no genera bucle
  infinito, pero puede producir caminos redundantes (sobre-aproxima, no sub-aproxima —
  preferible para una herramienta de triage).
- No sigue llamadas anidadas de más de un nivel de paréntesis (`foo(bar(x))` solo
  reconoce `bar(x)`).
- No sigue el `extends` de `tsconfig.json`/`jsconfig.json` al resolver alias de import.
- Imports por defecto (`import X from '...'`) se resuelven de forma más laxa que los
  nombrados, al no tener el nombre real fijado por el export.

---

## Estructura del proyecto

```
d1n0s-Next-endpointScanner/
├── main.py                      # entry point, argparse, orquesta el flujo
├── config.py                    # regex de métodos HTTP, carpetas ignoradas, marcadores de router
├── modules/
│   ├── router_finder.py         # localiza raíces app/api y pages/api
│   ├── app_router.py            # escaneo App Router (route.js/ts) + path_to_route()
│   ├── pages_router.py          # escaneo Pages Router
│   ├── import_resolver.py       # resuelve imports (relativos y alias tsconfig/jsconfig) a fichero real
│   └── analyzer.py              # traza el flujo de cada fuente de input, entre ficheros si hace falta
├── output/
│   ├── console.py                # salida en consola con rich (tabla + árbol de flujo)
│   └── exporters.py             # export a JSON y CSV
├── requirements.txt
└── MEMORIA.md                    # registro de avance y decisiones de diseño
```

---

## Instalación

### Linux / Kali

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

> En Kali, usa `python3`/`pip3` explícitamente — `python`/`pip` suelen apuntar a Python 2.

### Windows (PowerShell o cmd)

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

> En Windows el instalador oficial de Python ya registra `python`/`pip` como Python 3.
> Si tienes varias versiones instaladas, usa `py -3 -m venv .venv` para forzar Python 3.

**Dependencias:** solo [`rich`](https://github.com/Textualize/rich) (tabla + árbol de flujo
en consola). El resto del código es estándar de Python 3, sin más dependencias.

---

## Uso

```bash
# Linux/Kali
.venv/bin/python3 main.py /ruta/al/proyecto-nextjs

# Windows
.venv\Scripts\python main.py C:\ruta\al\proyecto-nextjs
```

```bash
# Solo mapear endpoints, sin trazar flujo (más rápido)
python3 main.py /ruta/al/proyecto --no-flows

# Exportar reporte completo a JSON
python3 main.py /ruta/al/proyecto --json reporte.json

# Exportar CSVs (tabla de endpoints / flujos aplanados por hop, para filtrar en Excel)
python3 main.py /ruta/al/proyecto --csv-endpoints endpoints.csv --csv-flows flows.csv
```

En la salida de consola, cada hop de un camino se colorea según su estado:

| Color | Significado |
|---|---|
| Rojo | Llamada externa no resoluble — candidato a revisar manualmente (posible sink) |
| Amarillo | Import no resuelto / parámetro no identificable (desestructurado, rest) — revisar a mano |
| Gris | Ciclo detectado, profundidad máxima, o sin más uso — corte normal de la traza |

---

## Desarrollo

| Módulo | Estado |
|---|---|
| `config.py` | ✅ |
| `modules/router_finder.py` | ✅ probado |
| `modules/app_router.py` | ✅ probado |
| `modules/pages_router.py` | ✅ probado |
| `modules/import_resolver.py` | ✅ probado |
| `modules/analyzer.py` | ✅ probado (ver limitaciones arriba) |
| `output/console.py` | ✅ probado |
| `output/exporters.py` | ✅ probado |
| `main.py` | ✅ probado |
| Fase 2 — clasificación de vulnerabilidades sobre el flujo ya extraído | ⬜ pendiente |

Detalle de decisiones y sesiones de trabajo en [`MEMORIA.md`](MEMORIA.md).

---

*d1n0 · Ethical Hacking 2025/26*
