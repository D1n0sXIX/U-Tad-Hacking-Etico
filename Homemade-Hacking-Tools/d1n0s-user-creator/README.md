# d1n0s-user-creator

Generates a wordlist of plausible corporate emails (`nombre.apellido@dominio`) from a pool of common Spanish first names and surnames. Each run produces a different random combination, plus one fixed entry that is always included.

---

## fuentes.txt format

```
[nombres]
Alejandro
Alvaro
...

[apellidos]
Alonso
Alvarez
...

[usuariofijo]
Eduardo Gonzalez
```

- `[nombres]` / `[apellidos]`: pools used to build random `nombre.apellido` combinations.
- `[usuariofijo]`: a single fixed identity, always emitted first regardless of randomness — useful as a known/control account to validate the spray before running it blind.

---

## Usage

```bash
python3 d1n0s-user-creator.py -d empresa.es -n 50
```

| Flag | Description | Default |
|---|---|---|
| `-d, --domain` | Target domain | required |
| `-n, --count` | Number of random combinations to generate (on top of the fixed one) | 30 |
| `-o, --output` | Output file | `usuarios.txt` |
| `-f, --fuentes` | Path to an alternative `fuentes.txt` | `fuentes.txt` (same dir) |

Output (`usuarios.txt`):

```
eduardo.gonzalez@empresa.es
daniel.fernandez@empresa.es
sergio.delgado@empresa.es
...
```

---

## Intended use

This wordlist is meant to feed password spraying tools against the target's identity provider — typically **o365spray** against Microsoft 365 / Azure AD tenants:

```bash
python3 o365spray.py --validate --domain empresa.es --userfile usuarios.txt
python3 o365spray.py --spray --domain empresa.es --userfile usuarios.txt --passwords passwords.txt --count 1 --lockout 60
```

Use only against domains/tenants covered by an explicit engagement authorization.

---

*d1n0 · Ethical Hacking 2025/26*
