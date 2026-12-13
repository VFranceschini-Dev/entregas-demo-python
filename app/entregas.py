"""Entrega de equipos: comprobante, envío, firma y constancia."""
import hashlib
import json
import os
import secrets
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from . import db, zammad
from .comun import ahora, consultar

rutas = APIRouter()

CONDICIONES = (
    "Recibo el equipamiento detallado en buen estado. Me comprometo a cuidarlo, usarlo para "
    "tareas laborales, devolverlo cuando me lo pidan y avisar si se pierde o se daña.")


class NuevaEntrega(BaseModel):
    usuario_id: int
    equipo_ids: list[int] = Field(min_length=1, max_length=20)
    sucursal: str = Field(min_length=2, max_length=60)
    sector: str = Field(min_length=2, max_length=60)
    responsable: str = Field(min_length=3, max_length=60)


class Firma(BaseModel):
    firmante: str = Field(min_length=3, max_length=60)
    documento: str = Field(pattern=r"^[0-9]{7,9}$")
    fuente: Literal["Dancing Script", "Great Vibes", "Allura", "Caveat"]
    acepto: Literal[True]


def items(entrega_id: int) -> list[dict]:
    return consultar(
        """SELECT e.descripcion, e.serie, e.tipo FROM entrega_items i
           JOIN equipos e ON e.id = i.equipo_id WHERE i.entrega_id = ? ORDER BY e.id""",
        (entrega_id,))


@rutas.get("/api/entregas")
def listar_entregas():
    filas = consultar(
        """SELECT t.id, t.token, t.ticket, t.creada, t.vista, t.firmada, t.sucursal,
                  u.nombre AS usuario, u.correo
           FROM entregas t JOIN usuarios u ON u.id = t.usuario_id ORDER BY t.id DESC""")
    for f in filas:
        f["equipos"] = items(f["id"])
        f["estado"] = "firmada" if f["firmada"] else "vista" if f["vista"] else "enviada"
    return filas


@rutas.post("/api/entregas", status_code=201)
def crear_entrega(nueva: NuevaEntrega, request: Request):
    usuario = consultar("SELECT * FROM usuarios WHERE id = ?", (nueva.usuario_id,))
    if not usuario:
        raise HTTPException(404, "Colaborador inexistente")
    ids = sorted(set(nueva.equipo_ids))
    token = secrets.token_urlsafe(24)  # imposible de adivinar
    base = str(request.base_url).rstrip("/")
    if os.getenv("VERCEL"):  # detrás del proxy de Vercel el sitio siempre es https
        base = base.replace("http://", "https://", 1)
    enlace = f"{base}/firmar/{token}"

    con = db.conectar()
    try:
        with con:  # una sola transacción: se guarda todo o nada
            fila = con.execute(
                """INSERT INTO entregas (usuario_id, sucursal, sector, responsable, token, ticket, creada)
                   VALUES (?,?,?,?,?,0,?)""",
                (nueva.usuario_id, nueva.sucursal.strip(), nueva.sector.strip(),
                 nueva.responsable.strip(), token, ahora()))
            entrega_id = fila.lastrowid
            for equipo_id in ids:
                cambio = con.execute(
                    "UPDATE equipos SET estado='asignado' WHERE id=? AND estado='disponible'", (equipo_id,))
                if not cambio.rowcount:
                    raise HTTPException(409, "Uno de los equipos no está disponible")
                con.execute("INSERT INTO entrega_items VALUES (?,?)", (entrega_id, equipo_id))
    finally:
        con.close()

    ticket = zammad.crear_ticket(
        usuario[0]["correo"], "Comprobante de entrega de equipamiento",
        f"Hola {usuario[0]['nombre']}, revisá y firmá tu comprobante: {enlace}")
    con = db.conectar()
    with con:
        con.execute("UPDATE entregas SET ticket=? WHERE id=?", (ticket, entrega_id))
    con.close()
    return {"ticket": ticket, "enlace": enlace}


def buscar(token: str) -> dict:
    filas = consultar(
        """SELECT t.*, u.nombre AS usuario FROM entregas t
           JOIN usuarios u ON u.id = t.usuario_id WHERE t.token = ?""", (token,))
    if not filas:
        raise HTTPException(404, "El enlace no es válido")
    return filas[0]


@rutas.get("/api/firma/{token}")
def ver_comprobante(token: str):
    e = buscar(token)
    if not e["vista"] and not e["firmada"]:
        con = db.conectar()
        with con:
            con.execute("UPDATE entregas SET vista=? WHERE id=?", (ahora(), e["id"]))
        con.close()
        zammad.agregar_nota(e["ticket"], "El colaborador abrió el comprobante")
    visibles = ("id", "usuario", "sucursal", "sector", "responsable", "creada",
                "firmada", "firmante", "fuente", "huella")
    return {**{k: e[k] for k in visibles}, "equipos": items(e["id"]), "condiciones": CONDICIONES}


@rutas.post("/api/firma/{token}")
def firmar(token: str, firma: Firma, request: Request):
    e = buscar(token)
    momento = ahora()
    ip = request.client.host if request.client else ""
    contenido = json.dumps(
        [e["usuario"], e["sucursal"], e["sector"], e["responsable"], items(e["id"]), CONDICIONES,
         firma.firmante, firma.documento, momento], ensure_ascii=False)
    huella = hashlib.sha256(contenido.encode()).hexdigest()
    con = db.conectar()
    with con:
        cambio = con.execute(
            """UPDATE entregas SET firmada=?, firmante=?, documento=?, fuente=?, ip=?, huella=?
               WHERE id=? AND firmada IS NULL""",
            (momento, firma.firmante.strip(), firma.documento, firma.fuente, ip, huella, e["id"]))
    con.close()
    if not cambio.rowcount:
        raise HTTPException(409, "El comprobante ya estaba firmado")
    zammad.agregar_nota(e["ticket"], f"Firmado por {firma.firmante} el {momento}", cerrar=True)
    return {"huella": huella}
