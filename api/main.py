import logging
from datetime import date, datetime
from typing import List, Optional

from fastapi import BackgroundTasks, FastAPI, HTTPException, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from .database import init_db
from .task_manager import (
    TaskAlreadyCompletedError,
    TaskManager,
    TaskNotFoundError,
    TaskValidationError,
)

# Configuración básica de logs para seguir lo que ocurre en cada petición
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(title="Task Management API", version="1.0.0")


# Modelos Pydantic
class TaskCreate(BaseModel):
    titulo: str = Field(min_length=1, description="Título de la tarea")
    contenido: str = Field(min_length=1, description="Contenido de la tarea")
    deadline: date = Field(description="Fecha de vencimiento")


class TaskUpdate(BaseModel):
    completada: bool = Field(description="Estado de completado")


class TaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    titulo: str
    contenido: str
    deadline: date
    completada: bool
    fecha_creacion: datetime


# Inicializar tablas de SQLite al arrancar y crear el gestor de tareas
init_db()
task_manager = TaskManager()


# Manejador global para devolver 400 (en lugar del 422 por defecto) si fallan los datos de entrada
@app.exception_handler(RequestValidationError)
def validation_exception_handler(request: Request, exc: RequestValidationError):
    logger.warning(f"Error de validación en {request.method} {request.url.path}: {exc.errors()}")
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={
            "detail": "Datos de entrada no válidos",
            "errores": jsonable_encoder(exc.errors()),
        },
    )


def registrar_evento_tarea(accion: str, task_id: int, titulo: str) -> None:
    """Tarea en segundo plano para dejar constancia de cambios importantes en logs."""
    logger.info(f"[BackgroundTask] Tarea {accion}: id={task_id}, titulo='{titulo}'")


@app.get("/")
def root():
    return {"message": "Task Management API"}


@app.post("/tasks/", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def crear_tarea(task: TaskCreate, background_tasks: BackgroundTasks):
    try:
        nueva_tarea = task_manager.crear_tarea(
            titulo=task.titulo,
            contenido=task.contenido,
            deadline=task.deadline,
        )
    except TaskValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    background_tasks.add_task(
        registrar_evento_tarea, "creada", nueva_tarea.id, nueva_tarea.titulo
    )
    return nueva_tarea


@app.get("/tasks/", response_model=List[TaskResponse])
def listar_tareas(completada: Optional[bool] = None):
    return task_manager.listar_tareas(completada=completada)


# /tasks/caducadas tiene que declararse antes que /tasks/{task_id};
# si no, FastAPI intentaría interpretar "caducadas" como un id
@app.get("/tasks/caducadas", response_model=List[TaskResponse])
def obtener_tareas_caducadas():
    return task_manager.obtener_tareas_caducadas()


@app.get("/tasks/{task_id}", response_model=TaskResponse)
def obtener_tarea(task_id: int):
    try:
        return task_manager.obtener_tarea(task_id)
    except TaskValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except TaskNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


@app.put("/tasks/{task_id}/completar", response_model=TaskResponse)
def marcar_completada(task_id: int, background_tasks: BackgroundTasks):
    try:
        tarea = task_manager.marcar_completada(task_id)
    except TaskValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except TaskNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except TaskAlreadyCompletedError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    background_tasks.add_task(
        registrar_evento_tarea, "completada", tarea.id, tarea.titulo
    )
    return tarea


@app.delete("/tasks/{task_id}", status_code=status.HTTP_200_OK)
def eliminar_tarea(task_id: int, background_tasks: BackgroundTasks):
    try:
        resumen = task_manager.eliminar_tarea(task_id)
    except TaskValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except TaskNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))

    background_tasks.add_task(
        registrar_evento_tarea, "eliminada", resumen["id"], resumen["titulo"]
    )
    return {"message": "Tarea eliminada correctamente", "tarea": resumen}
