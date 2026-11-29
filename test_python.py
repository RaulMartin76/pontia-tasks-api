import sys
from datetime import date, timedelta

import requests

BASE_URL = "http://localhost:8000"


def test_crear_tarea() -> int:
    """Comprueba la creación de una tarea válida (POST /tasks/)."""
    fecha_futura = (date.today() + timedelta(days=5)).isoformat()
    payload = {
        "titulo": "  preparar entrega pontia  ",
        "contenido": "  Repasar endpoints y probar con requests  ",
        "deadline": fecha_futura,
    }

    response = requests.post(f"{BASE_URL}/tasks/", json=payload)
    assert response.status_code == 201, (
        f"Se esperaba 201 al crear tarea y llegó {response.status_code}: {response.text}"
    )

    data = response.json()
    assert "id" in data and isinstance(data["id"], int)
    # TaskManager normaliza el título poniendo la primera letra en mayúscula
    assert data["titulo"] == "Preparar entrega pontia"
    assert data["contenido"] == "Repasar endpoints y probar con requests"
    assert data["deadline"] == fecha_futura
    assert data["completada"] is False
    assert "fecha_creacion" in data

    print(f"[OK] POST /tasks/ -> 201 (id={data['id']})")
    return data["id"]


def test_obtener_tarea(task_id: int) -> None:
    """Comprueba la consulta por ID existente (200) e inexistente (404)."""
    response = requests.get(f"{BASE_URL}/tasks/{task_id}")
    assert response.status_code == 200, (
        f"Se esperaba 200 al obtener tarea {task_id} y llegó {response.status_code}"
    )

    data = response.json()
    assert data["id"] == task_id
    assert data["titulo"] == "Preparar entrega pontia"
    assert data["contenido"] == "Repasar endpoints y probar con requests"
    assert data["completada"] is False

    # Caso de error 404 para un ID que no existe
    resp_404 = requests.get(f"{BASE_URL}/tasks/999999")
    assert resp_404.status_code == 404, (
        f"Se esperaba 404 para ID inexistente y llegó {resp_404.status_code}"
    )

    print(f"[OK] GET /tasks/{task_id} -> 200 y GET /tasks/999999 -> 404")


def test_marcar_completada(task_id: int) -> None:
    """Comprueba completar una tarea (200) y el error al repetirlo (400)."""
    response = requests.put(f"{BASE_URL}/tasks/{task_id}/completar")
    assert response.status_code == 200, (
        f"Se esperaba 200 al completar tarea {task_id} y llegó {response.status_code}"
    )

    data = response.json()
    assert data["id"] == task_id
    assert data["completada"] is True

    # Intentar completarla otra vez debe devolver 400
    resp_repetida = requests.put(f"{BASE_URL}/tasks/{task_id}/completar")
    assert resp_repetida.status_code == 400, (
        f"Se esperaba 400 al completar dos veces y llegó {resp_repetida.status_code}"
    )

    print(f"[OK] PUT /tasks/{task_id}/completar -> 200 (y repetido -> 400)")


def test_obtener_tareas_caducadas() -> int:
    """Crea una tarea con fecha pasada y verifica que aparece en GET /tasks/caducadas."""
    fecha_pasada = (date.today() - timedelta(days=2)).isoformat()
    payload = {
        "titulo": "tarea atrasada de prueba",
        "contenido": "Debe aparecer en el listado de caducadas",
        "deadline": fecha_pasada,
    }

    resp_creacion = requests.post(f"{BASE_URL}/tasks/", json=payload)
    assert resp_creacion.status_code == 201, (
        f"No se pudo crear tarea caducada: {resp_creacion.status_code}"
    )
    caducada_id = resp_creacion.json()["id"]

    response = requests.get(f"{BASE_URL}/tasks/caducadas")
    assert response.status_code == 200, (
        f"Se esperaba 200 en /tasks/caducadas y llegó {response.status_code}"
    )

    caducadas = response.json()
    assert isinstance(caducadas, list)
    ids_caducadas = [t["id"] for t in caducadas]
    assert caducada_id in ids_caducadas, "La tarea caducada recién creada no aparece"

    hoy_iso = date.today().isoformat()
    for tarea in caducadas:
        assert tarea["completada"] is False
        assert tarea["deadline"] < hoy_iso

    print(f"[OK] GET /tasks/caducadas -> 200 (incluye id={caducada_id})")
    return caducada_id


def test_listar_tareas() -> None:
    """Comprueba el listado general y el filtro ?completada=true."""
    resp_todas = requests.get(f"{BASE_URL}/tasks/")
    assert resp_todas.status_code == 200
    todas = resp_todas.json()
    assert isinstance(todas, list) and len(todas) >= 2

    resp_completadas = requests.get(f"{BASE_URL}/tasks/", params={"completada": "true"})
    assert resp_completadas.status_code == 200
    completadas = resp_completadas.json()
    assert isinstance(completadas, list) and len(completadas) >= 1
    assert all(t["completada"] is True for t in completadas)

    print("[OK] GET /tasks/ y GET /tasks/?completada=true -> 200")


def test_datos_incorrectos() -> None:
    """Envía datos inválidos para comprobar que la API responde con 400."""
    casos_invalidos = [
        {"titulo": "", "contenido": "Texto válido", "deadline": date.today().isoformat()},
        {"titulo": "   ", "contenido": "Texto válido", "deadline": date.today().isoformat()},
        {"titulo": "Fecha mal", "contenido": "Texto válido", "deadline": "fecha-invalida"},
        {},
    ]

    for payload in casos_invalidos:
        resp = requests.post(f"{BASE_URL}/tasks/", json=payload)
        assert resp.status_code == 400, (
            f"Se esperaba 400 para payload {payload} y llegó {resp.status_code}: {resp.text}"
        )

    # ID inválido (<= 0) según la validación de negocio de TaskManager
    resp_id_invalido = requests.get(f"{BASE_URL}/tasks/0")
    assert resp_id_invalido.status_code == 400, (
        f"Se esperaba 400 para /tasks/0 y llegó {resp_id_invalido.status_code}"
    )

    print("[OK] Pruebas de datos incorrectos -> 400")


def test_eliminar_tarea(task_id: int) -> None:
    """Comprueba la eliminación de una tarea (DELETE /tasks/{task_id})."""
    response = requests.delete(f"{BASE_URL}/tasks/{task_id}")
    assert response.status_code == 200, (
        f"Se esperaba 200 al eliminar tarea {task_id} y llegó {response.status_code}"
    )

    data = response.json()
    assert data["tarea"]["id"] == task_id

    resp_after = requests.get(f"{BASE_URL}/tasks/{task_id}")
    assert resp_after.status_code == 404, (
        f"La tarea {task_id} no debería existir tras borrarla (llegó {resp_after.status_code})"
    )

    print(f"[OK] DELETE /tasks/{task_id} -> 200 y GET posterior -> 404")


if __name__ == "__main__":
    print("Ejecutando tests contra", BASE_URL)

    try:
        health = requests.get(f"{BASE_URL}/", timeout=5)
        assert health.status_code == 200
    except requests.exceptions.ConnectionError:
        print(
            "Error: no se pudo conectar con la API en http://localhost:8000.\n"
            "Arranca primero el servidor con: uvicorn api.main:app --reload"
        )
        sys.exit(1)

    tarea_id = None
    caducada_id = None

    try:
        tarea_id = test_crear_tarea()
        test_obtener_tarea(tarea_id)
        test_marcar_completada(tarea_id)
        caducada_id = test_obtener_tareas_caducadas()
        test_listar_tareas()
        test_datos_incorrectos()
    finally:
        # Limpiar las tareas de prueba para dejar la base de datos como estaba
        if tarea_id is not None:
            test_eliminar_tarea(tarea_id)
        if caducada_id is not None:
            test_eliminar_tarea(caducada_id)

    print("Todos los tests completados correctamente.")
