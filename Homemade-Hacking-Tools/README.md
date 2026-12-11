# 🦖 D1n0's Hacking Tools

### 2025/26

Colección de herramientas ofensivas desarrolladas para el módulo de Hacking Ético
(INSO3A, U-TAD), con fines educativos. Cada carpeta es una herramienta independiente
con su propio README (uso, flags, requisitos).

Creadas con ayuda de IA.

---

## Reconocimiento

### [`d1n0s-recon-tool`](d1n0s-recon-tool)

Herramienta modular de reconocimiento de activos para ejercicios de Red Team. Automatiza
el flujo completo `Company → ASN/IP Ranges → Domains → Subdomains → Enumeration →
Prioritization`, volcando resultados a consola y Excel.

### [`d1n0s-attack-surface-recon`](d1n0s-attack-surface-recon)

Rellena de principio a fin la plantilla Excel de Attack Surface del curso: rangos
ASN/IP, enumeración de dominios/subdominios (crt.sh, Amass, Assetfinder), descubrimiento
de hosts activos (ping sweep con Nmap), enriquecimiento de IPs (Shodan) y descubrimiento
de activos cloud (Cloud Enum).

### [`Nmap`](Nmap)

Wrapper interactivo para lanzar Nmap sin memorizar todos los flags, más un lector que
formatea los resultados (XML/texto) en tablas con análisis de riesgo básico —
**Nmap para Dummies**.

### [`d1n0s-fuzz-targets`](d1n0s-fuzz-targets)

Cascada de reconocimiento y fuzzing a ritmo bajo sobre una lista de webs: crt.sh, subfinder,
gau, Nmap, análisis de los JS del front (rutas `/api`, source maps, Server Actions de Next.js),
WAF, ffuf, reintento lento de lo que el servidor frenó y gobuster. Panel en tmux con progreso y
salida en vivo de cada herramienta; qué se lanza se marca con `[X]` en un fichero de configuración.

---

## Mapeo de endpoints

### [`d1n0s-Next-endpointScanner`](d1n0s-Next-endpointScanner)

Mapea los endpoints de una app **Next.js** (App Router y/o Pages Router) a partir del
código fuente, y traza el flujo de cada input (query param, body, params dinámicos)
hasta donde llega, incluso a través de imports con alias.

### [`d1n0s-web-endpointScanner`](d1n0s-web-endpointScanner)

Evolución de `d1n0s-Next-endpointScanner` generalizada a cualquier framework mediante
una arquitectura de adapters, en vez de estar acoplada a las convenciones de uno solo.
Detecta la tecnología del proyecto automáticamente.

### [`d1n0s-e2e-endpointExtractor`](d1n0s-e2e-endpointExtractor)

Extrae los endpoints que un repo de tests E2E (Playwright / playwright-bdd / Cucumber)
referencia y ejercita, leyendo el propio código de test — no el código del servidor.
Complementa a `d1n0s-web-endpointScanner` cuando el código fuente de la app no está
disponible.

---

## Vectores de acceso web

### [`d1n0s-xss-scanner`](d1n0s-xss-scanner)

Herramienta para detectar parámetros vulnerables a XSS (reflejado/almacenado),
desarrollada para prácticas en entornos como DVWA.

---

## Credenciales y movimiento lateral

### [`d1n0s-user-creator`](d1n0s-user-creator)

Genera una wordlist de emails corporativos plausibles (`nombre.apellido@dominio`) a
partir de un pool de nombres/apellidos, con una identidad de control fija siempre
incluida. Pensada para alimentar herramientas de password spraying como
`d1n0s-password-spray` u o365spray.

### [`d1n0s-password-spray`](d1n0s-password-spray)

Password spraying contra SMB y LDAP para validar detección de **T1110.003 (Brute
Force: Password Spraying)** en el Blue Team. Consume el `users.txt` generado por
`d1n0s-user-creator`; de momento solo hay implementación para Windows/AD.

---

## Nota

Los ficheros de salida reales (escaneos `.xml`/`.nmap`/`.gnmap`, Excel rellenos con
datos de un objetivo, CSVs de resultados de spray, etc.) no van en el repo — están
excluidos vía `.gitignore` en cada carpeta que los genera. Este repo son las
herramientas, no los resultados de usarlas contra un objetivo real.

---

*D1n0 🦖 · Pre-OSCP | Creado con ayuda de IA*
