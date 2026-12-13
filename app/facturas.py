"""Proveedores y recepción de facturas (webhook, carga de PDF y revisión)."""
import hashlib
import hmac
import io
import json
import os
import re
import secrets
from datetime import date
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field
from pypdf import PdfReader

from .comun import ahora, consultar, ejecutar

rutas = APIRouter()

# Valor de ejemplo para la demo. En producción va en una variable de entorno.
SECRETO = os.getenv("WEBHOOK_SECRET", "secreto-solo-para-la-demo")
MAXIMO = 2 * 1024 * 1024
REPETIDA = "Esa factura ya estaba cargada"


class Proveedor(BaseModel):
    nombre: str = Field(min_length=3, max_length=80)
    cuit: str = Field(pattern=r"^\d{2}-\d{8}-\d$")
    correo: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class Cambios(BaseModel):
    numero: str = Field(max_length=20)
    fecha: str = Field(pattern=r"^(\d{4}-\d{2}-\d{2})?$")
    total: float | None = Field(ge=0)
    moneda: Literal["ARS", "USD"]
    estado: Literal["pendiente", "procesada"]


# ---------- Proveedores ----------
@rutas.get("/api/proveedores")
def listar_proveedores():
    return consultar("SELECT * FROM proveedores ORDER BY nombre")


@rutas.post("/api/proveedores", status_code=201)
def crear_proveedor(p: Proveedor):
    return {"id": ejecutar("INSERT INTO proveedores (nombre, cuit, correo) VALUES (?,?,?)",
                           (p.nombre.strip(), p.cuit, p.correo.lower()), "Ya existe ese CUIT o correo")}


@rutas.put("/api/proveedores/{proveedor_id}")
def editar_proveedor(proveedor_id: int, p: Proveedor):
    if not ejecutar("UPDATE proveedores SET nombre=?, cuit=?, correo=? WHERE id=?",
                    (p.nombre.strip(), p.cuit, p.correo.lower(), proveedor_id), "Ya existe ese CUIT o correo"):
        raise HTTPException(404, "Proveedor inexistente")
    return {"ok": True}


@rutas.delete("/api/proveedores/{proveedor_id}")
def borrar_proveedor(proveedor_id: int):
    if not ejecutar("DELETE FROM proveedores WHERE id=?", (proveedor_id,),
                    "Tiene facturas cargadas: no se puede borrar"):
        raise HTTPException(404, "Proveedor inexistente")
    return {"ok": True}


# ---------- Lectura de datos ----------
def leer_datos(texto: str) -> dict:
    """Busca CUIT, número, fecha y total en el texto de la factura."""
    def primero(patron: str) -> str:
        m = re.search(patron, texto, re.IGNORECASE)
        return m.group(1) if m else ""

    fecha = primero(r"fecha[^\d\n]{0,20}(\d{2}/\d{2}/\d{4})")
    if fecha:
        d, m, a = fecha.split("/")
        try:
            fecha = date(int(a), int(m), int(d)).isoformat()
        except ValueError:
            fecha = ""
    total = primero(r"(?<![a-z])total[^\d\n]{0,15}(\d[\d.]*,\d{2})")
    return {
        "cuit": primero(r"cuit[^\d\n]{0,10}(\d{2}-\d{8}-\d)"),
        "numero": primero(r"(\d{4,5}-\d{8})"),
        "fecha": fecha,
        "total": float(total.replace(".", "").replace(",", ".")) if total else None,
        "moneda": "USD" if re.search(r"usd|u\$s", texto, re.IGNORECASE) else "ARS",
    }


def guardar(proveedor_id: int, datos: dict, origen: str, asunto: str, articulo_id: int | None = None) -> int:
    return ejecutar(
        """INSERT INTO facturas (proveedor_id, numero, fecha, total, moneda, origen, asunto, articulo_id, recibida)
           VALUES (?,?,?,?,?,?,?,?,?)""",
        (proveedor_id, datos.get("numero", ""), datos.get("fecha", ""), datos.get("total"),
         datos.get("moneda", "ARS"), origen, asunto, articulo_id, ahora()), REPETIDA)


# ---------- Recepción ----------
@rutas.post("/api/facturas/subir", status_code=201)
async def subir(archivo: UploadFile):
    """Lee un PDF y deja la factura pendiente de revisión. El archivo no se guarda."""
    contenido = await archivo.read(MAXIMO + 1)
    if len(contenido) > MAXIMO:
        raise HTTPException(413, "El archivo supera los 2 MB")
    try:
        texto = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(contenido)).pages[:5])
    except Exception:  # pypdf puede fallar de muchas formas con archivos dañados
        raise HTTPException(400, "No pude leer el archivo: tiene que ser un PDF")
    datos = leer_datos(texto)
    proveedor = consultar("SELECT id FROM proveedores WHERE cuit = ?", (datos["cuit"],))
    if not proveedor:
        raise HTTPException(422, "El CUIT de la factura no es de un proveedor cargado")
    guardar(proveedor[0]["id"], datos, "carga manual", (archivo.filename or "factura.pdf")[:80])
    return datos


def firma_valida(cuerpo: bytes, encabezado: str) -> bool:
    esperada = "sha1=" + hmac.new(SECRETO.encode(), cuerpo, hashlib.sha1).hexdigest()
    return hmac.compare_digest(esperada.encode(), encabezado.encode())


def procesar_aviso(aviso: dict) -> str:
    articulo = aviso.get("article") or {}
    asunto = str(articulo.get("subject", ""))[:120]
    if not re.search(r"\bfact(ura(s|ci[oó]n)?)?\b", asunto, re.IGNORECASE):
        return "ignorada: el asunto no indica una factura"
    proveedor = consultar("SELECT id FROM proveedores WHERE correo = ?",
                          (str(articulo.get("from", "")).lower(),))
    if not proveedor:
        return "ignorada: el remitente no es un proveedor cargado"
    if not isinstance(articulo.get("id"), int):
        return "ignorada: falta el número de artículo"
    try:
        guardar(proveedor[0]["id"], leer_datos(str(articulo.get("body", ""))), "correo", asunto, articulo["id"])
    except HTTPException:
        return "ignorada: ya estaba cargada"
    return "cargada"


@rutas.post("/api/facturas-zammad")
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
    return {"resultado": procesar_aviso(aviso)}


@rutas.post("/api/demo/simular-factura")
def simular_factura():
    """Solo para la demo: hace de Zammad avisando que llegó un correo con una factura."""
    n = secrets.randbelow(900_000) + 100_000
    hoy = date.today().strftime("%d/%m/%Y")
    return {"resultado": procesar_aviso({"article": {
        "id": n, "subject": f"Factura de ejemplo {n}", "from": "facturacion@insumos.example",
        "body": f"Factura 0001-{n:08d}\nFecha: {hoy}\nTotal: $ {n % 90 + 10}.500,00"}})}


# ---------- Revisión ----------
@rutas.get("/api/facturas")
def listar_facturas():
    return consultar(
        """SELECT f.*, p.nombre AS proveedor FROM facturas f
           JOIN proveedores p ON p.id = f.proveedor_id ORDER BY f.id DESC""")


@rutas.put("/api/facturas/{factura_id}")
def revisar(factura_id: int, c: Cambios):
    if c.estado == "procesada" and not (c.numero and c.fecha and c.total):
        raise HTTPException(409, "Para procesarla faltan número, fecha o total")
    if not ejecutar("UPDATE facturas SET numero=?, fecha=?, total=?, moneda=?, estado=? WHERE id=?",
                    (c.numero.strip(), c.fecha, c.total, c.moneda, c.estado, factura_id), REPETIDA):
        raise HTTPException(404, "Factura inexistente")
    return {"ok": True}


@rutas.delete("/api/facturas/{factura_id}")
def borrar_factura(factura_id: int):
    if not ejecutar("DELETE FROM facturas WHERE id=?", (factura_id,), "No se pudo borrar"):
        raise HTTPException(404, "Factura inexistente")
    return {"ok": True}
