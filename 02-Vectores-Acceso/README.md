# 02 — Vectores de Acceso

Gaining the initial foothold. Split by scenario type since AD/Red Team
access vectors (reverse shells, phishing payloads) and Web application
access vectors (injection/upload vulns) are very different disciplines.

| Folder | Contents |
|---|---|
| [`AD-RedTeaming/`](./AD-RedTeaming/) | Reverse shells (Python + TTY upgrade), DNS exfil, VBA macros, Empire, msfvenom payloads, Metasploit handlers, Hydra bruteforce, Netcat listeners |
| [`Web/`](./Web/) | `XSS/`, `SQLi/`, `FileUpload/`, `LogPoisoning/`, `XXE/` — web application injection/upload vectors |

## Herramientas propias

- `Homemade-Hacking-Tools/d1n0s-xss-scanner/` — Python tool built for a class XSS practice; detects GET/POST parameters vulnerable to XSS on targets like DVWA (reflection detection, filter/WAF evasion, payload generation)
