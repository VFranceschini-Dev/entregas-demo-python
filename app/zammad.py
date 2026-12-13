"""Zammad simulado: guarda tickets y correos en la base de la demo. No sale nada a internet.

En una instalación real estas funciones harían llamadas a la API REST de Zammad
con un token guardado en una variable de entorno, nunca en el navegador.
"""
from . import db


def crear_ticket(correo: str, titulo: str, cuerpo: str) -> int:
    con = db.conectar()
    with con:
        numero = con.execute("SELECT COALESCE(MAX(numero), 1000) + 1 FROM tickets").fetchone()[0]
        con.execute("INSERT INTO tickets (numero, para, titulo, correo) VALUES (?,?,?,?)",
                    (numero, correo, titulo, cuerpo))
    con.close()
    return numero


def agregar_nota(numero: int, texto: str, cerrar: bool = False) -> None:
    con = db.conectar()
    with con:
        con.execute("UPDATE tickets SET notas = notas || ?, estado = ? WHERE numero = ?",
                    (texto + "\n", "cerrado" if cerrar else "abierto", numero))
    con.close()


def listar() -> list[dict]:
    con = db.conectar()
    try:
        return [dict(f) for f in con.execute("SELECT * FROM tickets ORDER BY numero DESC")]
    finally:
        con.close()
