# API de Gestión de Tareas (FastAPI)

Práctica del módulo de Programación Avanzada (Master PontIA 2026-27).

Consiste en una API REST desarrollada con FastAPI, aplicando Programación Orientada a Objetos (POO) y persistencia en SQLite, junto con un script de pruebas usando `requests`.

## Estructura del proyecto

- `api/database.py`: configuración de SQLite con SQLAlchemy y modelo `TaskDB`.
- `api/task_manager.py`: excepciones de dominio (`TaskError` y derivadas), clase abstracta `BaseTaskManager` y clase de servicio `TaskManager` con las validaciones y la lógica de negocio.
- `api/main.py`: modelos Pydantic (`TaskCreate`, `TaskUpdate`, `TaskResponse`), manejador global de validación (`400`), tarea en segundo plano (`BackgroundTasks`) y endpoints REST.
- `test_python.py`: script independiente con `requests` para validar respuestas HTTP, contenido JSON y casos de error.

## Instalación en local (pasos para la evaluación de la práctica)

1. Crear el entorno virtual:

```powershell
python -m venv .venv
```

2. Activar el entorno virtual en Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

3. Instalar las dependencias:

```powershell
pip install -r requirements.txt
```

## Arrancar la API

Con el entorno virtual activado, lanzar el servidor en `localhost`:

```powershell
uvicorn api.main:app --reload
```

La documentación interactiva queda disponible en `http://localhost:8000/docs`.

## Endpoints implementados

| Método | Ruta | Descripción | Códigos HTTP |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | Comprobación inicial de la API | `200` |
| `POST` | `/tasks/` | Crea una nueva tarea | `201`, `400` |
| `GET` | `/tasks/` | Lista tareas (filtro opcional `?completada=true\|false`) | `200` |
| `GET` | `/tasks/caducadas` | Lista tareas pendientes con `deadline` vencido | `200` |
| `GET` | `/tasks/{task_id}` | Obtiene una tarea por su ID | `200`, `400`, `404` |
| `PUT` | `/tasks/{task_id}/completar` | Marca una tarea como completada | `200`, `400`, `404` |
| `DELETE` | `/tasks/{task_id}` | Elimina una tarea por su ID | `200`, `400`, `404` |

## Ejecutar el script de pruebas

Con la API corriendo en una terminal, abrir otra terminal en la carpeta del proyecto (con el entorno activado) y ejecutar:

```powershell
python test_python.py
```
