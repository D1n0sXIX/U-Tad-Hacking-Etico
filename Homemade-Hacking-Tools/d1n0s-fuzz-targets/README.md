# 🦖 d1n0s-fuzz-targets

Low-rate **recon + fuzzing cascade** over a list of web targets, with a live **tmux dashboard**.
For each target it chains passive recon, port scanning, front-end JS analysis, WAF detection and
path fuzzing, saving every result in a fixed folder layout so the evidence is easy to review and report.

Which tools run, in which order and with which flags is defined in a plain-text config file where
each tool is ticked `[X]` or unticked `[ ]`. New tools are added by copying a line.

> ⚠️ Only against targets you are **authorized in writing** to test. The script asks for that
> confirmation before sending anything, and runs one target at a time at a low rate by default.

---

## Flow (per target)

```
crt.sh → subfinder → gau → subdomains merge          (passive: public sources, no traffic to the target)
nmap quick → nmap full                                (network)
HTTP check → whatweb → front-end JS → WAF             (web: skipped if the target does not answer)
ffuf common → ffuf quickhits → retry throttled words → gobuster raft
```

- **Cascade**: each step feeds the next. If a WAF is detected the fuzzing rate is halved; words that got
  `429/502/503` (server throttling, not real paths) are retried at 1 req/s; JS files referenced by other
  JS files (Next.js / turbopack chunks) are downloaded in a second round.
- **Web steps** only run if the HTTP check answers; otherwise they are marked `sin_web`.
- **JS analysis** downloads only files from the target host (never from CDNs or third parties) and
  extracts `/api` routes, absolute URLs, `NEXT_PUBLIC_*` variables, source maps and Next.js Server Actions.

---

## Dashboard (tmux)

```
 FUZZ-TARGETS · client-audit · en curso · total 01:12:33
 ----------------------------------------------------------------------------
 Web      [2/4]  https://app.example.com
 Paso     [11/14]  ffuf_common (web) · 00:03:12
 Comando  ffuf -u https://app.example.com/FUZZ -w .../common.txt -rate 5 ...
 Herram.  [#########.....................]  33%  1580/4750
 Esta web [######################........]  71%  10/14 pasos
 Total    [#############.................]  43%  24/56 pasos
 ----------------------------------------------------------------------------
  ✔ crtsh            ok        00:00:03  189 nombres
  ✔ http             ok        00:00:01  HTTP 200
  ✔ js               ok        00:00:12  25 JS · 0 server actions
  ▶ ffuf_common      en curso
  · ffuf_quickhits
 ----------------------------------------------------------------------------
 [v] salida  [g] herram./log general  [r] resumen  [p] pausa/seguir  [s] saltar paso  [q] parar todo
```

Top pane: current target and step, exact command, progress bars (tool progress is parsed from the
ffuf / gobuster / nmap output), status of every step. Bottom pane: **live output** of the running tool.

| Key | Action |
|---|---|
| `v` | Zoom the live output to full screen / back to the dashboard |
| `g` | Switch the live output between the running tool and the general `run.log` |
| `r` | Open the summary table in a new window |
| `p` | Pause / resume the running tool (`SIGSTOP` / `SIGCONT` to its process group) |
| `s` | Skip the running step |
| `q` | Stop everything (finished steps are kept) |
| `x` | Close the tmux session once finished |

`Ctrl+b d` leaves it running in the background; `tmux attach -t fuzz-<output folder>` brings it back.
Mouse clicks on each pane also work.

---

## Usage

```bash
./fuzz-targets.sh -n -o client-audit     # dry run: validates the config, shows missing tools and the exact commands
./fuzz-targets.sh -o client-audit        # run with the dashboard
./fuzz-targets.sh -s -o client-audit     # run without dashboard, plain log in this terminal
```

| Flag | Meaning | Default |
|---|---|---|
| `-f` | Targets file, one per line | `webs.txt` |
| `-C` | Config file | `herramientas.conf` next to the script |
| `-o` | Output folder | `auditoria-<date>` |
| `-n` | Dry run, sends nothing | — |
| `-s` | No dashboard (no tmux) | — |

**Targets file** (`webs.txt`, see `webs.example.txt`): one target per line, with or without `https://`,
with or without trailing `/`. A path is allowed (`https://host/admin` fuzzes `/admin/FUZZ` and gets its own
folder). Empty lines, `#` comments and `---` separators are ignored; Windows line endings are fine.

---

## Config file (`herramientas.conf`)

```text
RATE=5
FILTRO=404,308
WL_COMMON=/usr/share/seclists/Discovery/Web-Content/common.txt

[X] ffuf_common   | web | ffuf     | -u {url}/FUZZ -w {WL_COMMON} -rate {rate} -fc {FILTRO} ... -o {out}/fuzz/ffuf_common.json
[ ] gobuster_raft | web | gobuster | dir -u {url} -w {WL_RAFT} --delay {delay_ms}ms ... -o {out}/fuzz/gobuster_raft.txt
```

- **Variables** `NAME=value`, used in the arguments as `{NAME}`. `WL_*` variables are wordlists: if their
  lines start with `/`, a copy without it is used (avoids `//path` requests).
- **Tools** `[X] name | type | binary | arguments`
  - `name`: also the name of its output file; the summary counts results in `{recon,nmap,fuzz}/<name>.json|.nmap|.txt`.
  - `type`: `pasivo` (public sources), `red` (ports, no HTTP needed), `web` (needs the target to answer).
  - `binary`: a name looked up in `PATH`, a path (`~/go/bin/gau`), or `interno` for built-in steps
    (`crtsh`, `subs_todos`, `js`, `waf`, `ffuf_repetir`).
  - `arguments`: placeholders `{url} {host} {root} {out} {rate} {delay_ms}` plus any variable. No shell
    redirections: use the tool's own output flag. Quote placeholders that may contain spaces (`"{UA}"`).
    Placeholders are expanded by bash as variables at run time, never parsed as code.

**Adding a tool**: copy a line, change name, binary and arguments, then check the resulting command with `-n`.

Ready-made tweaks:
- Next.js targets → `FILTRO=404,308` (Next.js answers `308` to every path with a trailing slash).
- Ports already scanned by someone else → untick `rapido` and `completo`.
- Lab / CTF (HTB, THM) where noise does not matter → raise `RATE` and untick the passive steps.

---

## Output layout

```
<output>/
├── run.log                 # everything that was launched, with timestamps
├── resumen.tsv             # one row per target and step: status, duration, result
├── .estado/                # dashboard state + copy of the config and targets used (evidence)
└── <host>/
    ├── recon/   crtsh.txt subs.txt subs_todos.txt urls.txt headers.txt welcome.html whatweb.txt
    │            waf.txt js/ js_urls.txt js_hallazgos.txt server_actions.txt
    ├── nmap/    rapido.{nmap,gnmap,xml} completo.{nmap,gnmap,xml}
    ├── fuzz/    ffuf_common.json ffuf_quickhits.json repetir.txt ffuf_repetir.json gobuster_raft.txt
    └── logs/    <step>.log    # full output of every tool
```

---

## Requirements

- **Required**: `bash` ≥ 4.4, `curl`, `jq`, `tmux` (only for the dashboard), `setsid` (util-linux).
- **Optional** (a missing tool is reported as `falta` and skipped): `ffuf`, `gobuster`, `nmap`, `subfinder`,
  `gau`, `whatweb`, `wafw00f`.
- **Wordlists**: SecLists (`sudo apt install seclists`).

All of them come with Kali Linux except `gau` (`go install github.com/lc/gau/v2/cmd/gau@latest`).

---

## How it works (internals)

- One script, several modes: the launcher creates a tmux session with three processes, all the same
  script: `--panel` (top pane), `--visor` (bottom pane, `tail -F` of the running step's log) and
  `--motor` (hidden window `motor`, runs the steps).
- Each step runs as `setsid fuzz-targets.sh --paso`, so it gets its own **process group**: pause, resume
  and skip send the signal to the whole group (the tool and anything it spawned).
- The engine writes its state to `.estado/estado.env` and `.estado/pasos.tsv`; the dashboard reads them every
  second. Pause / skip / stop are flag files (`.estado/pausa|saltar|parar`) plus signals.

## Known limitations

- Tested against a local web server with fake `ffuf` and a slow fake tool; not yet with every real tool.
- The root domain is the last two labels of the host (wrong for `.co.uk`-style suffixes: crt.sh and subfinder
  would query the parent).
- Server Action detection matches the `createServerReference)("<id>"` pattern; other bundlers may need a new pattern.

---

*D1n0 🦖 · Created with AI assistance*
