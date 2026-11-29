from datetime import datetime

from sqlalchemy import Boolean, Column, Date, DateTime, Integer, String, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# Archivo SQLite local donde se guardarán las tareas
DATABASE_URL = "sqlite:///./tasks.db"

# check_same_thread=False es necesario en SQLite cuando FastAPI atiende peticiones en distintos hilos
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
Base = declarative_base()


class TaskDB(Base):
    """Modelo de la tabla 'tasks' en SQLite."""

    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, index=True)
    titulo = Column(String, nullable=False, index=True)
    contenido = Column(String, nullable=False)
    deadline = Column(Date, nullable=False)
    completada = Column(Boolean, default=False, nullable=False)
    fecha_creacion = Column(DateTime, default=datetime.now, nullable=False)

    def __repr__(self) -> str:
        return (
            f"TaskDB(id={self.id}, titulo='{self.titulo}', "
            f"deadline={self.deadline}, completada={self.completada})"
        )


def init_db() -> None:
    """Crea las tablas en la base de datos si no existen todavía."""
    Base.metadata.create_all(bind=engine)
