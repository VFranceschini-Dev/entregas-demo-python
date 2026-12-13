"""Zammad simulado: guarda tickets y correos en memoria. No sale nada a internet.

En una instalación real estas funciones harían llamadas a la API REST de Zammad
con un token guardado en una variable de entorno, nunca en el navegador.
"""
from itertools import count

_numeros = count(1001)
tickets: dict[int, dict] = {}


def crear_ticket(correo: str, titulo: str, cuerpo: str) -> int:
    numero = next(_numeros)
    tickets[numero] = {"numero": numero, "para": correo, "titulo": titulo,
                       "correo": cuerpo, "notas": [], "estado": "abierto"}
    return numero


def agregar_nota(numero: int, texto: str, cerrar: bool = False) -> None:
    ticket = tickets.get(numero)
    if ticket is None:  # el servidor se reinició y la memoria se vació
        return
    ticket["notas"].append(texto)
    if cerrar:
        ticket["estado"] = "cerrado"
