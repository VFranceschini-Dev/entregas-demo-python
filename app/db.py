"""Base de datos SQLite con datos ficticios."""
import os
import sqlite3
from pathlib import Path

# En Vercel solo se puede escribir en /tmp y los datos son temporales.
RUTA = (Path("/tmp/demo3.db") if os.getenv("VERCEL")
        else Path(__file__).resolve().parent.parent / "demo3.db")

ESQUEMA = """
CREATE TABLE IF NOT EXISTS usuarios (
    id INTEGER PRIMARY KEY, nombre TEXT NOT NULL, correo TEXT NOT NULL UNIQUE,
    sector TEXT NOT NULL, origen TEXT NOT NULL CHECK (origen IN ('directorio','local'))
);
CREATE TABLE IF NOT EXISTS equipos (
    id INTEGER PRIMARY KEY, descripcion TEXT NOT NULL, serie TEXT NOT NULL UNIQUE,
    tipo TEXT NOT NULL CHECK (tipo IN ('notebook','monitor','telefono','impresora','otro')),
    estado TEXT NOT NULL DEFAULT 'disponible'
        CHECK (estado IN ('disponible','asignado','mantenimiento','baja'))
);
CREATE TABLE IF NOT EXISTS entregas (
    id INTEGER PRIMARY KEY,
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
    sucursal TEXT NOT NULL, sector TEXT NOT NULL, responsable TEXT NOT NULL,
    token TEXT NOT NULL UNIQUE, ticket INTEGER NOT NULL, creada TEXT NOT NULL,
    vista TEXT, firmada TEXT, firmante TEXT, documento TEXT, fuente TEXT, ip TEXT, huella TEXT
);
CREATE TABLE IF NOT EXISTS entrega_items (
    entrega_id INTEGER NOT NULL REFERENCES entregas(id),
    equipo_id INTEGER NOT NULL UNIQUE REFERENCES equipos(id)
);
CREATE TABLE IF NOT EXISTS tickets (
    numero INTEGER PRIMARY KEY, para TEXT NOT NULL, titulo TEXT NOT NULL,
    correo TEXT NOT NULL, estado TEXT NOT NULL DEFAULT 'abierto', notas TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS proveedores (
    id INTEGER PRIMARY KEY, nombre TEXT NOT NULL, cuit TEXT NOT NULL UNIQUE, correo TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS facturas (
    id INTEGER PRIMARY KEY, proveedor_id INTEGER NOT NULL REFERENCES proveedores(id),
    numero TEXT NOT NULL DEFAULT '', fecha TEXT NOT NULL DEFAULT '', total REAL,
    moneda TEXT NOT NULL DEFAULT 'ARS' CHECK (moneda IN ('ARS','USD')),
    estado TEXT NOT NULL DEFAULT 'pendiente' CHECK (estado IN ('pendiente','procesada')),
    origen TEXT NOT NULL, asunto TEXT NOT NULL, articulo_id INTEGER UNIQUE, recibida TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS factura_unica ON facturas (proveedor_id, numero) WHERE numero <> '';
"""

DATOS = """
INSERT OR IGNORE INTO usuarios (nombre, correo, sector, origen) VALUES
  ('Ana Pérez',   'ana.perez@empresa.example',   'Ventas',          'directorio'),
  ('Bruno Díaz',  'bruno.diaz@empresa.example',  'Administración',  'directorio'),
  ('Carla Gómez', 'carla.gomez@empresa.example', 'Taller',          'directorio');
INSERT OR IGNORE INTO equipos (descripcion, serie, tipo, estado) VALUES
  ('Notebook 14 pulgadas',   'DEMO-NB-001', 'notebook',  'disponible'),
  ('Monitor 24 pulgadas',    'DEMO-MO-002', 'monitor',   'disponible'),
  ('Teléfono móvil',         'DEMO-TE-003', 'telefono',  'disponible'),
  ('Impresora de etiquetas', 'DEMO-IM-004', 'impresora', 'mantenimiento');
INSERT OR IGNORE INTO proveedores (nombre, cuit, correo) VALUES
  ('Insumos Ficticios SA', '30-00000000-7', 'facturacion@insumos.example');
"""


def conectar() -> sqlite3.Connection:
    con = sqlite3.connect(RUTA)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def iniciar() -> None:
    con = conectar()
    with con:
        con.executescript(ESQUEMA + DATOS)
    con.close()
