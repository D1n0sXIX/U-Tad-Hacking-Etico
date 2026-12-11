#!/usr/bin/env bash
# fuzz-targets.sh — cascada de reconocimiento y fuzzing, a ritmo bajo, sobre una lista de webs autorizadas,
# con panel de progreso en tmux. Qué herramientas se lanzan y cómo: herramientas.conf (al lado de este script).
# Orden de trabajo: alcance por escrito -> recon pasivo -> puertos -> web y JS -> WAF -> fuzzing, a ritmo bajo.
#
# Uso:  ./fuzz-targets.sh [-f webs.txt] [-C herramientas.conf] [-o carpeta] [-n] [-s]
#   -f  fichero de webs, una por línea (por defecto: webs.txt)
#   -C  fichero de configuración (por defecto: herramientas.conf junto al script)
#   -o  carpeta de salida (por defecto: auditoria-<fecha>)
#   -n  simulación: valida la configuración y enseña los comandos de la primera web, sin enviar nada
#   -s  sin panel: lo lanza en esta terminal, sin tmux
#
# Salida, una carpeta por web:  <salida>/<host>/{recon,nmap,fuzz,logs}/
#   logs/<paso>.log = salida completa de cada herramienta · <salida>/run.log · <salida>/resumen.tsv
#
# Modos internos (los usa el propio script dentro de tmux): --motor, --paso, --panel, --visor, --resumen

set -uo pipefail

SELF="$(readlink -f "$0")"
BASE_DIR="$(dirname "$SELF")"
INTERNOS="http crtsh subs_todos js waf ffuf_repetir"
HUECOS_FIJOS="url host root out rate delay_ms"

# ════════════════════════════════════════════════════════════════════════════════
#  Utilidades comunes
# ════════════════════════════════════════════════════════════════════════════════
die()   { echo "ERROR: $*" >&2; exit 1; }
has()   { command -v "$1" >/dev/null 2>&1; }
trim()  { local s="$1"; s="${s#"${s%%[![:space:]]*}"}"; s="${s%"${s##*[![:space:]]}"}"; printf '%s' "$s"; }
fmt_t() { local s=${1:-0}; ((s < 0)) && s=0; printf '%02d:%02d:%02d' $((s / 3600)) $((s % 3600 / 60)) $((s % 60)); }

# Lee el fichero de webs y devuelve una URL limpia por línea (sin / final, sin duplicados)
parse_targets() {
    local re='^https?://(([A-Za-z0-9-]+\.)+[A-Za-z]{2,}|localhost|[0-9]{1,3}(\.[0-9]{1,3}){3})(:[0-9]+)?(/[A-Za-z0-9._~/%+=,@-]*)?$'
    tr -d '\r' < "$1" | while IFS= read -r line; do
        line="$(trim "$line")"
        [[ -z "$line" || "$line" == \#* || "$line" =~ ^-+$ ]] && continue
        [[ "$line" =~ ^https?:// ]] || line="https://$line"
        line="${line%/}"
        if [[ "$line" =~ $re ]]; then
            echo "$line"
        else
            echo "Línea ignorada (no parece una web): $line" >&2
        fi
    done | awk '!seen[$0]++'
}

target_host() { local h="${1#*://}"; h="${h%%/*}"; echo "${h%%:*}"; }
target_root() {
    local h; h="$(target_host "$1")"
    if [[ "$h" =~ ^[0-9.]+$ || "$h" == localhost ]]; then echo "$h"
    else awk -F. '{print $(NF-1)"."$NF}' <<< "$h"; fi      # ojo con .co.uk y similares
}
target_dir()  { local d="${1#*://}"; echo "${d//[\/:]/_}"; }   # host, o host_ruta si la URL lleva ruta

# ── Configuración ───────────────────────────────────────────────────────────────
declare -A CFG_VARS=()
STEP_NAME=(); STEP_TYPE=(); STEP_BIN=(); STEP_ARGS=(); STEP_ON=()

load_config() {
    local file="$1" n=0 line mark rest f_name f_type f_bin f_args
    [[ -f "$file" ]] || die "no existe el fichero de configuración: $file"
    while IFS= read -r line || [[ -n "$line" ]]; do
        n=$((n + 1)); line="${line%$'\r'}"
        [[ "$line" =~ ^[[:space:]]*(#|$) ]] && continue
        if [[ "$line" =~ ^[[:space:]]*\[([xX[:space:]]?)\][[:space:]]*(.*)$ ]]; then
            mark="${BASH_REMATCH[1]}"; rest="${BASH_REMATCH[2]}"
            IFS='|' read -r f_name f_type f_bin f_args <<< "$rest"
            f_name="$(trim "$f_name")"; f_type="$(trim "${f_type:-}")"
            f_bin="$(trim "${f_bin:-}")"; f_args="$(trim "${f_args:-}")"
            [[ "$f_name" =~ ^[A-Za-z0-9_-]+$ ]]   || die "$file:$n: nombre no válido «$f_name»"
            [[ "$f_type" =~ ^(pasivo|red|web)$ ]] || die "$file:$n: tipo «$f_type» (usa pasivo, red o web)"
            [[ -n "$f_bin" ]]                     || die "$file:$n: falta el binario"
            [[ "$f_name" != http ]] || die "$file:$n: «http» es automático (se comprueba antes del primer paso web), no va en la configuración"
            if [[ "$f_bin" == interno && " $INTERNOS " != *" $f_name "* ]]; then
                die "$file:$n: «$f_name» no es un paso interno (internos: $INTERNOS)"
            fi
            STEP_NAME+=("$f_name"); STEP_TYPE+=("$f_type"); STEP_BIN+=("$f_bin"); STEP_ARGS+=("$f_args")
            [[ "$mark" =~ [xX] ]] && STEP_ON+=(1) || STEP_ON+=(0)
        elif [[ "$line" =~ ^[[:space:]]*([A-Za-z_][A-Za-z0-9_]*)=(.*)$ ]]; then
            CFG_VARS["${BASH_REMATCH[1]}"]="$(trim "${BASH_REMATCH[2]}")"
        else
            die "$file:$n: línea no entendida: $line"
        fi
    done < "$file"
    check_placeholders
}

# Todos los {huecos} de los argumentos deben existir
check_placeholders() {
    local i h
    for i in "${!STEP_NAME[@]}"; do
        while read -r h; do
            [[ -z "$h" ]] && continue
            h="${h:1:-1}"
            [[ " $HUECOS_FIJOS " == *" $h "* || -n "${CFG_VARS[$h]+x}" ]] \
                || die "paso «${STEP_NAME[$i]}»: el hueco {$h} no existe (ni fijo ni variable)"
        done < <(grep -oE '\{[A-Za-z_][A-Za-z0-9_]*\}' <<< "${STEP_ARGS[$i]}")
    done
}

# Deja solo los pasos marcados con [X] y mete la comprobación HTTP antes del primer paso web
build_steps() {
    local -a n=() t=() b=() a=(); local i http_done=false
    for i in "${!STEP_NAME[@]}"; do
        [[ "${STEP_ON[$i]}" == 1 ]] || continue
        if [[ "${STEP_TYPE[$i]}" == web && $http_done == false ]]; then
            n+=(http); t+=(web); b+=(interno); a+=(""); http_done=true
        fi
        n+=("${STEP_NAME[$i]}"); t+=("${STEP_TYPE[$i]}"); b+=("${STEP_BIN[$i]}"); a+=("${STEP_ARGS[$i]}")
    done
    STEP_NAME=("${n[@]}"); STEP_TYPE=("${t[@]}"); STEP_BIN=("${b[@]}"); STEP_ARGS=("${a[@]}")
}

# Ruta real del binario, o vacío si no existe
resolve_bin() {
    local b="${1/#\~/$HOME}"
    if [[ "$b" == */* ]]; then [[ -x "$b" ]] && echo "$b"
    else command -v "$b" 2>/dev/null || true; fi
}

# Qué necesita cada paso interno
internal_deps() {
    case "$1" in
        http|js)      echo curl ;;
        crtsh)        echo "curl jq" ;;
        waf)          echo wafw00f ;;
        ffuf_repetir) echo "ffuf jq" ;;
        *)            echo "" ;;
    esac
}

# Devuelve "" si el paso se puede lanzar, o lo que falta
missing_for_step() {
    local i=$1 d miss=""
    if [[ "${STEP_BIN[$i]}" == interno ]]; then
        for d in $(internal_deps "${STEP_NAME[$i]}"); do has "$d" || miss+="$d "; done
    else
        [[ -n "$(resolve_bin "${STEP_BIN[$i]}")" ]] || miss="${STEP_BIN[$i]}"
    fi
    trim "$miss"
}

# {hueco} -> ${P_hueco}: el valor lo expande bash al ejecutar, nunca se interpreta como código
args_to_eval() { sed -E 's/\{([A-Za-z_][A-Za-z0-9_]*)\}/${P_\1}/g' <<< "$1"; }

# {hueco} -> valor, solo para enseñarlo en pantalla y en los logs
args_visible() {
    local s="$1" k v
    for k in $HUECOS_FIJOS "${!CFG_VARS[@]}"; do
        v="P_$k"; s="${s//"{$k}"/${!v-}}"
    done
    printf '%s' "$s"
}

export_config_vars() {
    local k; for k in "${!CFG_VARS[@]}"; do export "P_$k=${CFG_VARS[$k]}"; done
}

# Wordlists WL_*: copia sin la / inicial si hace falta
prepare_wordlists() {
    local k src dst
    mkdir -p "$1"
    for k in "${!CFG_VARS[@]}"; do
        [[ "$k" == WL_* ]] || continue
        src="${CFG_VARS[$k]/#\~/$HOME}"
        [[ -f "$src" ]] || continue
        if grep -q '^/' "$src"; then
            dst="$1/$k.txt"; sed 's#^/##' "$src" > "$dst"; export "P_$k=$dst"
        fi
    done
}

set_target_vars() {   # $1 = url, $2 = carpeta de salida
    export P_url="$1" P_host P_root P_out
    P_host="$(target_host "$1")"; P_root="$(target_root "$1")"; P_out="$2/$(target_dir "$1")"
}

set_rate_vars() {
    local r="${CFG_VARS[RATE]:-5}"
    [[ -f "$P_out/.rate" ]] && r="$(cat "$P_out/.rate")"
    export P_rate="$r" P_delay_ms=$((1000 / (r > 0 ? r : 1)))
}

# ════════════════════════════════════════════════════════════════════════════════
#  Pasos internos (se ejecutan con --paso, con las variables P_* en el entorno)
# ════════════════════════════════════════════════════════════════════════════════
res() { echo "$*" > "$P_out/.res_$PASO_NAME"; echo "→ $*"; }

interno_http() {
    local code
    code="$(curl -sk -o "$P_out/recon/welcome.html" -D "$P_out/recon/headers.txt" -w '%{http_code}' \
            --max-time "${P_TIMEOUT:-10}" -A "${P_UA:-Mozilla/5.0}" -L "$P_url/" || true)"
    echo "$code" > "$P_out/.http_code"
    res "HTTP $code"
    [[ "$code" != 000 ]]
}

interno_crtsh() {
    if [[ "$P_root" =~ ^[0-9.]+$ || "$P_root" == localhost ]]; then res "no aplica (IP)"; return 0; fi
    local cache="$P_rundir/.estado/crtsh_$P_root.txt"
    if [[ ! -s "$cache" ]]; then
        echo "Consultando crt.sh para $P_root…"
        curl -s --max-time 60 "https://crt.sh/?q=%25.$P_root&output=json" \
            | jq -r '.[].name_value' 2>/dev/null | tr 'A-Z' 'a-z' | sed 's/^\*\.//' | sort -u > "$cache"
    else
        echo "crt.sh ya consultado para $P_root: se reutiliza"
    fi
    cp "$cache" "$P_out/recon/crtsh.txt"
    res "$(wc -l < "$P_out/recon/crtsh.txt") nombres"
    [[ -s "$cache" ]]
}

interno_subs_todos() {
    cat "$P_out/recon/crtsh.txt" "$P_out/recon/subs.txt" 2>/dev/null | sort -u > "$P_out/recon/subs_todos.txt"
    res "$(wc -l < "$P_out/recon/subs_todos.txt") subdominios únicos (solo información, fuera del alcance)"
}

interno_js() {
    local d="$P_out/recon" origin p js f round count
    origin="$(grep -oE '^https?://[^/]+' <<< "$P_url")"
    grep -oE '(src|href)="[^"]+\.js(\?[^"]*)?"' "$d/welcome.html" 2>/dev/null \
        | sed -E 's/^(src|href)="//; s/"$//' | sort -u \
        | while read -r p; do
            case "$p" in
                http://*|https://*) echo "$p" ;;
                //*) echo "https:$p" ;;
                /*)  echo "$origin$p" ;;
                *)   echo "$P_url/$p" ;;
            esac
          done > "$d/js_urls.txt"
    for round in 1 2; do
        echo "Vuelta $round: $(wc -l < "$d/js_urls.txt") JS en la lista"
        while read -r js; do
            [[ "$js" == "$origin"/* ]] || { echo "  fuera del host, no se descarga: $js"; continue; }
            f="$d/js/$(basename "${js%%\?*}")"
            [[ -f "$f" ]] && continue
            echo "  $js"
            curl -sk --max-time "${P_TIMEOUT:-10}" -A "${P_UA:-Mozilla/5.0}" -o "$f" "$js" || true
            sleep 0.2
        done < "$d/js_urls.txt"
        [[ $round == 2 ]] && break
        grep -ohE '/?_next/static/[A-Za-z0-9/_.~-]+\.js' "$d/js/"*.js 2>/dev/null \
            | sed 's#^/##' | sort -u | sed "s#^#$origin/#" >> "$d/js_urls.txt"
        sort -u -o "$d/js_urls.txt" "$d/js_urls.txt"
    done
    {
        echo "## Rutas /api";       grep -ohE '"/api/[^"]*"' "$d/js/"*.js 2>/dev/null | sort -u
        echo "## URLs absolutas";   grep -ohE 'https?://[A-Za-z0-9._~:/?#@!$&+=%-]+' "$d/js/"*.js 2>/dev/null | sort -u
        echo "## NEXT_PUBLIC_*";    grep -ohE 'NEXT_PUBLIC_[A-Z0-9_]+' "$d/js/"*.js 2>/dev/null | sort -u
        echo "## sourceMappingURL"; grep -oHE 'sourceMappingURL=[^ "]+' "$d/js/"*.js 2>/dev/null | sort -u
    } > "$d/js_hallazgos.txt"
    grep -oHE 'createServerReference\)\("[0-9a-f]{40,}"[^)]{0,200}' "$d/js/"*.js 2>/dev/null \
        | sort -u > "$d/server_actions.txt"
    count="$(find "$d/js" -name '*.js' | wc -l)"
    res "$count JS · $(wc -l < "$d/server_actions.txt") server actions"
}

interno_waf() {
    local rate="${P_RATE:-5}"
    wafw00f "$P_url" 2>&1 | tee "$P_out/recon/waf.txt"
    if grep -q "is behind" "$P_out/recon/waf.txt"; then
        rate=$((rate / 2 > 0 ? rate / 2 : 1)); echo "$rate" > "$P_out/.rate"
        res "WAF detectado: ritmo bajado a $rate/s"
    else
        res "sin WAF detectado"
    fi
}

interno_ffuf_repetir() {
    local f words="$P_out/fuzz/repetir.txt"
    for f in "$P_out"/fuzz/ffuf_*.json; do
        [[ -s "$f" && "$f" != */ffuf_repetir.json ]] || continue
        jq -r '.results[] | select(.status==429 or .status==502 or .status==503) | .input.FUZZ' "$f"
    done | sort -u > "$words"
    if [[ ! -s "$words" ]]; then res "0 palabras frenadas: nada que repetir"; return 0; fi
    echo "$(wc -l < "$words") palabras frenadas (429/502/503): se repiten a ${P_REPEAT_RATE:-1}/s"
    ffuf -u "$P_url/FUZZ" -w "$words" -rate "${P_REPEAT_RATE:-1}" -t 1 -timeout "${P_TIMEOUT:-10}" \
         -mc all -fc "${P_FILTRO:-404}" -H "User-Agent: ${P_UA:-Mozilla/5.0}" \
         -o "$P_out/fuzz/ffuf_repetir.json" -of json -noninteractive
}

# Modo --paso: ejecuta un paso (llamado por el motor con setsid)
run_step() {
    if [[ "$PASO_BIN" == interno ]]; then
        "interno_$PASO_NAME"
    else
        eval "exec \"\$PASO_BIN\" $PASO_ARGS"
    fi
}

# Resultado corto de un paso, para el panel y el resumen
step_result() {   # $1 = carpeta de la web, $2 = paso
    local f
    [[ -f "$1/.res_$2" ]] && { cat "$1/.res_$2"; return; }
    for f in "$1"/{recon,nmap,fuzz}/"$2".{json,nmap,txt}; do
        [[ -f "$f" ]] || continue
        case "$f" in
            *.json) if jq -e '.results' "$f" >/dev/null 2>&1; then echo "$(jq '.results | length' "$f") resultados"; return; fi ;;
            *.nmap) echo "$(grep -cE '^[0-9]+/(tcp|udp) +open' "$f") puertos abiertos"; return ;;
        esac
        echo "$(wc -l < "$f") líneas"; return
    done
    echo "-"
}

# ════════════════════════════════════════════════════════════════════════════════
#  Motor: recorre webs y pasos, y escribe el estado que lee el panel
# ════════════════════════════════════════════════════════════════════════════════
STATE_KEYS="OBJ_IDX OBJ_TOTAL OBJ_URL PASO_IDX PASO_TOTAL PASO_NAME PASO_TYPE PASO_CMD PASO_LOG PASO_INICIO PASO_PGID ESTADO INICIO FIN"

set_state() {
    local kv k
    for kv in "$@"; do printf -v "S_${kv%%=*}" '%s' "${kv#*=}"; done
    { for k in $STATE_KEYS; do local n="S_$k"; printf '%s=%q\n' "$k" "${!n-}"; done; } > "$EST/estado.tmp"
    mv -f "$EST/estado.tmp" "$EST/estado.env"
}

mlog() { echo "[$(date '+%F %T')] $*" | tee -a "$OUT_DIR/run.log"; }

write_summary() {
    local -a urls; mapfile -t urls < "$EST/webs.txt"
    {
        printf "web\tpaso\testado\tduracion\tresultado\n"
        while IFS=$'\t' read -r oi name st dur r; do
            printf "%s\t%s\t%s\t%s\t%s\n" "${urls[$((oi - 1))]}" "$name" "$st" "$dur" "$r"
        done < "$EST/pasos.tsv"
    } > "$OUT_DIR/resumen.tsv"
}

# Espera $1 segundos atendiendo a saltar/parar/pausa
wait_secs() {
    local left=$1
    while ((left > 0)); do
        [[ -f "$EST/parar" || -f "$EST/saltar" ]] && break
        [[ -f "$EST/pausa" ]] || left=$((left - 1))
        sleep 1
    done
    rm -f "$EST/saltar"
}

motor() {
    OUT_DIR="$1"; EST="$OUT_DIR/.estado"
    load_config "$EST/herramientas.conf"; build_steps
    export_config_vars; prepare_wordlists "$EST/wl"
    export P_rundir="$OUT_DIR"
    local -a urls; mapfile -t urls < "$EST/webs.txt"
    local nt=${#urls[@]} ns=${#STEP_NAME[@]} i j url dir name st rc pid t0 dur miss code r
    : > "$EST/pasos.tsv"
    printf '%s\n' "${STEP_NAME[@]}" > "$EST/pasos_def.txt"
    set_state ESTADO=corriendo INICIO="$(date +%s)" OBJ_TOTAL="$nt" PASO_TOTAL="$ns"
    mlog "Inicio. Webs: $nt | pasos por web: $ns | configuración: $EST/herramientas.conf"

    for ((i = 0; i < nt; i++)); do
        [[ -f "$EST/parar" ]] && break
        url="${urls[$i]}"
        if ((i > 0)); then
            set_state OBJ_IDX="$((i + 1))" OBJ_URL="$url" PASO_IDX=0 PASO_NAME="pausa entre webs (${P_PAUSA:-30}s)" \
                      PASO_TYPE=- PASO_CMD="sleep ${P_PAUSA:-30}" PASO_LOG="" PASO_INICIO="$(date +%s)" PASO_PGID=""
            wait_secs "${P_PAUSA:-30}"
        fi
        set_target_vars "$url" "$OUT_DIR"; dir="$P_out"
        mkdir -p "$dir/recon/js" "$dir/nmap" "$dir/fuzz" "$dir/logs"
        code=""
        mlog "=================== [$((i + 1))/$nt] $url ==================="

        for ((j = 0; j < ns; j++)); do
            [[ -f "$EST/parar" ]] && break 2
            while [[ -f "$EST/pausa" ]]; do sleep 1; done
            name="${STEP_NAME[$j]}"; t0=$(date +%s)
            miss="$(missing_for_step "$j")"
            if [[ -n "$miss" ]]; then
                st="falta"; r="falta: $miss"; mlog "  [$name] saltado: falta $miss"
            elif [[ "${STEP_TYPE[$j]}" == web && "$code" == 000 ]]; then
                st="sin_web"; r="la web no responde"; mlog "  [$name] saltado: la web no responde"
            else
                set_rate_vars
                local log="$dir/logs/$name.log" vis evalargs bin
                if [[ "${STEP_BIN[$j]}" == interno ]]; then
                    vis="(interno) $name"; evalargs=""; bin=interno
                else
                    bin="$(resolve_bin "${STEP_BIN[$j]}")"
                    vis="$bin $(args_visible "${STEP_ARGS[$j]}")"; evalargs="$(args_to_eval "${STEP_ARGS[$j]}")"
                fi
                { echo "### $(date '+%F %T') · $name"; echo "### $vis"; echo; } > "$log"
                set_state OBJ_IDX="$((i + 1))" OBJ_URL="$url" PASO_IDX="$((j + 1))" PASO_NAME="$name" \
                          PASO_TYPE="${STEP_TYPE[$j]}" PASO_CMD="$vis" PASO_LOG="$log" PASO_INICIO="$t0" PASO_PGID=""
                mlog "  [$name] empieza: $vis"
                PASO_NAME="$name" PASO_BIN="$bin" PASO_ARGS="$evalargs" \
                    setsid "$SELF" --paso >> "$log" 2>&1 < /dev/null &
                pid=$!
                set_state PASO_PGID="$pid"
                # wait vuelve también si el paso se pausa (SIGSTOP): se repite hasta que termine de verdad
                while :; do wait "$pid"; rc=$?; kill -0 "$pid" 2>/dev/null || break; sleep 1; done
                set_state PASO_PGID=""
                rm -f "$EST/pausa"
                if [[ -f "$EST/saltar" ]]; then st="saltado"; rm -f "$EST/saltar"
                elif [[ -f "$EST/parar" ]]; then st="parado"
                elif ((rc == 0)); then st="ok"
                else st="error($rc)"; fi
                [[ "$name" == http ]] && code="$(cat "$dir/.http_code" 2>/dev/null || echo 000)"
                r="$(step_result "$dir" "$name")"
                mlog "  [$name] $st · $(fmt_t $(($(date +%s) - t0))) · $r"
            fi
            dur=$(($(date +%s) - t0))
            printf '%s\t%s\t%s\t%s\t%s\n' "$((i + 1))" "$name" "$st" "$(fmt_t "$dur")" "$r" >> "$EST/pasos.tsv"
            write_summary
        done
    done

    write_summary
    local fin; fin="$(date +%s)"
    if [[ -f "$EST/parar" ]]; then set_state ESTADO=parado FIN="$fin" PASO_LOG="" PASO_CMD=""; mlog "Parado por el usuario."
    else set_state ESTADO=terminado FIN="$fin" PASO_LOG="" PASO_CMD=""; mlog "Fin."; fi
    mlog "Resumen en $OUT_DIR/resumen.tsv"
    column -t -s $'\t' "$OUT_DIR/resumen.tsv"
}

# ════════════════════════════════════════════════════════════════════════════════
#  Panel (arriba) y visor de salida en vivo (abajo)
# ════════════════════════════════════════════════════════════════════════════════
C_R=$'\e[0m'; C_B=$'\e[1m'; C_D=$'\e[2m'; C_G=$'\e[32m'; C_Y=$'\e[33m'; C_RED=$'\e[31m'; C_C=$'\e[36m'; EOL=$'\e[K'

bar() {   # bar <hecho> <total> <ancho>
    local d=${1:-0} t=${2:-0} w=${3:-30} f p
    ((t > 0)) || { printf '[%*s]' "$w" ''; return; }
    ((d > t)) && d=$t
    f=$((d * w / t)); p=$((d * 100 / t))
    printf '[%s%s] %3d%%' "$(printf '%*s' "$f" '' | tr ' ' '#')" "$(printf '%*s' $((w - f)) '' | tr ' ' '.')" "$p"
}

# Progreso de la herramienta leído de su log: ffuf, gobuster y nmap
tool_progress() {
    local last
    [[ -f "${1:-}" ]] || return 0
    last="$(tail -c 4000 "$1" 2>/dev/null | tr '\r' '\n' \
            | grep -aoE 'Progress: \[?[0-9]+ ?/ ?[0-9]+|About [0-9.]+% done' | tail -1)"
    if [[ "$last" =~ ([0-9]+)\ ?/\ ?([0-9]+) ]]; then echo "${BASH_REMATCH[1]} ${BASH_REMATCH[2]}"
    elif [[ "$last" =~ About\ ([0-9]+) ]]; then echo "${BASH_REMATCH[1]} 100"; fi
}

load_state() {
    local k; for k in $STATE_KEYS SESSION PANEL_PANE VISOR_PANE; do printf -v "$k" '%s' ""; done
    # shellcheck disable=SC1090
    [[ -f "$EST/estado.env" ]] && source "$EST/estado.env"
    [[ -f "$EST/tmux.env" ]] && source "$EST/tmux.env"
    return 0
}

draw_panel() {
    local cols now line i n st icon tp dt pr name oi
    cols=$(tput cols 2>/dev/null || echo 100); now=$(date +%s)
    line="$(printf '%*s' "$cols" '' | tr ' ' '-')"
    local -a urls=() defs=(); [[ -f "$EST/webs.txt" ]] && mapfile -t urls < "$EST/webs.txt"
    [[ -f "$EST/pasos_def.txt" ]] && mapfile -t defs < "$EST/pasos_def.txt"
    declare -A ST=() RS=() DU=()
    local done_total=0 done_target=0
    if [[ -f "$EST/pasos.tsv" ]]; then
        while IFS=$'\t' read -r oi name st dt pr; do
            ST["$oi|$name"]="$st"; RS["$oi|$name"]="$pr"; DU["$oi|$name"]="$dt"
            done_total=$((done_total + 1)); [[ "$oi" == "${OBJ_IDX:-0}" ]] && done_target=$((done_target + 1))
        done < "$EST/pasos.tsv"
    fi

    local estado_txt="$ESTADO"
    [[ -f "$EST/pausa" ]] && estado_txt="PAUSADO"
    case "$estado_txt" in
        corriendo) estado_txt="${C_Y}en curso${C_R}" ;; PAUSADO) estado_txt="${C_Y}${C_B}PAUSADO${C_R}" ;;
        terminado) estado_txt="${C_G}${C_B}terminado${C_R}" ;; parado) estado_txt="${C_RED}${C_B}parado${C_R}" ;;
        "") estado_txt="arrancando…" ;;
    esac

    printf '%s\n' "${C_B} FUZZ-TARGETS${C_R} · $(basename "$OUT_DIR") · $estado_txt · total $(fmt_t $((${FIN:-$now} - ${INICIO:-now})))$EOL"
    printf '%s\n' "${C_D}$line${C_R}$EOL"
    printf '%s\n' " ${C_B}Web  ${C_R}   [${OBJ_IDX:-0}/${OBJ_TOTAL:-0}]  ${C_C}${OBJ_URL:-}${C_R}$EOL"
    if [[ -n "${FIN:-}" ]]; then
        printf '%s\n' " ${C_B}Paso ${C_R}   ${C_D}ninguno: ${ESTADO}${C_R}$EOL"
    else
        printf '%s\n' " ${C_B}Paso ${C_R}   [${PASO_IDX:-0}/${PASO_TOTAL:-0}]  ${C_B}${PASO_NAME:-}${C_R} (${PASO_TYPE:-}) · $(fmt_t $((now - ${PASO_INICIO:-now})))$EOL"
    fi
    printf '%s\n' " ${C_B}Comando${C_R}  ${C_D}$(cut -c1-$((cols - 11)) <<< "${PASO_CMD:-}")${C_R}$EOL"
    tp="$(tool_progress "${PASO_LOG:-}")"
    if [[ -n "$tp" ]]; then
        printf '%s\n' " ${C_B}Herram.${C_R}  $(bar ${tp% *} ${tp#* } 30)  ${tp% *}/${tp#* }$EOL"
    else
        printf '%s\n' " ${C_B}Herram.${C_R}  ${C_D}(sin barra de progreso: mira la salida con [v])${C_R}$EOL"
    fi
    printf '%s\n' " ${C_B}Esta web${C_R} $(bar "$done_target" "${PASO_TOTAL:-0}" 30)  $done_target/${PASO_TOTAL:-0} pasos$EOL"
    printf '%s\n' " ${C_B}Total${C_R}    $(bar "$done_total" $(( ${OBJ_TOTAL:-0} * ${PASO_TOTAL:-0} )) 30)  $done_total/$(( ${OBJ_TOTAL:-0} * ${PASO_TOTAL:-0} )) pasos$EOL"
    printf '%s\n' "${C_D}$line${C_R}$EOL"

    # Pasos de la web actual
    n=0
    for name in "${defs[@]}"; do
        n=$((n + 1)); st="${ST["${OBJ_IDX:-0}|$name"]-}"
        if [[ -n "$st" ]]; then
            case "$st" in
                ok) icon="${C_G}✔${C_R}" ;; saltado|sin_web|falta) icon="${C_Y}⤼${C_R}" ;; *) icon="${C_RED}✗${C_R}" ;;
            esac
            printf '%s\n' "  $icon $(printf '%-16s %-9s %s  %s' "$name" "$st" "${DU["${OBJ_IDX:-0}|$name"]}" "${RS["${OBJ_IDX:-0}|$name"]}" | cut -c1-$((cols - 5)))$EOL"
        elif [[ "$name" == "${PASO_NAME:-}" && "${ESTADO:-}" == corriendo ]]; then
            printf '%s\n' "  ${C_Y}▶${C_R} ${C_B}$(printf '%-16s' "$name")${C_R} en curso$EOL"
        else
            printf '%s\n' "  ${C_D}· $name${C_R}$EOL"
        fi
    done
    printf '%s\n' "${C_D}$line${C_R}$EOL"

    # Webs
    for i in "${!urls[@]}"; do
        oi=$((i + 1)); n=0
        for name in "${defs[@]}"; do [[ -n "${ST["$oi|$name"]-}" ]] && n=$((n + 1)); done
        if ((n == ${#defs[@]} && n > 0)); then icon="${C_G}✔${C_R}"
        elif [[ "$oi" == "${OBJ_IDX:-}" ]]; then icon="${C_Y}▶${C_R}"
        else icon="${C_D}·${C_R}"; fi
        printf '%s\n' "  $icon $oi. ${urls[$i]}  ${C_D}($n/${#defs[@]})${C_R}$EOL"
    done
    printf '%s\n' "${C_D}$line${C_R}$EOL"
    if [[ "${ESTADO:-}" == terminado || "${ESTADO:-}" == parado ]]; then
        printf '%s\n' " ${C_B}[v]${C_R} salida  ${C_B}[g]${C_R} log general  ${C_B}[r]${C_R} resumen  ${C_B}[x]${C_R} cerrar sesión   ${C_D}Ctrl+b d: segundo plano${C_R}$EOL"
    else
        printf '%s\n' " ${C_B}[v]${C_R} salida  ${C_B}[g]${C_R} herram./log general  ${C_B}[r]${C_R} resumen  ${C_B}[p]${C_R} pausa/seguir  ${C_B}[s]${C_R} saltar paso  ${C_B}[q]${C_R} parar todo   ${C_D}Ctrl+b d: segundo plano${C_R}$EOL"
    fi
}

ask_yes() {   # pregunta en la última línea del panel
    local k
    printf '\n %s%s (s/n)%s ' "$C_Y$C_B" "$1" "$C_R"
    read -rsn1 k; [[ "$k" == s || "$k" == S ]]
}

zoomed() { [[ "$(tmux display -p -t "$1" '#{window_zoomed_flag}' 2>/dev/null)" == 1 ]]; }

toggle_visor_mode() {
    if [[ "$(cat "$EST/visor_modo" 2>/dev/null)" == general ]]; then echo herramienta > "$EST/visor_modo"
    else echo general > "$EST/visor_modo"; fi
}

panel() {
    OUT_DIR="$1"; EST="$OUT_DIR/.estado"
    local key frame
    tput civis 2>/dev/null; trap 'tput cnorm 2>/dev/null' EXIT
    clear
    while :; do
        load_state
        frame="$(draw_panel)"
        printf '\e[H%s\n\e[J' "$frame"
        key=""; read -rsn1 -t 1 key || true
        case "$key" in
            v)  if ! zoomed "$VISOR_PANE"; then tmux select-pane -t "$VISOR_PANE"; tmux resize-pane -Z -t "$VISOR_PANE"; fi ;;
            g)  toggle_visor_mode ;;
            r)  tmux new-window -t "$SESSION" -n resumen "'$SELF' --resumen '$OUT_DIR'" ;;
            p)  if [[ -n "${PASO_PGID:-}" ]]; then
                    if [[ -f "$EST/pausa" ]]; then rm -f "$EST/pausa"; kill -CONT -- "-$PASO_PGID" 2>/dev/null
                    else touch "$EST/pausa"; kill -STOP -- "-$PASO_PGID" 2>/dev/null; fi
                elif [[ "${PASO_NAME:-}" == pausa* ]]; then
                    [[ -f "$EST/pausa" ]] && rm -f "$EST/pausa" || touch "$EST/pausa"
                fi ;;
            s)  if [[ "${ESTADO:-}" == corriendo ]] && ask_yes "¿Saltar el paso «${PASO_NAME:-}»?"; then
                    touch "$EST/saltar"
                    [[ -n "${PASO_PGID:-}" ]] && { kill -CONT -- "-$PASO_PGID"; kill -TERM -- "-$PASO_PGID"; } 2>/dev/null
                fi
                clear ;;
            q)  if [[ "${ESTADO:-}" == corriendo ]] && ask_yes "¿Parar TODO? Lo terminado queda guardado"; then
                    touch "$EST/parar"
                    [[ -n "${PASO_PGID:-}" ]] && { kill -CONT -- "-$PASO_PGID"; kill -TERM -- "-$PASO_PGID"; } 2>/dev/null
                fi
                clear ;;
            x)  if [[ "${ESTADO:-}" == terminado || "${ESTADO:-}" == parado ]] && ask_yes "¿Cerrar la sesión de tmux?"; then
                    tmux kill-session -t "$SESSION"
                fi
                clear ;;
        esac
    done
}

visor() {
    OUT_DIR="$1"; EST="$OUT_DIR/.estado"
    local cur="" tailpid="" mode target key
    trap '[[ -n "$tailpid" ]] && kill "$tailpid" 2>/dev/null' EXIT
    while :; do
        load_state
        mode="$(cat "$EST/visor_modo" 2>/dev/null || echo herramienta)"
        if [[ "$mode" == general ]]; then target="$OUT_DIR/run.log"; else target="${PASO_LOG:-}"; fi
        if [[ "$target" != "$cur" ]]; then
            [[ -n "$tailpid" ]] && kill "$tailpid" 2>/dev/null
            clear
            if [[ -n "$target" ]]; then
                printf '%s\n' "${C_B}── Salida en vivo ($mode): ${target#"$OUT_DIR"/} ──${C_R}   ${C_D}[v] ampliar/volver al panel · [g] herramienta/log general${C_R}"
                tail -n 40 -F "$target" 2>/dev/null & tailpid=$!
            else
                printf '%s\n' "${C_D}(ningún paso en marcha)${C_R}"; tailpid=""
            fi
            cur="$target"
        fi
        key=""; read -rsn1 -t 1 key || true
        case "$key" in
            v|q) zoomed "$VISOR_PANE" && tmux resize-pane -Z -t "$VISOR_PANE"; tmux select-pane -t "$PANEL_PANE" ;;
            g)   toggle_visor_mode ;;
        esac
    done
}

resumen_view() {
    OUT_DIR="$1"; EST="$OUT_DIR/.estado"
    write_summary 2>/dev/null
    { echo "Resumen (q para cerrar)"; echo; column -t -s $'\t' "$OUT_DIR/resumen.tsv"; } | less -SR
}

# ════════════════════════════════════════════════════════════════════════════════
#  Lanzador
# ════════════════════════════════════════════════════════════════════════════════
usage() { sed -n '2,15p' "$SELF" | sed 's/^# \{0,1\}//'; exit 1; }

lanzar() {
    local TARGETS_FILE="webs.txt" CONF_FILE="$BASE_DIR/herramientas.conf" DRY_RUN=false NO_PANEL=false opt
    OUT_DIR="auditoria-$(date +%Y%m%d-%H%M%S)"
    while getopts "f:C:o:nsh" opt; do
        case "$opt" in
            f) TARGETS_FILE="$OPTARG" ;; C) CONF_FILE="$OPTARG" ;; o) OUT_DIR="$OPTARG" ;;
            n) DRY_RUN=true ;; s) NO_PANEL=true ;; *) usage ;;
        esac
    done

    [[ -f "$TARGETS_FILE" ]] || { echo "No existe el fichero de webs: $TARGETS_FILE"; usage; }
    local -a urls; mapfile -t urls < <(parse_targets "$TARGETS_FILE")
    ((${#urls[@]} > 0)) || die "el fichero no tiene ninguna web válida"
    load_config "$CONF_FILE"
    local -a all_name=("${STEP_NAME[@]}") all_on=("${STEP_ON[@]}") all_bin=("${STEP_BIN[@]}")
    build_steps
    ((${#STEP_NAME[@]} > 0)) || die "no hay ninguna herramienta marcada con [X] en $CONF_FILE"

    echo "Webs (${#urls[@]}):"
    local u i miss
    for u in "${urls[@]}"; do echo "  - $u  ->  $OUT_DIR/$(target_dir "$u")/"; done
    echo; echo "Pasos por web (${#STEP_NAME[@]}), en orden:"
    for i in "${!STEP_NAME[@]}"; do
        miss="$(missing_for_step "$i")"
        if [[ -n "$miss" ]]; then printf '  %2d. %-16s %-7s FALTA: %s (se saltará)\n' $((i + 1)) "${STEP_NAME[$i]}" "${STEP_TYPE[$i]}" "$miss"
        else printf '  %2d. %-16s %-7s %s\n' $((i + 1)) "${STEP_NAME[$i]}" "${STEP_TYPE[$i]}" "${STEP_BIN[$i]}"; fi
    done
    for i in "${!all_name[@]}"; do
        [[ "${all_on[$i]}" == 0 ]] && printf '   -  %-16s [ ] desmarcado\n' "${all_name[$i]}"
    done
    local k wl_missing=""
    for k in "${!CFG_VARS[@]}"; do
        [[ "$k" == WL_* && ! -f "${CFG_VARS[$k]/#\~/$HOME}" ]] && wl_missing+="  $k=${CFG_VARS[$k]}\n"
    done
    [[ -n "$wl_missing" ]] && printf '\nAVISO: estas wordlists no existen (sudo apt install seclists):\n%b' "$wl_missing"

    if $DRY_RUN; then
        export_config_vars
        set_target_vars "${urls[0]}" "$OUT_DIR"; set_rate_vars
        echo; echo "Comandos para la primera web (simulación, no se envía nada):"
        for i in "${!STEP_NAME[@]}"; do
            if [[ "${STEP_BIN[$i]}" == interno ]]; then printf '  %-16s (interno)\n' "${STEP_NAME[$i]}"
            else printf '  %-16s %s %s\n' "${STEP_NAME[$i]}" "${STEP_BIN[$i]}" "$(args_visible "${STEP_ARGS[$i]}")"; fi
        done
        exit 0
    fi

    has curl || die "falta curl"; has jq || die "falta jq"
    $NO_PANEL || has tmux || die "falta tmux (o usa -s para lanzarlo sin panel)"

    echo
    local answer
    read -r -p "¿Tienes el alcance por escrito para TODAS estas webs? Escribe SI para seguir: " answer
    [[ "$answer" == "SI" ]] || { echo "Cancelado."; exit 1; }

    mkdir -p "$OUT_DIR/.estado"
    OUT_DIR="$(readlink -f "$OUT_DIR")"; EST="$OUT_DIR/.estado"
    cp "$CONF_FILE" "$EST/herramientas.conf"            # la configuración usada queda como evidencia
    printf '%s\n' "${urls[@]}" > "$EST/webs.txt"
    rm -f "$EST/parar" "$EST/saltar" "$EST/pausa"
    echo herramienta > "$EST/visor_modo"

    if $NO_PANEL; then exec "$SELF" --motor "$OUT_DIR"; fi

    local S PP VP
    S="fuzz-$(basename "$OUT_DIR")"; S="${S//[^A-Za-z0-9_-]/_}"
    tmux has-session -t "$S" 2>/dev/null && die "ya existe la sesión tmux $S"
    tmux new-session -d -s "$S" -n panel -x "$(tput cols)" -y "$(tput lines)" "'$SELF' --panel '$OUT_DIR'"
    PP="$(tmux display -p -t "$S:panel" '#{pane_id}')"
    VP="$(tmux split-window -v -l 40% -t "$PP" -P -F '#{pane_id}' "'$SELF' --visor '$OUT_DIR'")"
    printf 'SESSION=%q\nPANEL_PANE=%q\nVISOR_PANE=%q\n' "$S" "$PP" "$VP" > "$EST/tmux.env"
    tmux new-window -d -t "$S" -n motor "'$SELF' --motor '$OUT_DIR'; echo; read -rp 'Motor terminado. Enter para cerrar esta ventana.'"
    tmux set -t "$S" mouse on >/dev/null
    tmux select-pane -t "$PP"
    if [[ -n "${TMUX:-}" ]]; then tmux switch-client -t "$S"; else tmux attach -t "$S"; fi
}

# ════════════════════════════════════════════════════════════════════════════════
case "${1:-}" in
    --motor)   motor "$2" ;;
    --paso)    run_step ;;
    --panel)   panel "$2" ;;
    --visor)   visor "$2" ;;
    --resumen) resumen_view "$2" ;;
    *)         lanzar "$@" ;;
esac
