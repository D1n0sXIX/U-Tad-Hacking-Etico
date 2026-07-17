import re

# --- Ficheros a escanear / ignorar ---
SCAN_EXTENSIONS = (".ts", ".tsx", ".js", ".jsx")
IGNORED_DIRS = {
    "node_modules", ".git", "playwright-report", "test-results",
    "allure-results", "allure-report", "dist", "build",
}

# --- Llamadas HTTP reconocidas: request.get(...), api.post(...), axios.put(...), etc. ---
# Agnóstico al nombre del objeto (request/api/client/axios/this.request...) — solo mira
# el verbo y que el primer argumento sea un string literal.
_METHODS = ("get", "post", "put", "delete", "patch", "head", "options")
HTTP_CALL_RE = re.compile(
    rf"\.({'|'.join(_METHODS)})\(\s*[`'\"]([^`'\"]+)[`'\"]",
)

# --- Navegación: page.goto('/algo') ---
GOTO_RE = re.compile(r"page\.goto\(\s*[`'\"]([^`'\"]+)[`'\"]")

# --- fetch('...') crudo ---
FETCH_RE = re.compile(r"(?<!\.)\bfetch\(\s*[`'\"]([^`'\"]+)[`'\"]")

# Método explícito cerca de un fetch(...): fetch(url, { method: 'POST' })
FETCH_METHOD_HINT_RE = re.compile(r"method\s*:\s*[`'\"](\w+)[`'\"]")

# --- baseURL declarada en playwright*.config.* ---
BASE_URL_RE = re.compile(r"baseURL\s*:\s*[`'\"]([^`'\"]+)[`'\"]")
CONFIG_FILE_GLOB = "playwright*.config.*"

# Filtra ruido (Map.get('key'), array.get(i)...): solo cuenta como candidato a endpoint
# si el string capturado tiene pinta de path o URL.
def looks_like_endpoint(value: str) -> bool:
    return value.startswith("/") or value.startswith("http://") or value.startswith("https://") or "${" in value
