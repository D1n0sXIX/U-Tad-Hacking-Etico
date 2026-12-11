# Ethical Hacking 🦖

Repository for my **Ethical Hacking** course — 3rd year, Cybersecurity specialization at U-TAD.

Notes content is written in Spanish (academic repository), but READMEs and structural docs are in English.

## About this repo

The content here has been developed throughout the course with AI assistance (Claude) to structure ideas, review logic and reinforce concepts. All code, design decisions and learning reflected here are my own — the AI has served as a support tool, not a replacement for understanding.

## Structure — organized by audit phase

The repo follows the typical end-to-end pentest/red team chain. Inside each phase,
content is split by scenario type (`AD-RedTeaming/` vs `Web/`) whenever it applies.

| Phase | Contents |
|---|---|
| [`00-Fundamentos/`](./00-Fundamentos/) | AD fundamentals, audit report templates, tunneling (SSH, reGeorg, VPS) — infrastructure used across every phase |
| [`01-Reconocimiento/`](./01-Reconocimiento/) | ASN → IP ranges → domains → subdomains → attack surface. Nmap, web fingerprinting (whatweb, wafw00f, nuclei, wpscan, moodlescan) |
| [`02-Vectores-Acceso/`](./02-Vectores-Acceso/) | Reverse shells, payloads, malware (AD) / XSS, SQLi, File Upload, XXE, Log Poisoning (Web) |
| [`03-Descubrimiento-Interno/`](./03-Descubrimiento-Interno/) | Post-access enumeration: Windows/Linux, BloodHound, FTP |
| [`04-Elevacion-Privilegios/`](./04-Elevacion-Privilegios/) | Windows (DLL Hijacking, UAC Bypass) and Linux (SUID, GTFOBins) |
| [`05-Acceso-Credenciales/`](./05-Acceso-Credenciales/) | Mimikatz, Responder, NTLMrelayx, cracking (John/Hashcat) |
| [`06-Movimiento-Lateral/`](./06-Movimiento-Lateral/) | PsExec, WinRM, Impacket, Pass-the-Hash/Ticket |
| [`07-Compromiso-Interno/`](./07-Compromiso-Interno/) | Kerberoasting, ASREPRoasting, Delegation, PrinterBug/PetitPotam |
| [`08-Despliegue-Persistencia/`](./08-Despliegue-Persistencia/) | Registry, Scheduled Tasks, tickets (Golden/Silver/Diamond) |
| [`Practicas-y-Examenes/`](./Practicas-y-Examenes/) | Write-ups, class exercises and exam material, organized by Tema |
| [`Homemade-Hacking-Tools/`](./Homemade-Hacking-Tools/) | Custom tools (recon, attack surface mapping, recon + fuzzing cascade, XSS scanner, Nmap wrapper) |

## Typical attack chain

```
00 Fundamentos / Tunneling      (infrastructure, underlies every phase)
01 Reconocimiento               -> exposed assets
02 Vectores de acceso           -> initial shell / RCE
03 Descubrimiento interno       -> where am I?
04 Elevacion de privilegios     -> local admin
05 Acceso a credenciales        -> hashes / tickets
06 Movimiento lateral           -> more machines
07 Compromiso interno           -> Domain Admin
08 Despliegue / Persistencia    -> maintain access
```

## Placeholders used across cheatsheets

| Placeholder | Meaning |
|---|---|
| `[IP-ATACANTE]` | my machine (Kali/VPS) |
| `[IP-VICTIMA]` | target machine |
| `[IP-DC]` | domain controller |
| `[IP-VPS]` | jump-box VPS |
| `[USER]` / `[PASS]` | username / password |
| `[NT-HASH]` | NTLM hash |
| `[DOMINIO]` | NetBIOS name (LAB) |
| `[FQDN]` | domain FQDN (lab.local) |
| `[SID-DOMINIO]` | S-1-5-21-... |
| `[PUERTO]` | port |
| `[URL]` | target URL (web context) |

---
*Author: D1n0 — U-TAD Ethical Hacking 2025/26*
