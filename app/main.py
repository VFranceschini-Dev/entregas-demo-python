"""API de la demo: colaboradores, equipos y panel. Entregas y facturas tienen su archivo."""
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import db, entregas, facturas, zammad
from .comun import consultar, ejecutar

STATIC = Path(__file__).resolve().parent.parent / "static"


@asynccontextmanager
async def ciclo(_app: FastAPI):
    db.iniciar()
    yield


app = FastAPI(title="Entregas de equipos (demo)", lifespan=ciclo)
app.include_router(entregas.rutas)
app.include_router(facturas.rutas)


class NuevoUsuario(BaseModel):
    nombre: str = Field(min_length=2)
    correo: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    sector: str = Field(min_length=2)


class Equipo(BaseModel):
    descripcion: str = Field(min_length=3)
    serie: str = Field(min_length=3)
    tipo: Literal["notebook", "monitor", "telefono", "impresora", "otro"]
    estado: Literal["disponible", "asignado", "mantenimiento", "baja"] = "disponible"


# ---------- Páginas ----------
@app.get("/")
@app.get("/firmar/{token}")
def pagina(token: str | None = None):
    return FileResponse(STATIC / "index.html")


@app.get("/factura-ejemplo.pdf")
def ejemplo():
    return FileResponse(STATIC / "factura-ejemplo.pdf")


@app.get("/api/correos")
def bandeja_simulada():
    return zammad.listar()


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


@app.put("/api/usuarios/{usuario_id}")
def editar_usuario(usuario_id: int, u: NuevoUsuario):
    """Solo se editan los locales: el directorio es de solo lectura."""
    cambios = ejecutar(
        "UPDATE usuarios SET nombre=?, correo=?, sector=? WHERE id=? AND origen='local'",
        (u.nombre.strip(), u.correo.lower(), u.sector.strip(), usuario_id),
        "Ya existe un usuario con ese correo")
    if not cambios:
        raise HTTPException(404, "No existe o es del directorio (solo lectura)")
    return {"ok": True}


@app.delete("/api/usuarios/{usuario_id}")
def borrar_usuario(usuario_id: int):
    cambios = ejecutar("DELETE FROM usuarios WHERE id=? AND origen='local'", (usuario_id,),
                       "Tiene entregas registradas: no se puede borrar")
    if not cambios:
        raise HTTPException(404, "No existe o es del directorio (solo lectura)")
    return {"ok": True}


# ---------- Equipamientos ----------
@app.get("/api/equipos")
def listar_equipos(disponibles: bool = False):
    sql = """SELECT e.*, u.nombre AS asignado_a FROM equipos e
             LEFT JOIN entrega_items i ON i.equipo_id = e.id
             LEFT JOIN entregas t ON t.id = i.entrega_id
             LEFT JOIN usuarios u ON u.id = t.usuario_id"""
    if disponibles:
        sql += " WHERE t.id IS NULL AND e.estado = 'disponible'"
    return consultar(sql + " ORDER BY e.id")


@app.post("/api/equipos", status_code=201)
def crear_equipo(e: Equipo):
    if e.estado == "asignado":
        raise HTTPException(409, "Un equipo se asigna desde Entregas")
    return {"id": ejecutar(
        "INSERT INTO equipos (descripcion, serie, tipo, estado) VALUES (?,?,?,?)",
        (e.descripcion.strip(), e.serie.strip().upper(), e.tipo, e.estado),
        "Ya existe un equipo con ese número de serie")}


@app.put("/api/equipos/{equipo_id}")
def editar_equipo(equipo_id: int, e: Equipo):
    entregado = consultar("SELECT 1 FROM entrega_items WHERE equipo_id = ?", (equipo_id,))
    if (e.estado == "asignado") != bool(entregado):
        raise HTTPException(409, "El estado 'asignado' depende de las entregas")
    cambios = ejecutar(
        "UPDATE equipos SET descripcion=?, serie=?, tipo=?, estado=? WHERE id=?",
        (e.descripcion.strip(), e.serie.strip().upper(), e.tipo, e.estado, equipo_id),
        "Ya existe un equipo con ese número de serie")
    if not cambios:
        raise HTTPException(404, "Equipo inexistente")
    return {"ok": True}


@app.delete("/api/equipos/{equipo_id}")
def borrar_equipo(equipo_id: int):
    if not ejecutar("DELETE FROM equipos WHERE id=?", (equipo_id,),
                    "Tiene entregas registradas: no se puede borrar"):
        raise HTTPException(404, "Equipo inexistente")
    return {"ok": True}


# ---------- Panel ----------
@app.get("/api/panel")
def panel():
    def contar(sql: str) -> int:
        return consultar(sql)[0]["n"]
    return {
        "equipos": contar("SELECT COUNT(*) AS n FROM equipos"),
        "colaboradores": contar("SELECT COUNT(*) AS n FROM usuarios"),
        "firmas_pendientes": contar("SELECT COUNT(*) AS n FROM entregas WHERE firmada IS NULL"),
        "por_estado": consultar("SELECT estado, COUNT(*) AS n FROM equipos GROUP BY estado ORDER BY n DESC"),
        "por_tipo": consultar("SELECT tipo, COUNT(*) AS n FROM equipos GROUP BY tipo ORDER BY n DESC"),
        "facturas_pendientes": contar("SELECT COUNT(*) AS n FROM facturas WHERE estado = 'pendiente'"),
        "entregas": consultar(
            """SELECT CASE WHEN firmada IS NOT NULL THEN 'firmada' WHEN vista IS NOT NULL THEN 'vista'
                      ELSE 'enviada' END AS estado, COUNT(*) AS n FROM entregas GROUP BY 1 ORDER BY n DESC"""),
        # Solo pesos: sumar monedas distintas daría un número sin sentido.
        "compras_por_mes": consultar(
            """SELECT substr(fecha, 1, 7) AS mes, ROUND(SUM(total), 2) AS n FROM facturas
               WHERE moneda = 'ARS' AND fecha <> '' AND total IS NOT NULL
               GROUP BY mes ORDER BY mes DESC LIMIT 6""")[::-1],
        "compras_por_proveedor": consultar(
            """SELECT p.nombre AS proveedor, ROUND(SUM(f.total), 2) AS n FROM facturas f
               JOIN proveedores p ON p.id = f.proveedor_id
               WHERE f.moneda = 'ARS' AND f.total IS NOT NULL GROUP BY p.id ORDER BY n DESC"""),
    }
