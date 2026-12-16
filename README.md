# 💻 Sistema de Gestión de Activos IT y Entregas (ITAM Demo)

![Python](https://shields.io)
![FastAPI](https://shields.io)
![React](https://shields.io)
![SQLite](https://shields.io)
![Pytest](https://shields.io)
![Vercel](https://shields.io)

Aplicación web *full-stack* diseñada para centralizar el ciclo de vida del equipamiento informático de una organización: desde el ingreso de facturas de proveedores y el alta de inventario hasta la asignación a colaboradores, firma de comprobantes e integración simulada con mesa de ayuda (**Zammad**).

🌐 **Demo interactiva:** [dashbord-equipos.vercel.app](https://vercel.app)  
> ⚠️ *Nota: Entorno de demostración con datos ficticios. En la versión desplegada en Vercel, la base de datos SQLite es temporal y puede reiniciarse automáticamente.*

---

## ✨ Módulos y Funcionalidades

1. **📊 Dashboard Ejecutivo:** Visualización de métricas clave, totales de inventario y gráficos de estado de equipos, entregas y compras.
2. **🖥️ Gestión de Equipamientos:** Alta, baja, edición y búsqueda filtrada del parque informático.
3. **👥 Directorio de Colaboradores (Simulación Zammad):** Consulta de empleados por correo electrónico sincronizados en modo solo lectura desde la API simulada de Zammad.
4. **✍️ Entregas y Comprobantes Firmados:** Asignación de uno o múltiples equipos a un colaborador, captura de firma digital y generación de constancia lista para imprimir.
5. **🎫 Gestión de Tickets y Correos:** Visualización de solicitudes entrantes, notas internas y estados de tickets simulados.
6. **📄 Automatización de Proveedores y Facturas (PDF):** Recepción vía *webhook* simulado o carga manual de facturas en PDF con extracción automática de datos para revisión y alta en stock.

---

## 📸 Capturas de pantalla

> 💡 *Tip: Subí dos capturas a una carpeta `/docs` (una del Dashboard con gráficos y otra de la constancia de entrega firmada) y actualizá estas rutas:*

| Panel Principal & Métricas | Comprobante de Entrega con Firma |
| :---: | :---: |
| ![Dashboard](docs/screenshot-dashboard.png) | ![Comprobante](docs/screenshot-entrega.png) |

---

## 🏗️ Arquitectura del Proyecto

Backend construido con **FastAPI** y consultas **SQL puras** (sin ORM) para máximo control sobre el modelado relacional, acompañado de una interfaz ligera en **React**:

```text
├── app/
│   ├── main.py          # Endpoints principales (panel, equipos, colaboradores) y configuración FastAPI
│   ├── entregas.py      # Lógica de asignación, firma digital y generación de comprobantes
│   ├── facturas.py      # Gestión de proveedores, webhook simulado y lectura/parseo de PDFs
│   ├── db.py            # Esquema relacional SQLite (SQL nativo) y generación de datos semilla
│   └── zammad.py        # Mock/simulador de integración con sistema de tickets Zammad
├── static/
│   └── index.html       # Interfaz de usuario (SPA en React)
├── tests/
│   └── test_app.py      # Suite de pruebas automatizadas de integración y endpoints
├── requirements.txt     # Dependencias de producción
└── requirements-dev.txt # Dependencias de desarrollo y testing (pytest)
```

---

## 🚀 Instalación y Ejecución Local

### 1. Clonar el repositorio
```bash
git clone https://github.com
cd Dashbord-Equipos
```

### 2. Crear entorno virtual e instalar dependencias

**En Windows (PowerShell):**
```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
```

**En Linux / macOS:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

### 3. Levantar el servidor de desarrollo
```powershell
.venv\Scripts\python -m uvicorn app.main:app --reload
```
* **Aplicación web:** `http://127.0.0.1:8000`
* **Documentación interactiva (Swagger UI):** `http://127.0.0`

> 🔄 **Reiniciar base de datos:** Si querés restaurar los datos iniciales de prueba, detené el servidor, eliminá el archivo `demo5.db` y volvé a iniciar `uvicorn`.

---

## 🧪 Pruebas Automatizadas

El proyecto incluye tests automatizados para validar los flujos críticos de la API:

```powershell
.venv\Scripts\python -m pytest
```

---

## 📌 Alcance y Limitaciones de la Demo

* **Sin autenticación:** El acceso es abierto para facilitar la evaluación inmediata de todos los módulos sin necesidad de gestionar credenciales.
* **Sistemas externos simulados:** Tanto Zammad como el servidor de correos/webhooks están emulados localmente (`app/zammad.py`) para permitir pruebas *end-to-end* sin dependencias externas.

---

## 👩‍💻 Autoría

Desarrollado por **Verónica L. Franceschini** ([@VFranceschini-Dev](https://github.com/VFranceschini-Dev)) bajo la marca **Aditron Tech**.  
📧 `aditron.tech@gmail.com` · 📸 Instagram: [@aditron.tech](https://instagram.com)

© Aditron Tech. Todos los derechos reservados.

