# D1n0 🦖
# Pre-OSCP | Creado con ayuda de IA

import argparse
import random
import re
import sys
import unicodedata
from itertools import product
from pathlib import Path

FUENTES_PATH = Path(__file__).resolve().parent / "fuentes.txt"


def parse_args():
    parser = argparse.ArgumentParser(
        prog="d1n0s-user-creator",
        description="Genera una lista de posibles emails corporativos (nombre.apellido@dominio) a partir de fuentes.txt",
    )
    parser.add_argument("-d", "--domain", required=True, help="Dominio del objetivo, ej: empresa.es")
    parser.add_argument("-n", "--count", type=int, default=30, help="Numero de combinaciones a generar (default: 30)")
    parser.add_argument("-o", "--output", default="usuarios.txt", help="Fichero de salida (default: usuarios.txt)")
    parser.add_argument("-f", "--fuentes", default=str(FUENTES_PATH), help="Ruta a fuentes.txt")
    return parser.parse_args()


def parse_fuentes(path):
    nombres, apellidos = [], []
    usuario_fijo = None
    seccion_actual = None

    with open(path, encoding="utf-8") as f:
        for linea in f:
            linea = linea.strip()
            if not linea:
                continue
            if linea == "[nombres]":
                seccion_actual = "nombres"
                continue
            if linea == "[apellidos]":
                seccion_actual = "apellidos"
                continue
            if linea == "[usuariofijo]":
                seccion_actual = "usuariofijo"
                continue
            if seccion_actual == "nombres":
                nombres.append(linea)
            elif seccion_actual == "apellidos":
                apellidos.append(linea)
            elif seccion_actual == "usuariofijo":
                partes = linea.split()
                if len(partes) >= 2:
                    usuario_fijo = (partes[0], " ".join(partes[1:]))

    if not nombres or not apellidos:
        sys.exit(f"[!] {path} no contiene nombres o apellidos validos")

    return nombres, apellidos, usuario_fijo


def normalizar(texto):
    # quita tildes/dieresis y sustituye ñ, los emails no llevan esos caracteres
    texto = texto.replace("ñ", "n").replace("Ñ", "N")
    sin_acentos = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-zA-Z]", "", sin_acentos).lower()


def generar_combinaciones(nombres, apellidos, count, excluir=None):
    posibles = list(product(nombres, apellidos))
    if excluir and excluir in posibles:
        posibles.remove(excluir)
    count = min(count, len(posibles))
    return random.sample(posibles, count)


def run(args):
    nombres, apellidos, usuario_fijo = parse_fuentes(args.fuentes)
    combinaciones = generar_combinaciones(nombres, apellidos, args.count, excluir=usuario_fijo)

    emails = [f"{normalizar(nombre)}.{normalizar(apellido)}@{args.domain}" for nombre, apellido in combinaciones]

    if usuario_fijo:
        # entrada fija que se prueba siempre, independiente de la aleatoriedad
        emails.insert(0, f"{normalizar(usuario_fijo[0])}.{normalizar(usuario_fijo[1])}@{args.domain}")

    with open(args.output, "w", encoding="utf-8") as f:
        f.write("\n".join(emails) + "\n")

    print(f"[+] {len(emails)} emails generados en {args.output}")


if __name__ == "__main__":
    run(parse_args())
