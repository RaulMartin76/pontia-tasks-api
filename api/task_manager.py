from abc import ABC, abstractmethod
from datetime import date
from typing import Optional

from sqlalchemy.orm import Session

from .database import SessionLocal, TaskDB


# --- Excepciones personalizadas de dominio ---
class TaskError(Exception):
    """Excepción base para errores relacionados con la gestión de tareas."""


class TaskNotFoundError(TaskError):
    """Se lanza cuando no existe una tarea con el ID indicado."""

    def __init__(self, task_id: int):
        self.task_id = task_id
        super().__init__(f"No se encontró ninguna tarea con id {task_id}")


class TaskValidationError(TaskError):
    """Se lanza cuando algún dato de la tarea incumple las reglas de negocio."""


class TaskAlreadyCompletedError(TaskError):
    """Se lanza al intentar completar una tarea que ya estaba completada."""

    def __init__(self, task_id: int):
        self.task_id = task_id
        super().__init__(f"La tarea {task_id} ya estaba marcada como completada")


# --- Abstracción: contrato del gestor de tareas ---
class BaseTaskManager(ABC):
    """Define las operaciones principales que debe ofrecer cualquier gestor de tareas."""

    @abstractmethod
    def crear_tarea(self, titulo: str, contenido: str, deadline: date) -> TaskDB:
        """Valida los datos, normaliza textos y guarda una nueva tarea."""

    @abstractmethod
    def obtener_tarea(self, task_id: int) -> TaskDB:
        """Devuelve una tarea por su ID o lanza error si no existe."""

    @abstractmethod
    def listar_tareas(self, completada: Optional[bool] = None) -> list[TaskDB]:
        """Lista todas las tareas o las filtra por su estado de completado."""

    @abstractmethod
    def marcar_completada(self, task_id: int) -> TaskDB:
        """Marca una tarea pendiente como completada."""

    @abstractmethod
    def obtener_tareas_caducadas(
        self, fecha_referencia: Optional[date] = None
    ) -> list[TaskDB]:
        """Devuelve las tareas no completadas cuyo deadline ya ha vencido."""

    @abstractmethod
    def eliminar_tarea(self, task_id: int) -> dict:
        """Elimina una tarea existente y devuelve un resumen de la operación."""


# --- Implementación concreta con encapsulamiento ---
class TaskManager(BaseTaskManager):
    """Encapsula la lógica de negocio y el acceso a base de datos para las tareas."""

    MAX_TITULO_LEN = 150

    def __init__(self, session_factory=SessionLocal):
        # Atributo protegido: el exterior no necesita saber cómo se crean las sesiones
        self._session_factory = session_factory

    def _crear_sesion(self) -> Session:
        """Abre una nueva sesión de base de datos."""
        return self._session_factory()

    def _validar_id(self, task_id: int) -> None:
        """Comprueba que el ID recibido sea un entero positivo."""
        if task_id <= 0:
            raise TaskValidationError("El id de la tarea debe ser mayor que 0")

    def _limpiar_texto(self, texto: str, nombre_campo: str) -> str:
        """Elimina espacios sobrantes y evita cadenas vacías o solo con espacios."""
        limpio = texto.strip()
        if not limpio:
            raise TaskValidationError(
                f"El campo '{nombre_campo}' no puede estar vacío"
            )
        return limpio

    def _normalizar_titulo(self, titulo: str) -> str:
        """Limpia el título, valida su longitud y pone la primera letra en mayúscula."""
        limpio = self._limpiar_texto(titulo, "titulo")
        if len(limpio) > self.MAX_TITULO_LEN:
            raise TaskValidationError(
                f"El título no puede superar los {self.MAX_TITULO_LEN} caracteres"
            )
        return limpio[0].upper() + limpio[1:]

    def _esta_caducada(
        self, tarea: TaskDB, fecha_referencia: Optional[date] = None
    ) -> bool:
        """Una tarea está caducada si sigue pendiente y su deadline es anterior a hoy."""
        hoy = fecha_referencia or date.today()
        return not tarea.completada and tarea.deadline < hoy

    def _obtener_o_lanzar_error(self, db: Session, task_id: int) -> TaskDB:
        """Busca la tarea en BD o lanza TaskNotFoundError si no existe."""
        tarea = db.query(TaskDB).filter(TaskDB.id == task_id).first()
        if not tarea:
            raise TaskNotFoundError(task_id)
        return tarea

    def crear_tarea(self, titulo: str, contenido: str, deadline: date) -> TaskDB:
        """Crea y persiste una nueva tarea tras normalizar y validar sus campos."""
        titulo_limpio = self._normalizar_titulo(titulo)
        contenido_limpio = self._limpiar_texto(contenido, "contenido")

        db = self._crear_sesion()
        try:
            nueva_tarea = TaskDB(
                titulo=titulo_limpio,
                contenido=contenido_limpio,
                deadline=deadline,
            )
            db.add(nueva_tarea)
            db.commit()
            db.refresh(nueva_tarea)
            return nueva_tarea
        finally:
            db.close()

    def obtener_tarea(self, task_id: int) -> TaskDB:
        """Obtiene una tarea por su identificador."""
        self._validar_id(task_id)
        db = self._crear_sesion()
        try:
            return self._obtener_o_lanzar_error(db, task_id)
        finally:
            db.close()

    def listar_tareas(self, completada: Optional[bool] = None) -> list[TaskDB]:
        """Devuelve todas las tareas o solo las completadas/pendientes."""
        db = self._crear_sesion()
        try:
            consulta = db.query(TaskDB)
            if completada is not None:
                consulta = consulta.filter(TaskDB.completada == completada)
            return consulta.order_by(TaskDB.id).all()
        finally:
            db.close()

    def marcar_completada(self, task_id: int) -> TaskDB:
        """Marca una tarea como completada si existe y aún estaba pendiente."""
        self._validar_id(task_id)
        db = self._crear_sesion()
        try:
            tarea = self._obtener_o_lanzar_error(db, task_id)
            if tarea.completada:
                raise TaskAlreadyCompletedError(task_id)

            tarea.completada = True
            db.commit()
            db.refresh(tarea)
            return tarea
        finally:
            db.close()

    def obtener_tareas_caducadas(
        self, fecha_referencia: Optional[date] = None
    ) -> list[TaskDB]:
        """Filtra las tareas pendientes que ya han superado su fecha límite."""
        db = self._crear_sesion()
        try:
            pendientes = (
                db.query(TaskDB)
                .filter(TaskDB.completada.is_(False))
                .order_by(TaskDB.deadline, TaskDB.id)
                .all()
            )
            return [
                tarea
                for tarea in pendientes
                if self._esta_caducada(tarea, fecha_referencia)
            ]
        finally:
            db.close()

    def eliminar_tarea(self, task_id: int) -> dict:
        """Elimina una tarea por su ID y devuelve un resumen con sus datos básicos."""
        self._validar_id(task_id)
        db = self._crear_sesion()
        try:
            tarea = self._obtener_o_lanzar_error(db, task_id)
            resumen = {"id": tarea.id, "titulo": tarea.titulo}
            db.delete(tarea)
            db.commit()
            return resumen
        finally:
            db.close()

    def __repr__(self) -> str:
        return f"TaskManager(session_factory={self._session_factory})"
