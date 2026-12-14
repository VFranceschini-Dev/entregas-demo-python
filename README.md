# Entregas de equipos (demo en Python)

**Demo en línea:** https://dashbord-equipos.vercel.app

**Tecnologías:** Python · FastAPI · SQLite · React · pytest · Vercel

**Autoría:** Verónica Luciana Franceschini ([@VFranceschini-Dev](https://github.com/VFranceschini-Dev)), desarrollada con asistencia de IA.

Aplicación para dar trazabilidad a las entregas de equipamiento informático y recibir facturas de proveedores.

Demo escrita desde cero. Todos los datos son inventados. No se conecta a ningún
sistema real: Zammad, el directorio de usuarios y los correos están simulados.

## Cómo ejecutarla en Windows (PowerShell, dentro de esta carpeta)

    py -m venv .venv
    .venv\Scripts\python -m pip install -r requirements-dev.txt
    .venv\Scripts\python -m uvicorn app.main:app --reload

Abrí http://127.0.0.1:8000 (la documentación de la API está en /docs).

Pruebas:  .venv\Scripts\python -m pytest

Para empezar de cero, cerrá el servidor y borrá el archivo demo5.db.

## Recorrido para mostrarla
1. Panel: totales y gráficos de equipos, entregas y compras.
2. Equipamientos: alta, edición, baja y búsqueda.
3. Colaboradores: buscar por correo; se leen desde Zammad y no se pueden crear ni editar.
4. Entregas: elegir colaborador y uno o varios equipos; firmar e imprimir la constancia.
5. Correos: ver el mensaje, las notas y el estado del ticket (Zammad simulado).
6. Proveedores y Facturas: simular un correo o subir el PDF de ejemplo, revisar y procesar.

## Dónde está cada cosa
- app/main.py: colaboradores, equipos y panel (FastAPI)
- app/entregas.py: comprobantes y firma
- app/facturas.py: proveedores, webhook y lectura de PDF
- app/db.py: tablas y datos ficticios (SQLite, SQL a mano)
- app/zammad.py: el Zammad simulado
- static/index.html: la pantalla en React
- tests/test_app.py: pruebas automáticas

## Límites de la demo
No tiene inicio de sesión y la versión publicada en Vercel
guarda los datos en forma temporal: pueden borrarse en cualquier momento.
Publicala solo como demostración, con datos inventados.
