#!/usr/bin/env python3
# nmap_Scanner_v2.py
# D1n0 / Alejandro Mamán López-Mingo - INSO3A - 2024-06 / 2026-06
# Partially made with Claude
"""
nmap_Scanner_v2.py — Interactive Nmap wrapper with multi-target support
  - Reads all flags, categories and profiles from nmap_ScannerConf.txt
  - Interactive menu built dynamically from that file
  - Save / load / delete custom profiles (written back to the .txt)
  - Multiple targets: space/comma list or @file.txt
  - Execution modes: merged, parallel, sequential
  - Auto-reads results with nmap_reader_v2.py if available
"""

import sys
import os
import re
import subprocess
import threading
from pathlib import Path
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor

try:
    from rich.console import Console
    from rich.table import Table
    from rich.panel import Panel
    from rich.prompt import Prompt, Confirm
    from rich import box
    HAS_RICH = True
except ImportError:
    HAS_RICH = False

console    = Console() if HAS_RICH else None
BASE_DIR   = Path(__file__).parent
FLAGS_FILE = BASE_DIR / "nmap_ScannerConf.txt"


# ════════════════════════════════ CONFIG PARSER ═══════════════════════════════

def load_flags_file():
    """
    Parse nmap_ScannerConf.txt and return:
        categories : dict  { "Category Name": [ (flag, description), ... ] }
        profiles   : dict  { "profile_name":  [flag1, flag2, ...] }
    """
    if not FLAGS_FILE.exists():
        err = f"[!] '{FLAGS_FILE}' not found. Create it next to nmap_Scanner_v2.py."
        (console.print(f"[red]{err}[/red]") if HAS_RICH else print(err))
        sys.exit(1)

    categories  = {}
    profiles    = {}
    current_cat = None
    in_profiles = False

    for raw in FLAGS_FILE.read_text(errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip()
            if section.upper() == "PROFILES":
                in_profiles = True
                current_cat = None
            else:
                in_profiles = False
                current_cat = section
                categories.setdefault(current_cat, [])
            continue
        if "|" not in line:
            continue
        left, _, right = line.partition("|")
        left  = left.strip()
        right = right.strip()
        if in_profiles:
            profiles[left] = right.split()
        elif current_cat is not None:
            categories[current_cat].append((left, right))

    return categories, profiles


def save_profile(name, flags):
    """Append or update a profile entry in nmap_ScannerConf.txt."""
    text        = FLAGS_FILE.read_text(errors="replace")
    lines       = text.splitlines()
    entry       = f"{name:<12}| {' '.join(flags)}"
    in_profiles = False
    new_lines   = []
    updated     = False

    for line in lines:
        stripped = line.strip()
        if stripped == "[PROFILES]":
            in_profiles = True
        if in_profiles and stripped and not stripped.startswith("#"):
            if "|" in stripped and stripped.split("|")[0].strip() == name:
                new_lines.append(entry)
                updated = True
                continue
        new_lines.append(line)

    if not updated:
        if "[PROFILES]" in text:
            new_lines.append(entry)
        else:
            new_lines += ["", "[PROFILES]", entry]

    FLAGS_FILE.write_text("\n".join(new_lines) + "\n")


def delete_profile(name):
    """Remove a profile entry from nmap_ScannerConf.txt."""
    lines       = FLAGS_FILE.read_text(errors="replace").splitlines()
    new_lines   = []
    in_profiles = False

    for line in lines:
        stripped = line.strip()
        if stripped == "[PROFILES]":
            in_profiles = True
        if in_profiles and "|" in stripped and not stripped.startswith("#"):
            if stripped.split("|")[0].strip() == name:
                continue
        new_lines.append(line)

    FLAGS_FILE.write_text("\n".join(new_lines) + "\n")


# ═══════════════════════════════ TARGET HELPERS ═══════════════════════════════

def parse_targets(raw):
    """
    Parse target input into a list of target strings.
      - Single:   '192.168.1.1'
      - Multiple: '192.168.1.1, 10.0.0.1'  or  '192.168.1.1 10.0.0.1'
      - From file: '@targets.txt'  (one target per line, # = comment)
    """
    raw = raw.strip()
    if not raw:
        return []

    if raw.startswith("@"):
        path = Path(raw[1:].strip())
        if not path.exists():
            msg = f"[!] Target file not found: {path}"
            (console.print(f"[red]{msg}[/red]") if HAS_RICH else print(msg))
            return []
        return [
            line.strip() for line in path.read_text().splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]

    return [t for t in re.split(r"[,\s]+", raw) if t]


# ════════════════════════════════ UI HELPERS ══════════════════════════════════

def clear():
    os.system("clear")


def print_banner():
    if HAS_RICH:
        console.print(Panel(
            "[bold cyan]nmap_Scanner_v2.py[/bold cyan]  [dim]by D1n0[/dim]\n"
            "[dim]Flags and profiles loaded from  nmap_ScannerConf.txt[/dim]",
            border_style="cyan", padding=(0, 2),
        ))
    else:
        print("=" * 60)
        print("  nmap_Scanner_v2.py  by D1n0")
        print("  Flags loaded from nmap_ScannerConf.txt")
        print("=" * 60)


def ask(prompt, default=""):
    if HAS_RICH:
        val = Prompt.ask(
            f"[bold green]>[/bold green] {prompt}",
            default=default if default else None,
        )
        return val or default
    return input(f"> {prompt}: ").strip() or default


def confirm(prompt):
    if HAS_RICH:
        return Confirm.ask(f"[bold yellow]?[/bold yellow] {prompt}")
    return input(f"? {prompt} [y/N]: ").strip().lower() == "y"


def _info(msg):
    (console.print(msg) if HAS_RICH else print(msg))


# ═════════════════════════════ FLAG SELECTION MENU ════════════════════════════

def print_flags_menu(categories):
    idx       = 1
    index_map = {}

    if HAS_RICH:
        for cat, flags in categories.items():
            table = Table(
                box=box.SIMPLE, show_header=True, header_style="bold dim",
                title=f"[bold cyan]{cat}[/bold cyan]", title_justify="left",
            )
            table.add_column("#",    style="dim",        width=5)
            table.add_column("Flag", style="bold green", width=28)
            table.add_column("Description")
            for flag, desc in flags:
                table.add_row(str(idx), flag, desc)
                index_map[idx] = flag
                idx += 1
            console.print(table)
    else:
        for cat, flags in categories.items():
            print(f"\n  [{cat}]")
            for flag, desc in flags:
                print(f"  {idx:>4}.  {flag:<30} {desc}")
                index_map[idx] = flag
                idx += 1

    return index_map


def select_flags(categories):
    clear()
    print_banner()
    index_map = print_flags_menu(categories)

    if HAS_RICH:
        console.print("\n[dim]Enter numbers separated by spaces  (e.g. 1 3 7 12)[/dim]")
        console.print("[dim]You can also type custom flags inline  (e.g. --script vuln)[/dim]")
    else:
        print("\nEnter numbers (e.g. 1 3 7) — or type custom flags directly")

    raw      = ask("Select flags").split()
    selected = []
    custom   = []

    for token in raw:
        if token.isdigit():
            n = int(token)
            if n in index_map:
                flag = index_map[n]
                if flag not in selected:
                    selected.append(flag)
            else:
                warn = f"  ! Index {n} out of range — skipped"
                (console.print(f"[yellow]{warn}[/yellow]") if HAS_RICH else print(warn))
        else:
            custom.append(token)

    extra = ask("Additional custom flags (blank to skip)", "")
    if extra.strip():
        custom.extend(extra.strip().split())

    return selected + custom


# ══════════════════════════════ OUTPUT HELPERS ════════════════════════════════

def ask_output_fmt():
    """Ask for output format and directory. Returns (fmt_choice, out_dir)."""
    if HAS_RICH:
        console.print("\n[bold]Output format:[/bold]")
        console.print("  [cyan]1[/cyan]  XML only   (use with nmap_reader_v2.py)")
        console.print("  [cyan]2[/cyan]  Text only  (.txt)")
        console.print("  [cyan]3[/cyan]  Both XML + text")
        console.print("  [cyan]4[/cyan]  Screen only — no file saved")
    else:
        print("\nOutput format:")
        print("  1  XML only\n  2  Text only (.txt)\n  3  Both\n  4  Screen only")

    fmt     = ask("Choice", "1")
    out_dir = "."
    if fmt in ("1", "2", "3"):
        out_dir = ask("Output directory", ".")
        Path(out_dir).mkdir(parents=True, exist_ok=True)
    return fmt, out_dir


def make_paths(target_label, fmt, out_dir, ts):
    """
    Build output file paths and nmap -oX/-oN flags for one target.
    Returns (output_flags, xml_path_or_None, txt_path_or_None).
    """
    safe = re.sub(r"[^a-zA-Z0-9._-]", "_", target_label)[:40]
    stem = f"scan_{safe}_{ts}"
    base = str(Path(out_dir) / stem)

    xml_path = txt_path = None
    flags    = []
    if fmt in ("1", "3"):
        xml_path = base + ".xml"
        flags   += ["-oX", xml_path]
    if fmt in ("2", "3"):
        txt_path = base + ".txt"
        flags   += ["-oN", txt_path]
    return flags, xml_path, txt_path


# ═══════════════════════════ EXECUTION MODE SELECTOR ═════════════════════════

def select_exec_mode(n_targets):
    """Ask how to run multiple targets. Returns 'merged'|'parallel'|'sequential'."""
    if HAS_RICH:
        console.print(f"\n[bold]{n_targets} targets — execution mode:[/bold]")
        console.print("  [cyan]1[/cyan]  Merged     — single nmap call, all targets together")
        console.print("  [cyan]2[/cyan]  Parallel   — one nmap per target, simultaneous  [bold](recomendado)[/bold]")
        console.print("  [cyan]3[/cyan]  Sequential — one nmap per target, uno a uno")
    else:
        print(f"\n{n_targets} targets — execution mode:")
        print("  1  Merged     (single nmap call)")
        print("  2  Parallel   (simultaneous, one nmap per target)  [recomendado]")
        print("  3  Sequential (one by one)")

    choice = ask("Mode", "2")
    return {"1": "merged", "2": "parallel", "3": "sequential"}.get(choice, "parallel")


# ═══════════════════════════════ NMAP RUNNERS ═════════════════════════════════

def run_nmap(cmd, live=True):
    """
    Run an assembled nmap command list.
    live=True  → stream output to terminal (sequential / merged / single).
    live=False → capture output silently (parallel mode).
    Returns the process return code.
    """
    if live:
        if HAS_RICH:
            console.print(f"\n[bold dim]Running:[/bold dim] [white]{' '.join(cmd)}[/white]\n")
            console.rule("[dim]nmap output[/dim]", style="dim")
        else:
            print(f"\nRunning: {' '.join(cmd)}\n" + "─" * 60)
        try:
            return subprocess.run(cmd, text=True).returncode
        except FileNotFoundError:
            err = "[!] nmap not found — install with: sudo apt install nmap"
            (console.print(f"[red]{err}[/red]") if HAS_RICH else print(err))
            return 1
    else:
        try:
            return subprocess.run(cmd, capture_output=True, text=True).returncode
        except FileNotFoundError:
            return 1


def run_parallel(jobs, max_workers):
    """
    Run multiple nmap scans concurrently.
    jobs: list of (label, cmd_list)
    Prints progress as each scan finishes.
    """
    n       = len(jobs)
    counter = [0]
    lock    = threading.Lock()

    if HAS_RICH:
        console.print(
            f"\n[bold cyan]Lanzando {n} scans en paralelo[/bold cyan]"
            f"  [dim](max {max_workers} simultáneos)[/dim]\n"
        )
    else:
        print(f"\nLanzando {n} scans en paralelo (max {max_workers})...\n")

    def _run_one(label, cmd):
        try:
            rc = subprocess.run(cmd, capture_output=True, text=True).returncode
        except FileNotFoundError:
            rc = -1

        with lock:
            counter[0] += 1
            i = counter[0]
            if rc == 0:
                msg = f"  ✓  ({i}/{n})  {label}"
                (console.print(f"[green]{msg}[/green]") if HAS_RICH else print(msg))
            else:
                msg = f"  ✗  ({i}/{n})  {label}  [rc={rc}]"
                (console.print(f"[red]{msg}[/red]") if HAS_RICH else print(msg))
        return rc

    with ThreadPoolExecutor(max_workers=max_workers) as exe:
        futures = [exe.submit(_run_one, label, cmd) for label, cmd in jobs]
        for f in futures:
            f.result()

    _info("\n  Todos los scans completados.\n")


# ══════════════════════════════ PROFILES MENU ═════════════════════════════════

def profiles_menu(profiles):
    clear()
    print_banner()

    if HAS_RICH:
        console.print("[bold]Saved profiles:[/bold]\n")
        if profiles:
            table = Table(box=box.SIMPLE, show_header=True, header_style="bold dim")
            table.add_column("Name",  style="bold cyan", width=18)
            table.add_column("Flags")
            for name, flags in profiles.items():
                table.add_row(name, " ".join(flags))
            console.print(table)
        else:
            console.print("[dim]  No profiles saved yet.[/dim]")
        console.print("\n  [cyan]1[/cyan]  Load a profile")
        console.print("  [cyan]2[/cyan]  Delete a profile")
        console.print("  [cyan]3[/cyan]  Back")
    else:
        print("Saved profiles:\n")
        if profiles:
            for name, flags in profiles.items():
                print(f"  {name:<20} {' '.join(flags)}")
        else:
            print("  No profiles saved yet.")
        print("\n  1  Load a profile\n  2  Delete a profile\n  3  Back")

    choice = ask("Choice", "3")

    if choice == "1" and profiles:
        name = ask("Profile name")
        if name in profiles:
            return profiles[name]
        warn = f"Profile '{name}' not found."
        (console.print(f"[red]{warn}[/red]") if HAS_RICH else print(warn))

    elif choice == "2" and profiles:
        name = ask("Profile name to delete")
        if name in profiles:
            delete_profile(name)
            ok = f"Profile '{name}' deleted."
            (console.print(f"[green]{ok}[/green]") if HAS_RICH else print(ok))
        else:
            warn = f"Profile '{name}' not found."
            (console.print(f"[red]{warn}[/red]") if HAS_RICH else print(warn))

    return None


# ══════════════════════════════════ MAIN ══════════════════════════════════════

def main():
    while True:
        categories, profiles = load_flags_file()

        clear()
        print_banner()

        if HAS_RICH:
            console.print("\n  [cyan]1[/cyan]  New scan")
            console.print("  [cyan]2[/cyan]  Load a saved profile")
            console.print("  [cyan]3[/cyan]  Manage profiles")
            console.print("  [cyan]4[/cyan]  Exit\n")
        else:
            print("\n  1  New scan\n  2  Load a saved profile\n  3  Manage profiles\n  4  Exit\n")

        choice = ask("Choice", "1")

        # ── NEW SCAN or PROFILE LOAD ──────────────────────────────────────────
        if choice in ("1", "2"):

            if HAS_RICH:
                console.print(
                    "\n[dim]Target(s): IP, hostname, range"
                    "  —  separate multiple with spaces or commas[/dim]"
                )
                console.print("[dim]From file: @targets.txt[/dim]")
            else:
                print("\nTarget(s): IP / hostname / range")
                print("  Multiple : separate with spaces or commas")
                print("  From file: @targets.txt")

            raw_targets = ask("Target(s)")
            targets     = parse_targets(raw_targets)

            if not targets:
                _info("[yellow]No targets specified.[/yellow]" if HAS_RICH else "No targets specified.")
                input("\nPress Enter to continue...")
                continue

            # Flag selection
            if choice == "1":
                flags = select_flags(categories)
            else:
                loaded = profiles_menu(profiles)
                if loaded is None:
                    continue
                flags = loaded

            if HAS_RICH:
                console.print(f"\n[bold]Flags:[/bold] [green]{' '.join(flags) or '(none)'}[/green]")
                console.print(
                    f"[bold]Targets ({len(targets)}):[/bold] "
                    f"[yellow]{', '.join(targets)}[/yellow]"
                )
            else:
                print(f"\nFlags:            {' '.join(flags) or '(none)'}")
                print(f"Targets ({len(targets)}):  {', '.join(targets)}")

            # Offer to save profile
            if choice == "1" and flags and confirm("Save this flag set as a profile?"):
                name = ask("Profile name")
                save_profile(name, flags)
                ok = f"Profile '{name}' saved."
                (console.print(f"[green]{ok}[/green]") if HAS_RICH else print(ok))

            # Execution mode (only asked when multiple targets)
            exec_mode = select_exec_mode(len(targets)) if len(targets) > 1 else "single"

            # Output format + directory
            fmt, out_dir = ask_output_fmt()
            ts           = datetime.now().strftime("%Y%m%d_%H%M%S")
            xml_files    = []

            # ── MERGED: one nmap call with all targets ────────────────────────
            if exec_mode == "merged":
                label                  = "multi_" + "_".join(
                    t.replace("/", "-") for t in targets[:3]
                )
                out_flags, xml_path, _ = make_paths(label, fmt, out_dir, ts)
                if xml_path:
                    xml_files.append(xml_path)
                run_nmap(["nmap"] + flags + out_flags + targets, live=True)

            # ── SINGLE target ─────────────────────────────────────────────────
            elif exec_mode == "single":
                out_flags, xml_path, _ = make_paths(targets[0], fmt, out_dir, ts)
                if xml_path:
                    xml_files.append(xml_path)
                run_nmap(["nmap"] + flags + out_flags + [targets[0]], live=True)

            # ── PARALLEL: one nmap per target, threaded ───────────────────────
            elif exec_mode == "parallel":
                jobs = []
                for t in targets:
                    out_flags, xml_path, _ = make_paths(t, fmt, out_dir, ts)
                    if xml_path:
                        xml_files.append(xml_path)
                    jobs.append((t, ["nmap"] + flags + out_flags + [t]))

                max_w = int(ask(
                    "Max concurrent scans",
                    str(min(len(targets), 4)),
                ))
                run_parallel(jobs, max_workers=max(1, max_w))

            # ── SEQUENTIAL: one by one, live output ───────────────────────────
            elif exec_mode == "sequential":
                for i, t in enumerate(targets, 1):
                    if HAS_RICH:
                        console.rule(
                            f"[dim]Target {i}/{len(targets)}: {t}[/dim]",
                            style="dim",
                        )
                    else:
                        print(f"\n── Target {i}/{len(targets)}: {t} ──")
                    out_flags, xml_path, _ = make_paths(t, fmt, out_dir, ts)
                    if xml_path:
                        xml_files.append(xml_path)
                    run_nmap(["nmap"] + flags + out_flags + [t], live=True)

            # ── Auto-read results ─────────────────────────────────────────────
            if xml_files and confirm("Leer resultados con nmap_reader_v2.py?"):
                reader = BASE_DIR / "nmap_reader_v2.py"
                if reader.exists():
                    subprocess.run([sys.executable, str(reader)] + xml_files)
                else:
                    warn = "[!] nmap_reader_v2.py no encontrado junto al scanner."
                    (console.print(f"[red]{warn}[/red]") if HAS_RICH else print(warn))

            input("\nPress Enter to continue...")

        # ── MANAGE PROFILES ───────────────────────────────────────────────────
        elif choice == "3":
            profiles_menu(profiles)
            input("\nPress Enter to continue...")

        elif choice == "4":
            break


if __name__ == "__main__":
    main()
