"""API de la demo: usuarios, entregas con firma y facturas por webhook."""
import hashlib
import hmac
import json
import os
import re
import secrets
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import db, zammad

# Valor de ejemplo para la demo. En producción va en una variable de entorno.
SECRETO = os.getenv("WEBHOOK_SECRET", "secreto-solo-para-la-demo")
STATIC = Path(__file__).resolve().parent.parent / "static"


@asynccontextmanager
async def ciclo(_app: FastAPI):
    db.iniciar()
    yield


app = FastAPI(title="Entregas de equipos (demo)", lifespan=ciclo)


def ahora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def consultar(sql: str, parametros: tuple = ()) -> list[dict]:
    con = db.conectar()
    try:
        return [dict(fila) for fila in con.execute(sql, parametros)]
    finally:
        con.close()


class NuevoUsuario(BaseModel):
    nombre: str = Field(min_length=2)
    correo: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    sector: str = Field(min_length=2)


class NuevaEntrega(BaseModel):
    usuario_id: int
    equipo_id: int


class Firma(BaseModel):
    firmante: str = Field(min_length=3)
    documento: str = Field(min_length=6)


# ---------- Páginas ----------
@app.get("/")
@app.get("/firmar/{token}")
def pagina(token: str | None = None):
    return FileResponse(STATIC / "index.html")


# ---------- Usuarios ----------
@app.get("/api/usuarios")
def listar_usuarios(correo: str = ""):
    # El "?" evita la inyección SQL: el dato nunca se pega dentro de la consulta.
    return consultar(
        "SELECT * FROM usuarios WHERE correo LIKE ? ORDER BY nombre",
        (f"%{correo.strip().lower()}%",))


@app.post("/api/usuarios", status_code=201)
def crear_usuario(u: NuevoUsuario):
    """Los usuarios nuevos quedan como 'local': el directorio no se modifica."""
    con = db.conectar()
    try:
        with con:
            fila = con.execute(
                "INSERT INTO usuarios (nombre, correo, sector, origen) VALUES (?,?,?,'local')",
                (u.nombre.strip(), u.correo.lower(), u.sector.strip()))
        return {"id": fila.lastrowid}
    except db.sqlite3.IntegrityError:
        raise HTTPException(409, "Ya existe un usuario con ese correo")
    finally:
        con.close()


# ---------- Entregas ----------
@app.get("/api/equipos")
def listar_equipos():
    """Equipos que todavía no fueron entregados."""
    return consultar(
        """SELECT e.* FROM equipos e
           LEFT JOIN entregas t ON t.equipo_id = e.id
           WHERE t.id IS NULL ORDER BY e.id""")


@app.get("/api/entregas")
def listar_entregas():
    return consultar(
        """SELECT t.id, t.token, t.ticket, t.creada, t.firmada, t.firmante, t.huella,
                  u.nombre AS usuario, u.correo, e.descripcion AS equipo, e.serie
           FROM entregas t
           JOIN usuarios u ON u.id = t.usuario_id
           JOIN equipos  e ON e.id = t.equipo_id
           ORDER BY t.id DESC""")


@app.post("/api/entregas", status_code=201)
def crear_entrega(nueva: NuevaEntrega, request: Request):
    usuario = consultar("SELECT * FROM usuarios WHERE id = ?", (nueva.usuario_id,))
    equipo = consultar("SELECT * FROM equipos WHERE id = ?", (nueva.equipo_id,))
    if not usuario or not equipo:
        raise HTTPException(404, "Usuario o equipo inexistente")
    if consultar("SELECT 1 FROM entregas WHERE equipo_id = ?", (nueva.equipo_id,)):
        raise HTTPException(409, "Ese equipo ya fue entregado")

    token = secrets.token_urlsafe(24)  # imposible de adivinar
    base = str(request.base_url).rstrip("/")
    if os.getenv("VERCEL"):  # detrás del proxy de Vercel el sitio siempre es https
        base = base.replace("http://", "https://", 1)
    enlace = f"{base}/firmar/{token}"
    ticket = zammad.crear_ticket(
        usuario[0]["correo"],
        f"Comprobante de entrega: {equipo[0]['descripcion']}",
        f"Hola {usuario[0]['nombre']}, firmá tu comprobante: {enlace}")
    con = db.conectar()
    with con:
        con.execute(
            "INSERT INTO entregas (usuario_id, equipo_id, token, ticket, creada) VALUES (?,?,?,?,?)",
            (nueva.usuario_id, nueva.equipo_id, token, ticket, ahora()))
    con.close()
    return {"ticket": ticket, "enlace": enlace}


@app.get("/api/correos")
def bandeja_simulada():
    return zammad.listar()


@app.get("/api/firma/{token}")
def ver_comprobante(token: str):
    filas = consultar(
        """SELECT u.nombre AS usuario, e.descripcion AS equipo, e.serie, t.firmada, t.huella
           FROM entregas t JOIN usuarios u ON u.id = t.usuario_id
           JOIN equipos e ON e.id = t.equipo_id WHERE t.token = ?""", (token,))
    if not filas:
        raise HTTPException(404, "El enlace no es válido")
    return filas[0]


@app.post("/api/firma/{token}")
def firmar(token: str, firma: Firma, request: Request):
    comprobante = ver_comprobante(token)
    momento = ahora()
    ip = request.client.host if request.client else ""
    contenido = json.dumps(
        [comprobante["usuario"], comprobante["serie"], firma.firmante, firma.documento, momento],
        ensure_ascii=False)
    huella = hashlib.sha256(contenido.encode()).hexdigest()

    con = db.conectar()
    with con:
        cambio = con.execute(
            """UPDATE entregas SET firmada=?, firmante=?, documento=?, ip=?, huella=?
               WHERE token=? AND firmada IS NULL""",
            (momento, firma.firmante, firma.documento, ip, huella, token))
        ticket = con.execute("SELECT ticket FROM entregas WHERE token=?", (token,)).fetchone()[0]
    con.close()
    if cambio.rowcount == 0:
        raise HTTPException(409, "El comprobante ya estaba firmado")
    zammad.agregar_nota(ticket, f"Firmado por {firma.firmante} el {momento}", cerrar=True)
    return {"huella": huella}


# ---------- Facturas (webhook) ----------
def firma_valida(cuerpo: bytes, encabezado: str) -> bool:
    esperada = "sha1=" + hmac.new(SECRETO.encode(), cuerpo, hashlib.sha1).hexdigest()
    return hmac.compare_digest(esperada.encode(), encabezado.encode())


def procesar_factura(aviso: dict) -> str:
    articulo = aviso.get("article") or {}
    asunto = str(articulo.get("subject", ""))
    if not re.search(r"\bfact(ura(s|ci[oó]n)?)?\b", asunto, re.IGNORECASE):
        return "ignorada: el asunto no indica una factura"
    proveedor = consultar("SELECT id FROM proveedores WHERE correo = ?",
                          (str(articulo.get("from", "")).lower(),))
    if not proveedor:
        return "ignorada: el remitente no es un proveedor cargado"
    if not isinstance(articulo.get("id"), int):
        return "ignorada: falta el número de artículo"
    con = db.conectar()
    with con:
        cambio = con.execute(
            "INSERT OR IGNORE INTO facturas (proveedor_id, articulo_id, asunto, recibida) VALUES (?,?,?,?)",
            (proveedor[0]["id"], articulo["id"], asunto, ahora()))
    con.close()
    return "cargada" if cambio.rowcount else "ignorada: ya estaba cargada"


@app.post("/api/facturas-zammad")
async def webhook(request: Request):
    # En internet no se acepta el secreto de ejemplo, que está a la vista en el código.
    if os.getenv("VERCEL") and not os.getenv("WEBHOOK_SECRET"):
        raise HTTPException(503, "Webhook no configurado")
    cuerpo = await request.body()
    if not firma_valida(cuerpo, request.headers.get("x-hub-signature", "")):
        raise HTTPException(401, "Firma inválida")
    try:
        aviso = json.loads(cuerpo)
    except ValueError:
        raise HTTPException(400, "JSON inválido")
    return {"resultado": procesar_factura(aviso)}


@app.post("/api/demo/simular-factura")
def simular_factura():
    """Solo para la demo: hace de Zammad avisando que llegó una factura."""
    articulo_id = secrets.randbelow(1_000_000) + 1
    return {"resultado": procesar_factura({"article": {
        "id": articulo_id, "subject": f"Factura de ejemplo {articulo_id}",
        "from": "facturacion@insumos.example"}})}


@app.get("/api/facturas")
def listar_facturas():
    return consultar(
        """SELECT f.id, f.asunto, f.recibida, p.nombre AS proveedor
           FROM facturas f JOIN proveedores p ON p.id = f.proveedor_id ORDER BY f.id DESC""")
