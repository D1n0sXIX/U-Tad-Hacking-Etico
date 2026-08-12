# d1n0s-password-spray

Password spraying contra SMB y LDAP para validar deteccion de **T1110.003 (Brute Force: Password Spraying)** en el Blue Team. Ambos scripts consumen directamente el `users.txt` generado por `d1n0s-user-creator` y comparten la misma interfaz de flags.

- `SMB-PasswordSpray.ps1`: monta `\\<Target>\IPC$` con `New-SmbMapping` en cada intento. Genera autenticacion NTLM/Kerberos real contra el host objetivo (logon type 3), visible en el 4624/4625 de ese host.
- `LDAP-PasswordSpray.ps1`: lanza un simple bind LDAP contra el DC con `System.DirectoryServices.Protocols`, parseando el codigo de subestado que devuelve AD para distinguir password invalida, cuenta bloqueada, deshabilitada o expirada.

---

## Flags

| Flag | Descripcion | Obligatorio |
|---|---|---|
| `-UserList` | Fichero de usuarios (una entrada por linea, admite `nombre.apellido@dominio` o sam plano) | si |
| `-Domain` | Dominio para construir la identidad de login (`DOMINIO\usuario` en SMB, `usuario@dominio` en LDAP) | si |
| `-Target` | Host/DC contra el que se autentica (IP o hostname) | si |
| `-Password` | Password unica a probar contra toda la lista | uno de los dos |
| `-PasswordList` | Fichero con varias passwords (itera password por fuera, usuario por dentro, para minimizar lockout) | uno de los dos |
| `-DelaySeconds` | Espera entre intentos, por defecto 30s | no |
| `-OutFile` | CSV de resultados, por defecto `<protocolo>-spray-results_<timestamp>.csv` | no |

Solo en `LDAP-PasswordSpray.ps1`:

| Flag | Descripcion | Obligatorio |
|---|---|---|
| `-Port` | Puerto LDAP, por defecto 389 (636 si se usa `-UseSSL` y se deja el default) | no |
| `-UseSSL` | Fuerza LDAPS | no |

---

## Uso

```powershell
# SMB
.\SMB-PasswordSpray.ps1 -UserList users.txt -Domain silentbank -Target 10.10.10.5 -Password 'Verano2026!' -DelaySeconds 30
.\SMB-PasswordSpray.ps1 -UserList users.txt -Domain silentbank -Target 10.10.10.5 -PasswordList passwords.txt -DelaySeconds 45

# LDAP
.\LDAP-PasswordSpray.ps1 -UserList users.txt -Domain silentbank.es -Target dc01.silentbank.es -Password 'Verano2026!' -DelaySeconds 30
.\LDAP-PasswordSpray.ps1 -UserList users.txt -Domain silentbank.es -Target dc01.silentbank.es -PasswordList passwords.txt -UseSSL
```

Si el bind LDAP se valida en claro (sin `-UseSSL`) y el DC lo acepta, es en si mismo un hallazgo a reportar: LDAP signing/channel binding no forzado permite enviar credenciales sin cifrar.

---

## Notas para el informe al Blue Team

- Ambos scripts generan un CSV con timestamp, usuario, password y resultado (`VALID`, `INVALID`, `LOCKED_OUT`, `DISABLED`, `PASSWORD_EXPIRED`, `UNREACHABLE`) — util para correlacionar con lo que el SOC detecto en ese rango horario.
- El delay entre intentos es deliberado: evita el lockout de la politica de dominio y simula el ritmo tipico de una campaña de spraying real (mas facil de pasar desapercibido, mas dificil de detectar por umbral simple).
- SMB genera eventos de logon (4624/4625) en el host destino. LDAP genera eventos de bind en el DC — comparar cual de los dos vectores detecta el Blue Team y con que latencia.

Usar solo contra objetivos cubiertos por autorizacion explicita del engagement.

---

*d1n0 · Ethical Hacking 2025/26*
