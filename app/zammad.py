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


def buscar_usuarios(correo: str = "") -> list[dict]:
    """Solo lectura. En la vida real: GET /api/v1/users/search?query=<correo> con el token.

    Zammad recibe esos usuarios sincronizados desde Active Directory.
    """
    con = db.conectar()
    try:
        # El "?" evita la inyección SQL: el dato nunca se pega dentro de la consulta.
        return [dict(f) for f in con.execute(
            "SELECT id, nombre, correo, sector FROM usuarios WHERE correo LIKE ? ORDER BY nombre",
            (f"%{correo.strip().lower()}%",))]
    finally:
        con.close()
