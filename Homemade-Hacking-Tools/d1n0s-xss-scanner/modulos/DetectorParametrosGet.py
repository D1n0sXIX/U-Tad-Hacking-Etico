# D1n0 🦖
# Pre-OSCP | Creado con ayuda de IA

from bs4 import BeautifulSoup

# Modulo que detecta y separa los parametros GET de una URL
# Habria que  añadir el aprametro token y hacer un if toekn in url no?
def hay_parametros_GET(url):
    if "?" in url:
        return True
    else:
        return False

def separar_parametros_URL(url):
    parametros = {}
    partes = url.split("?")
    if len(partes) > 1:
        parametros_str = partes[1]
        pares = parametros_str.split("&")
        for par in pares:
            # Si el par contiene un "=", lo separamos en clave y valor, sino lo consideramos como una clave sin valor
            if "=" in par:
                clave, valor = par.split("=", 1)
                parametros[clave] = valor
    return parametros
# Ejemplo de diccionario resultado: {"id": "123", "search": "test"} <--> http://example.com/page?id=123&search=test

def sacar_parametros_html(response):
    soup = BeautifulSoup(response.text, 'html.parser')
    enlaces = soup.find_all('a') # Buscamos todos los enlaces en el HTML, ya que los parametros GET suelen estar en los enlaces, aunque tambien pueden estar en otros elementos como formularios, pero eso lo veremos en el modulo de POST
    enlaces_con_parametros = []

    for enlace in enlaces:
        href = enlace.get('href', '')
        if hay_parametros_GET(href):
            parametros = separar_parametros_URL(href)
            enlaces_con_parametros.append({
            "href": href,
            "campos": parametros})
    
    return enlaces_con_parametros  

def obtener_Parametros_GET(response):
    url = response.url
    if not hay_parametros_GET(url):
        print("No se han encontrado parametros GET en la URL")
        parametros_URL = {}
    else:
        parametros_URL = separar_parametros_URL(url)

    parametros_html = sacar_parametros_html(response)
    if not parametros_html:
        print("No se encontradon parametros GET en el HTML")

    return parametros_URL, parametros_html