# Entregas de equipos (demo en Python)

Demo escrita desde cero. Todos los datos son inventados. No se conecta a ningún
sistema real: Zammad, el directorio de usuarios y los correos están simulados.

## Cómo ejecutarla en Windows (PowerShell, dentro de esta carpeta)

    py -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.txt
    .venv\Scripts\python -m uvicorn app.main:app --reload

Abrí http://127.0.0.1:8000 (la documentación de la API está en /docs).

Pruebas:  .venv\Scripts\python -m pytest

Para empezar de cero, cerrá el servidor y borrá el archivo demo.db.

## Recorrido para mostrarla
1. Usuarios: buscar por correo y agregar uno nuevo (queda como "local").
2. Entregas: elegir usuario y equipo.
3. Correos: ver el mensaje con el enlace.
4. Entregas: "Pendiente: firmar", completar y firmar.
5. Facturas: simular la llegada de una factura.

## Dónde está cada cosa
- app/main.py: las rutas de la API (FastAPI)
- app/db.py: tablas y datos ficticios (SQLite, SQL a mano)
- app/zammad.py: el Zammad simulado
- static/index.html: la pantalla en React
- tests/test_app.py: pruebas automáticas

## Límites de la demo
No tiene inicio de sesión y los correos simulados se borran al reiniciar.
No la publiques en internet así como está.
