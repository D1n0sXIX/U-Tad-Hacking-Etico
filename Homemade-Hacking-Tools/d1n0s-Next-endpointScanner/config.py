import re

# --- Directorios a ignorar al recorrer el proyecto ---
IGNORED_DIRS = {"node_modules", ".next", ".git"}

# --- Marcadores de router (se buscan como sufijo de ruta, en cualquier profundidad) ---
APP_ROUTER_MARKER   = "app/api"
PAGES_ROUTER_MARKER = "pages/api"

# --- Extensiones válidas por tipo de fichero de endpoint ---
APP_ROUTER_FILE_SUFFIXES   = (".js", ".ts", ".jsx", ".tsx")
PAGES_ROUTER_FILE_SUFFIXES = (".js", ".ts")

# --- Métodos HTTP que App Router permite exportar ---
HTTP_METHODS = ("GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS")

_METHODS_ALT = "|".join(HTTP_METHODS)

# export async function GET(...) / export function POST(...)
METHOD_FUNC_RE = re.compile(rf"export\s+(?:async\s+)?function\s+({_METHODS_ALT})\b")

# export const GET = async (...) => {{...}}
METHOD_CONST_RE = re.compile(rf"export\s+const\s+({_METHODS_ALT})\s*=")
