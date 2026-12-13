"""Funciones que comparten los módulos de la API."""
from datetime import datetime, timezone

from fastapi import HTTPException

from . import db


def ahora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def consultar(sql: str, parametros: tuple = ()) -> list[dict]:
    con = db.conectar()
    try:
        return [dict(fila) for fila in con.execute(sql, parametros)]
    finally:
        con.close()


def ejecutar(sql: str, parametros: tuple, repetido: str) -> int:
    """Guarda un cambio y devuelve cuántas filas tocó (o el id nuevo al insertar)."""
    con = db.conectar()
    try:
        with con:
            fila = con.execute(sql, parametros)
        return fila.lastrowid if sql.lstrip().upper().startswith("INSERT") else fila.rowcount
    except db.sqlite3.IntegrityError:
        raise HTTPException(409, repetido)
    finally:
        con.close()
