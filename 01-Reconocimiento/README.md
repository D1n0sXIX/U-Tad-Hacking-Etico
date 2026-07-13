# 01 — Reconocimiento

Asset discovery, from company name to attack surface. Chain: **ASN → IP
ranges → domains → subdomains → attack surface**.

| Folder | Contents |
|---|---|
| `NmapCheatSheet.txt` | Port/service discovery, NSE scripts (generic, used across scenarios) |
| [`AD-RedTeaming/`](./AD-RedTeaming/) | Red Team recon methodology: ASN, IP ranges, subdomain enum (amass/subfinder), Wi-Fi, social engineering, physical recon |
| [`Web/`](./Web/) | Web-specific recon/fingerprinting tools: wafw00f, whatweb, nuclei, ffuf, gobuster, wpscan, moodlescan |

## Herramientas propias

- `Homemade-Hacking-Tools/d1n0s-recon-tool/` — modular Python recon tool automating Company → ASN → Domains → Subdomains → Enumerate → Prioritize
- `Homemade-Hacking-Tools/d1n0s-attack-surface-recon/` — fills the course's Attack Surface Excel template (ASN, domains, subdomains, Shodan enrichment, cloud enum)
