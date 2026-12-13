import hashlib
import hmac
import json

import pytest
from fastapi.testclient import TestClient

from app import db, facturas, main


@pytest.fixture
def cliente(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "RUTA", tmp_path / "prueba.db")
    with TestClient(main.app) as c:
        yield c


def test_buscar_y_agregar_usuario(cliente):
    assert cliente.get("/api/usuarios", params={"correo": "ana"}).json()[0]["nombre"] == "Ana Pérez"
    nuevo = {"nombre": "Dana Ruiz", "correo": "dana@empresa.example", "sector": "Taller"}
    assert cliente.post("/api/usuarios", json=nuevo).status_code == 201
    assert cliente.post("/api/usuarios", json=nuevo).status_code == 409


ENTREGA = {"usuario_id": 1, "equipo_ids": [1, 2], "sucursal": "Centro", "sector": "Ventas", "responsable": "Sistemas"}


def test_entrega_y_firma(cliente):
    r = cliente.post("/api/entregas", json=ENTREGA)
    assert r.status_code == 201
    token = r.json()["enlace"].rsplit("/", 1)[1]
    assert cliente.post("/api/entregas", json={**ENTREGA, "equipo_ids": [3, 1]}).status_code == 409
    assert 3 in [e["id"] for e in cliente.get("/api/equipos", params={"disponibles": True}).json()]  # no quedó tomado
    assert len(cliente.get(f"/api/firma/{token}").json()["equipos"]) == 2
    assert cliente.get("/api/entregas").json()[0]["estado"] == "vista"
    firma = {"firmante": "Ana Pérez", "documento": "00000000", "fuente": "Caveat", "acepto": True}
    assert cliente.post(f"/api/firma/{token}", json={**firma, "acepto": False}).status_code == 422
    assert len(cliente.post(f"/api/firma/{token}", json=firma).json()["huella"]) == 64
    assert cliente.post(f"/api/firma/{token}", json=firma).status_code == 409
    assert cliente.get("/api/firma/no-existe").status_code == 404


def test_factura_pdf_revision_y_duplicado(cliente):
    pdf = (main.STATIC / "factura-ejemplo.pdf").read_bytes()
    archivo = {"archivo": ("f.pdf", pdf, "application/pdf")}
    datos = cliente.post("/api/facturas/subir", files=archivo).json()
    assert (datos["numero"], datos["fecha"], datos["total"]) == ("0001-00000123", "2026-12-10", 45300.5)
    assert cliente.post("/api/facturas/subir", files=archivo).status_code == 409
    assert cliente.post("/api/facturas/subir", files={"archivo": ("x.pdf", b"no es pdf")}).status_code == 400
    cambios = {"numero": "0001-00000123", "fecha": "2026-12-10", "total": None, "moneda": "ARS", "estado": "procesada"}
    ruta = f"/api/facturas/{cliente.get('/api/facturas').json()[0]['id']}"
    assert cliente.put(ruta, json=cambios).status_code == 409
    assert cliente.put(ruta, json={**cambios, "total": 10}).status_code == 200
    assert cliente.delete("/api/proveedores/1").status_code == 409


def test_webhook_exige_firma_y_no_duplica(cliente):
    cuerpo = json.dumps({"article": {"id": 7, "subject": "Factura 0001",
                                     "from": "facturacion@insumos.example"}}).encode()
    assert cliente.post("/api/facturas-zammad", content=cuerpo).status_code == 401
    firma = "sha1=" + hmac.new(facturas.SECRETO.encode(), cuerpo, hashlib.sha1).hexdigest()
    cabecera = {"x-hub-signature": firma}
    assert cliente.post("/api/facturas-zammad", content=cuerpo, headers=cabecera).json()["resultado"] == "cargada"
    otra = cliente.post("/api/facturas-zammad", content=cuerpo, headers=cabecera).json()["resultado"]
    assert otra.startswith("ignorada")


def test_abm_equipos_y_panel(cliente):
    equipo = {"descripcion": "Notebook de prueba", "serie": "x-1", "tipo": "notebook"}
    nuevo = cliente.post("/api/equipos", json=equipo).json()["id"]
    assert cliente.post("/api/equipos", json=equipo).status_code == 409
    cambio = {**equipo, "estado": "mantenimiento"}
    assert cliente.put(f"/api/equipos/{nuevo}", json=cambio).status_code == 200
    assert cliente.post("/api/entregas", json={**ENTREGA, "equipo_ids": [nuevo]}).status_code == 409
    assert cliente.delete(f"/api/equipos/{nuevo}").status_code == 200
    cliente.post("/api/entregas", json={**ENTREGA, "equipo_ids": [1]})
    assert cliente.delete("/api/equipos/1").status_code == 409
    assert cliente.get("/api/panel").json()["firmas_pendientes"] == 1


def test_directorio_es_solo_lectura(cliente):
    datos = {"nombre": "Otro Nombre", "correo": "otro@empresa.example", "sector": "Taller"}
    assert cliente.put("/api/usuarios/1", json=datos).status_code == 404
    assert cliente.delete("/api/usuarios/1").status_code == 404


def test_datos_del_panel(cliente):
    d = cliente.get("/api/panel").json()
    meses = [f["mes"] for f in d["compras_por_mes"]]
    assert meses == sorted(meses) and len(meses) == 6
    assert sum(f["n"] for f in d["compras_por_proveedor"]) == 694100
