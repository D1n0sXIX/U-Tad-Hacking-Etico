# D1n0 🦖
# Pre-OSCP | Creado con ayuda de IA

from bs4 import BeautifulSoup

def buscar_formularios_POST(soup):
    formularios_encontrados = []  # lista de formularios

    formularios = soup.find_all('form')
    for formulario in formularios:
        if formulario.get('method', '').lower() == 'post':
            form_dict = {
                "action": formulario.get('action', ''),
                "campos": {}
            }
            inputs = formulario.find_all('input')
            for input in inputs:
                nombre = input.get('name')
                valor = input.get('value', '')
                if nombre:
                    form_dict["campos"][nombre] = valor

            formularios_encontrados.append(form_dict)
    
    return formularios_encontrados
    


def obtener_parametros_POST(response):
    soup = BeautifulSoup(response.text, 'html.parser')
    parametros = buscar_formularios_POST(soup)

    ## Solo DEBUGGING
    ##print(soup.prettify())

    if not parametros:
        print("No se han encontrado formularios POST en la pagina.")
    else:
        print("Se han encontrado formularios POST en la pagina.")
    return parametros




