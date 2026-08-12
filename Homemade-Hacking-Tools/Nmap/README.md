# 🦖 Nmap Scanner

Wrapper interactivo para lanzar Nmap sin tener que recordar todos los flags, más un lector
que formatea los resultados (XML o texto plano) en tablas legibles con análisis de riesgo
básico. Pensado para laboratorio local — **Nmap para Dummies**.

Hay dos generaciones de cada script conviviendo en la carpeta: la v2 es la versión activa,
la v1 se mantiene solo como referencia de la evolución.

---

## Scripts

- **`nmap_Scanner.py`** (v1) — menú interactivo de un solo target. Lee categorías, flags y
  perfiles guardados desde `nmap_ScannerConf.txt` y construye el comando de Nmap a partir
  de las opciones elegidas.
- **`nmap_Scanner_v2.py`** (v2, activo) — igual que el anterior pero con soporte
  multi-target (lista separada por espacios/comas o `@fichero.txt`) y tres modos de
  ejecución: `merged` (un solo `nmap` con todos los targets), `parallel` (un proceso por
  target vía `ThreadPoolExecutor`) y `sequential` (uno detrás de otro, con salida en vivo).
  Al terminar, ofrece leer el/los XML resultantes automáticamente con `nmap_reader_v2.py`.
- **`nmap_reader.py`** (v1) — parsea un `.xml`/`.txt`/`.nmap` de salida de Nmap y lo
  imprime en tablas (puertos, servicios, versiones, scripts NSE).
- **`nmap_reader_v2.py`** (v2, activo) — igual que el anterior con salida a color y un
  análisis de riesgo básico (marca puertos/servicios sensibles conocidos).
- **`nmap_ScannerConf.txt`** — fichero de configuración que consumen los dos scanners:
  categorías de flags (`[Scan Type]`, `[Detection]`, `[Scripts NSE]`...) y perfiles
  guardados (`[PROFILES]`, ej. `quick`, `full`, `stealth`, `smb-enum`). Los scanners lo
  leen y también escriben en él cuando se guarda un perfil nuevo desde el menú.
- **`targets.txt`** — lista de targets de ejemplo para probar el modo `@fichero` del
  scanner v2. **No contiene objetivos reales**, solo un placeholder.

---

## Uso

```bash
# Lanzar un scan interactivo (single target, v1)
python3 nmap_Scanner.py

# Lanzar un scan interactivo (multi-target, v2 — recomendado)
python3 nmap_Scanner_v2.py

# Leer un resultado ya guardado
python3 nmap_reader_v2.py scan_192.168.1.0-24_20260608.xml
python3 nmap_reader_v2.py --no-color *.xml
```

Ambos scanners preguntan target(s), perfil o flags a mano, formato de salida
(`-oN`/`-oX`/`-oG`/`-oA`) y, al terminar, si se quiere leer el resultado automáticamente.

## Requisitos

- `nmap` instalado y en `PATH` (algunos flags como `-sS`/`-O` requieren root).
- `rich` es opcional — si no está instalado, cae a `print()` plano automáticamente.

## Nota

Los `.xml`/`.nmap`/`.gnmap` que generan estos scripts al escanear una red real están
excluidos vía `.gitignore` (`*.xml`) — son output de un escaneo, no apuntes, y no deben
llegar al repo.

---

*D1n0 🦖 · Pre-OSCP | Creado con ayuda de IA*
