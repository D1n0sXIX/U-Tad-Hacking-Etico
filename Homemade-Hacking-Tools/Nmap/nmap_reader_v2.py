#!/usr/bin/env python3
# nmap_reader_v2.py
# D1n0 / Alejandro Mamán López-Mingo — INSO3A — 2026
"""
nmap_reader_v2.py — Enhanced Nmap XML/TXT reader with colour and risk analysis
Usage: python3 nmap_reader_v2.py <file.xml|file.txt> [...]
       python3 nmap_reader_v2.py --no-color scan.xml
"""

import sys
import re
import os
import xml.etree.ElementTree as ET
from pathlib import Path


# ══════════════════════════════ COLOUR SETUP ══════════════════════════════════

_PLAIN = (
    not sys.stdout.isatty()
    or bool(os.environ.get("NO_COLOR"))
    or "--no-color" in sys.argv
)
if "--no-color" in sys.argv:
    sys.argv.remove("--no-color")

def _a(code): return "" if _PLAIN else code

RST  = _a("\033[0m");  BLD  = _a("\033[1m");  DIM  = _a("\033[2m")
RED  = _a("\033[31m"); GRN  = _a("\033[32m"); YLW  = _a("\033[33m")
BLU  = _a("\033[34m"); MAG  = _a("\033[35m"); CYN  = _a("\033[36m")
BRED = _a("\033[91m"); BGRN = _a("\033[92m"); BYLW = _a("\033[93m")
BBLU = _a("\033[94m"); BMAG = _a("\033[95m"); BCYN = _a("\033[96m")
BWHT = _a("\033[97m"); WHT  = _a("\033[37m")
BG_R = _a("\033[41m")


def strip_ansi(s):
    return re.sub(r"\033\[[0-9;]*m", "", s)


def vlen(s):
    """Visible length, ignoring ANSI escape codes."""
    return len(strip_ansi(s))


def rpad(s, w):
    """Right-pad string to visible width w (ANSI-safe)."""
    return s + " " * max(0, w - vlen(s))


# ═══════════════════════════ SERVICE CLASSIFICATION ═══════════════════════════

_DANGEROUS = {
    "ftp", "telnet", "rsh", "rlogin", "rexec", "tftp",
    "finger", "rpcbind", "portmap", "chargen", "daytime",
}
_WEB = {
    "http", "https", "http-proxy", "http-alt", "webcache",
    "http-rpc-epmap", "ssl/http",
}
_REMOTE = {"ssh", "rdp", "ms-wbt-server", "vnc", "x11", "teamviewer"}
_DATABASE = {
    "mysql", "mssql", "ms-sql-s", "oracle", "postgresql",
    "redis", "mongodb", "couchdb", "elasticsearch", "memcache",
}
_FILESHARE = {
    "smb", "microsoft-ds", "netbios-ssn", "netbios-ns",
    "nfs", "ftps", "sftp",
}
_MAIL = {"smtp", "pop3", "imap", "imaps", "pop3s", "smtps", "submission"}


def classify(svc):
    s = svc.lower()
    if s in _DANGEROUS:           return "dangerous"
    if s in _DATABASE:            return "db"
    if s in _FILESHARE:           return "file"
    if s in _MAIL:                return "mail"
    if s in _WEB or "http" in s:  return "web"
    if s in _REMOTE:              return "remote"
    return "other"


_SVC_COLOR = {
    "dangerous": BLD + BRED,
    "db":        BMAG,
    "file":      BYLW,
    "mail":      BCYN,
    "web":       BBLU,
    "remote":    BGRN,
    "other":     BWHT,
}

_SVC_LABEL = {
    "dangerous": f"{BG_R}{BLD} INSECURE {RST}",
    "db":        f"{DIM}[db]{RST}",
    "file":      f"{DIM}[share]{RST}",
    "mail":      f"{DIM}[mail]{RST}",
    "web":       f"{DIM}[web]{RST}",
    "remote":    f"{DIM}[remote]{RST}",
    "other":     "",
}


# ═══════════════════════════════ XML PARSER ═══════════════════════════════════

def parse_xml(filepath):
    tree = ET.parse(filepath)
    root = tree.getroot()

    scan_info = {
        "args":    root.get("args", "N/A"),
        "start":   root.get("startstr", "N/A"),
        "version": root.get("version", "N/A"),
        "source":  "xml",
    }
    runstats = root.find("runstats/finished")
    scan_info["elapsed"] = (runstats.get("elapsed", "?") + "s") if runstats is not None else "N/A"

    hosts = []
    for host in root.findall("host"):
        status = host.find("status")
        if status is None or status.get("state") != "up":
            continue

        addrs   = {}
        vendors = {}
        for addr in host.findall("address"):
            t = addr.get("addrtype")
            addrs[t] = addr.get("addr")
            v = addr.get("vendor", "")
            if v:
                vendors[t] = v

        hostnames = [
            hn.get("name") for hn in host.findall("hostnames/hostname")
            if hn.get("name")
        ]
        os_matches = [
            {"name": m.get("name"), "accuracy": m.get("accuracy")}
            for m in host.findall("os/osmatch")
        ]

        ports = []
        for port in host.findall("ports/port"):
            state_el = port.find("state")
            svc_el   = port.find("service")
            state    = state_el.get("state") if state_el is not None else "?"

            service = svc_el.get("name", "") if svc_el is not None else ""
            tunnel  = svc_el.get("tunnel", "") if svc_el is not None else ""
            if tunnel:
                service = f"{service}/{tunnel}"

            scripts = [
                {"id": s.get("id"), "output": s.get("output", "").strip()}
                for s in port.findall("script")
            ]

            ports.append({
                "portid":  port.get("portid"),
                "proto":   port.get("protocol"),
                "state":   state,
                "reason":  state_el.get("reason", "") if state_el is not None else "",
                "service": service,
                "version": " ".join(filter(None, [
                    svc_el.get("product", "")   if svc_el is not None else "",
                    svc_el.get("version", "")   if svc_el is not None else "",
                    svc_el.get("extrainfo", "") if svc_el is not None else "",
                ])).strip(),
                "scripts": scripts,
            })

        uptime_el = host.find("uptime")
        hosts.append({
            "addrs":     addrs,
            "vendors":   vendors,
            "hostnames": hostnames,
            "os":        os_matches,
            "ports":     ports,
            "uptime":    uptime_el.get("lastboot", "") if uptime_el is not None else "",
        })

    return scan_info, hosts


# ═══════════════════════════════ TXT PARSER ═══════════════════════════════════

_RE_START   = re.compile(r"Starting Nmap ([\d.]+).+?at (.+)", re.IGNORECASE)
_RE_HOST    = re.compile(r"Nmap scan report for (.+)")
_RE_MAC     = re.compile(r"MAC Address:\s*([\w:]+)\s*(?:\((.+)\))?")
_RE_PORT    = re.compile(
    r"^(\d+)/(tcp|udp)\s+(open(?:\|filtered)?|closed|filtered)\s+(\S+)?\s*(.*)?$"
)
_RE_SCRIPT  = re.compile(r"^\|[_\s]?(.+?):?\s*(.*)")
_RE_OS_DET  = re.compile(r"OS details?:\s*(.+)", re.IGNORECASE)
_RE_OS_AGG  = re.compile(r"Aggressive OS guesses?:\s*(.+)", re.IGNORECASE)
_RE_ELAPSED = re.compile(r"Nmap done.+?(\d+[\d.]*)\s*seconds")
_RE_IP      = re.compile(r"\(?([\d.]+)\)?$")


def parse_txt(filepath):
    text  = Path(filepath).read_text(errors="replace")
    lines = text.splitlines()

    scan_info = {
        "args": "N/A", "start": "N/A", "version": "N/A",
        "elapsed": "N/A", "source": "txt",
    }
    hosts    = []
    cur_host = cur_port = None
    pending  = []

    def _flush_port():
        nonlocal cur_port
        if cur_port is not None:
            cur_port["scripts"].extend(pending)
            pending.clear()
            cur_host["ports"].append(cur_port)
            cur_port = None

    def _flush_host():
        nonlocal cur_host
        if cur_host is not None:
            _flush_port()
            hosts.append(cur_host)
            cur_host = None

    for raw in lines:
        line = raw.rstrip()

        m = _RE_START.search(line)
        if m:
            scan_info["version"] = m.group(1)
            scan_info["start"]   = m.group(2).strip()
            continue

        m = _RE_ELAPSED.search(line)
        if m:
            scan_info["elapsed"] = m.group(1) + "s"
            continue

        m = _RE_HOST.match(line)
        if m:
            _flush_host()
            raw2 = m.group(1).strip()
            ip_m = _RE_IP.search(raw2)
            ip   = ip_m.group(1) if ip_m else ""
            hn   = raw2.replace(f"({ip})", "").strip() if ip and ip != raw2 else ""
            cur_host = {
                "addrs":     {"ipv4": ip} if ip else {},
                "vendors":   {},
                "hostnames": [hn] if hn else [],
                "os":        [],
                "ports":     [],
                "uptime":    "",
            }
            cur_port = None
            pending.clear()
            continue

        if cur_host is None:
            continue

        m = _RE_MAC.match(line)
        if m:
            cur_host["addrs"]["mac"] = m.group(1)
            if m.group(2):
                cur_host["vendors"]["mac"] = m.group(2)
            continue

        m = (_RE_OS_DET.search(line) or _RE_OS_AGG.search(line))
        if m:
            for part in m.group(1).split(","):
                acc_m = re.search(r"\((\d+)%\)", part)
                name  = re.sub(r"\(\d+%\)", "", part).strip().strip(",").strip()
                if name:
                    cur_host["os"].append({
                        "name":     name,
                        "accuracy": acc_m.group(1) if acc_m else "?",
                    })
            continue

        m = _RE_PORT.match(line.strip())
        if m:
            if cur_port is not None:
                cur_port["scripts"].extend(pending)
                pending.clear()
                cur_host["ports"].append(cur_port)
            portid, proto, state, svc, ver = (
                m.group(1), m.group(2), m.group(3),
                m.group(4) or "", m.group(5) or "",
            )
            cur_port = {
                "portid": portid, "proto": proto,
                "state":  state.split("|")[0], "reason": "",
                "service": svc, "version": ver.strip(), "scripts": [],
            }
            continue

        stripped = line.lstrip()
        if stripped.startswith("|") and cur_port is not None:
            m = _RE_SCRIPT.match(stripped)
            if m:
                sid = m.group(1).strip().rstrip(":")
                out = m.group(2).strip()
                if pending and not out and not re.match(r"[\w\-]+", sid):
                    pending[-1]["output"] += " " + sid
                else:
                    pending.append({"id": sid, "output": out})

    _flush_host()
    return scan_info, hosts


# ════════════════════════════════ DISPLAY ═════════════════════════════════════

def _W():
    try:
        return min(os.get_terminal_size().columns, 110)
    except OSError:
        return 100


def _rule(char="─", color=DIM):
    print(color + char * _W() + RST)


def _state_str(state):
    return {
        "open":     BGRN + BLD + "open"     + RST,
        "filtered": BYLW +       "filtered" + RST,
        "closed":   DIM  + RED + "closed"   + RST,
    }.get(state, DIM + state + RST)


def _print_scan_header(filepath, scan_info):
    w   = _W()
    col = CYN + BLD

    print()
    print(col + "╔" + "═" * (w - 2) + "╗" + RST)

    fname = Path(filepath).name
    src   = DIM + f"[{scan_info['source']}]" + RST
    print(col + "║" + RST + f"  {BLD}{BWHT}File:{RST}  {BCYN}{fname}{RST}  {src}")

    cmd = scan_info["args"]
    if len(cmd) > w - 12:
        cmd = cmd[:w - 15] + "…"
    print(col + "║" + RST + f"  {DIM}CMD: {RST} {cmd}")

    print(
        col + "║" + RST
        + f"  {DIM}Date:{RST}  {scan_info['start']}"
        + f"   {DIM}Nmap{RST} v{scan_info['version']}"
        + f"   {DIM}Elapsed:{RST} {BGRN}{scan_info['elapsed']}{RST}"
    )
    print(col + "╚" + "═" * (w - 2) + "╝" + RST)
    print()


def _print_host(host):
    ip     = host["addrs"].get("ipv4", host["addrs"].get("ipv6", "?"))
    mac    = host["addrs"].get("mac", "")
    vendor = host.get("vendors", {}).get("mac", "")
    hn     = ", ".join(host["hostnames"]) if host["hostnames"] else ""

    _rule("─", CYN)

    ip_line = f"  ▶  {BLD}{BWHT}{ip}{RST}"
    if hn:
        ip_line += f"  {DIM}{CYN}{hn}{RST}"
    print(ip_line)

    if mac:
        v_str = f"  {DIM}({vendor}){RST}" if vendor else ""
        print(f"     {DIM}MAC:     {RST}{WHT}{mac}{RST}{v_str}")

    if host["os"]:
        best  = host["os"][0]
        acc   = int(best["accuracy"] or 0)
        a_col = BGRN if acc >= 90 else BYLW if acc >= 70 else BRED
        print(
            f"     {DIM}OS:      {RST}{best['name']}"
            f"  {DIM}[{RST}{a_col}{best['accuracy']}%{RST}{DIM}]{RST}"
        )

    if host.get("uptime"):
        print(f"     {DIM}Reboot:  {RST}{host['uptime']}")

    ports = host["ports"]
    print()

    if not ports:
        print(f"  {DIM}No port information available.{RST}\n")
        return

    open_p    = [p for p in ports if p["state"] == "open"]
    filt_p    = [p for p in ports if p["state"] == "filtered"]
    closed_p  = [p for p in ports if p["state"] == "closed"]
    visible_p = sorted(open_p + filt_p, key=lambda x: int(x["portid"]))

    WP = 17; WS = 11; WV = 20; WR = 30

    # Table header
    print(
        f"  {DIM}"
        + rpad("PORT", WP) + " "
        + rpad("STATE", WS) + " "
        + rpad("SERVICE", WV) + " "
        + "VERSION / PRODUCT" + RST
    )
    print(
        f"  {DIM}"
        + "─" * WP + " "
        + "─" * WS + " "
        + "─" * WV + " "
        + "─" * WR + RST
    )

    for p in visible_p:
        port_str = f"{p['portid']}/{p['proto']}"
        svc      = p.get("service") or ""
        cat      = classify(svc)
        svc_col  = _SVC_COLOR[cat]
        version  = (p.get("version") or "")[:WR]
        label    = _SVC_LABEL[cat]

        col_port = rpad(BLD + BWHT + port_str + RST, WP)
        col_stat = rpad(_state_str(p["state"]), WS)
        col_svc  = rpad(svc_col + (svc or "—") + RST, WV)
        col_ver  = (DIM + version + RST) if version else (DIM + "—" + RST)

        print(f"  {col_port} {col_stat} {col_svc} {col_ver} {label}")

        for sc in p.get("scripts", []):
            out = sc["output"].replace("\n", " ").strip()
            if len(out) > 68:
                out = out[:68] + "…"
            indent = " " * WP
            print(f"  {indent}    {DIM}↳ {BCYN}{sc['id']}{RST}{DIM}: {out}{RST}")

    if closed_p:
        print(f"\n  {DIM}  ({len(closed_p)} closed port(s) not shown){RST}")

    # Per-host stats
    stats = []
    if open_p:   stats.append(f"{BGRN}{BLD}{len(open_p)} open{RST}")
    if filt_p:   stats.append(f"{BYLW}{len(filt_p)} filtered{RST}")
    if closed_p: stats.append(f"{DIM}{len(closed_p)} closed{RST}")

    danger = [p for p in open_p if classify(p.get("service", "")) == "dangerous"]
    warn   = (
        f"   {BRED}{BLD}⚠  {len(danger)} servicio(s) inseguro(s)!{RST}"
        if danger else ""
    )
    print(f"\n  {DIM}Ports:{RST}  " + "  ·  ".join(stats) + warn)
    print()


def _print_summary(all_hosts, scan_info):
    if not all_hosts:
        return

    w            = _W()
    total_open   = sum(sum(1 for p in h["ports"] if p["state"] == "open") for h in all_hosts)
    total_danger = sum(
        sum(1 for p in h["ports"]
            if p["state"] == "open" and classify(p.get("service", "")) == "dangerous")
        for h in all_hosts
    )

    _rule("═", CYN)
    print(f"\n  {BLD}{BCYN}RESUMEN GLOBAL{RST}\n")
    print(
        f"  {DIM}Hosts activos:{RST}   {BWHT}{BLD}{len(all_hosts)}{RST}"
        f"   {DIM}Puertos abiertos:{RST}  {BGRN}{BLD}{total_open}{RST}"
        f"   {DIM}Duración:{RST}  {scan_info['elapsed']}"
    )
    if total_danger:
        print(f"  {BRED}{BLD}⚠  Servicios inseguros detectados: {total_danger}{RST}")
    print()

    WI = 18; WO = 6; WS = 50
    print(
        f"  {DIM}"
        + rpad("IP", WI) + " "
        + rpad("OPEN", WO) + " "
        + "SERVICES" + RST
    )
    print(f"  {DIM}{'─'*WI} {'─'*WO} {'─'*WS}{RST}")

    for host in all_hosts:
        ip         = host["addrs"].get("ipv4", host["addrs"].get("ipv6", "?"))
        open_ports = [p for p in host["ports"] if p["state"] == "open"]
        services   = [p.get("service", "") for p in open_ports if p.get("service")]

        svc_parts = []
        for s in services[:8]:
            svc_parts.append(_SVC_COLOR[classify(s)] + s + RST)
        svc_str = ", ".join(svc_parts)
        if len(services) > 8:
            svc_str += DIM + f" +{len(services) - 8} more" + RST

        print(
            f"  {rpad(BWHT + ip + RST, WI)} "
            f"{rpad(BGRN + BLD + str(len(open_ports)) + RST, WO)} "
            f"{svc_str}"
        )

    print()


# ═════════════════════════ FORMAT DETECTION & MAIN ════════════════════════════

def _detect_format(filepath):
    if Path(filepath).suffix.lower() == ".xml":
        return "xml"
    try:
        with open(filepath, "r", errors="replace") as f:
            head = f.read(512)
        if head.lstrip().startswith("<?xml") or "<nmaprun" in head:
            return "xml"
    except Exception:
        pass
    return "txt"


def _process(filepath):
    fmt = _detect_format(filepath)
    try:
        if fmt == "xml":
            scan_info, hosts = parse_xml(filepath)
        else:
            scan_info, hosts = parse_txt(filepath)
    except ET.ParseError as e:
        print(f"{BRED}[!] XML parse error in '{filepath}': {e}{RST}", file=sys.stderr)
        return None, None
    except Exception as e:
        print(f"{BRED}[!] Error processing '{filepath}': {e}{RST}", file=sys.stderr)
        return None, None

    _print_scan_header(filepath, scan_info)

    if not hosts:
        print(f"  {BYLW}⚠  No active hosts found.{RST}\n")
        return scan_info, []

    print(f"  {BLD}Hosts activos: {BGRN}{len(hosts)}{RST}\n")
    for host in hosts:
        _print_host(host)

    return scan_info, hosts


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]

    if not args:
        print("Usage: python3 nmap_reader_v2.py <file.xml|file.txt> [...]")
        print("       python3 nmap_reader_v2.py --no-color scan.xml")
        print()
        print("  Formats:  .xml  |  .txt / .nmap / plain text")
        print("  Wildcards: python3 nmap_reader_v2.py *.xml")
        sys.exit(1)

    all_hosts = []
    last_info = {}
    errors    = 0

    for f in args:
        if not Path(f).exists():
            print(f"{BRED}[!] File not found: {f}{RST}", file=sys.stderr)
            errors += 1
            continue
        info, hosts = _process(f)
        if info is None:
            errors += 1
            continue
        last_info = info
        all_hosts.extend(hosts or [])

    if all_hosts:
        _print_summary(all_hosts, last_info)

    sys.exit(errors)


if __name__ == "__main__":
    main()
