# D1n0 🦖
# Pre-OSCP | Creado con ayuda de IA

# Modulo que recibe filtros detectados y selecciona qué payloads de la lista son candidatos

def cargar_payloads():
    with open("wordlists/payloads.txt", "r") as f:
        payloads = [linea.strip() for linea in f if linea.strip()]
    return payloads

def seleccionar_payloads(parametros_reflejados, payloads):
    for reflejado in parametros_reflejados:
        filtros = reflejado.get('filtros', {})
        candidatos = []
        for payload in payloads:
            es_valido = True
            for elemento, resultado in filtros.items():
                if resultado in ["eliminado", "bloqueado"] and elemento in payload:
                    es_valido = False
                    break
            if es_valido:
                candidatos.append(payload)
        reflejado["payloads_candidatos"] = candidatos
    return parametros_reflejados


def generar_payloads(parametros_reflejados):
    payloads = cargar_payloads()
    return seleccionar_payloads(parametros_reflejados, payloads)