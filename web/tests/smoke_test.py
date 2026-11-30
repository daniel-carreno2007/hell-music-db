"""
Prueba de humo del reproductor web de Hell Music.

Requiere la migracion sql/07_web.sql aplicada en la base de datos configurada
en web/.env. Ejecutar con el Python del entorno virtual:

    web\\.venv\\Scripts\\python.exe web\\tests\\smoke_test.py
"""

from __future__ import annotations

import sys
from pathlib import Path

RUTA_WEB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RUTA_WEB))

import pymysql  # noqa: E402

from app import (  # noqa: E402
    DB_HOST,
    DB_NAME,
    DB_PASSWORD,
    DB_PORT,
    DB_USER,
    app,
)


def limpiar_reproduccion_prueba() -> int:
    """Borra la reproduccion creada por la prueba con una conexion directa."""
    conexion = pymysql.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME,
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True,
        charset="utf8mb4",
    )
    try:
        with conexion.cursor() as cursor:
            cursor.execute(
                """
                DELETE FROM reproduccion
                WHERE id_oyente = 14
                  AND id_cancion = 19
                  AND fecha_hora_reproduccion >= NOW() - INTERVAL 1 MINUTE
                """
            )
            return cursor.rowcount
    finally:
        conexion.close()


def main() -> int:
    cliente = app.test_client()

    try:
        respuesta = cliente.get("/login")
        assert respuesta.status_code == 200, "GET /login no devolvio 200"

        respuesta = cliente.post(
            "/login",
            data={
                "correo": "admin@hellmusic.demo",
                "contrasena": "admin123",
            },
        )
        assert respuesta.status_code == 302, "El login de admin no redirigio"
        destino = respuesta.headers.get("Location", "")
        assert destino.endswith("/admin"), f"Admin redirigido a {destino!r}"

        respuesta = cliente.get("/admin")
        assert respuesta.status_code == 200, "GET /admin no devolvio 200"
        assert "Movimiento" in respuesta.get_data(as_text=True), (
            "El panel no contiene la seccion 'Movimiento'"
        )

        respuesta = cliente.get("/api/canciones?q=Agua")
        assert respuesta.status_code == 200, "La busqueda de canciones fallo"
        canciones = respuesta.get_json()
        assert isinstance(canciones, list) and canciones, (
            "La busqueda de 'Agua' no devolvio resultados"
        )
        assert any("Agua" in cancion["titulo_cancion"] for cancion in canciones), (
            "Los resultados no contienen canciones con 'Agua'"
        )
        assert "contrasena" not in respuesta.get_data(as_text=True), (
            "La API expone informacion de contrasenas"
        )

        respuesta = cliente.post(
            "/api/reproduccion",
            json={
                "id_cancion": 19,
                "segundos_escuchados": 10,
                "origen": "BUSQUEDA",
            },
        )
        assert respuesta.status_code == 200, "El registro de reproduccion fallo"
        assert respuesta.get_json().get("ok") is True, (
            "El registro no devolvio ok=true"
        )

        respuesta = cliente.get("/api/inicio")
        assert respuesta.status_code == 200, "GET /api/inicio no devolvio 200"
        inicio = respuesta.get_json()
        assert isinstance(inicio, dict), (
            "La respuesta de /api/inicio no es un objeto JSON"
        )
        for clave in ("top_canciones", "albumes", "artistas", "recientes"):
            assert clave in inicio, f"La respuesta de inicio no incluye {clave!r}"
        assert inicio["top_canciones"], "top_canciones no debe estar vacio"
        assert inicio["albumes"], "albumes no debe estar vacio"
        assert inicio["artistas"], "artistas no debe estar vacio"
        assert isinstance(inicio["recientes"], list), "recientes debe ser una lista"
        assert any(
            cancion["id_cancion"] == 19 for cancion in inicio["recientes"]
        ), "recientes no contiene la reproduccion recien insertada"

        cliente.get("/logout")

        respuesta = cliente.post(
            "/login",
            data={
                "correo": "oyente@hellmusic.demo",
                "contrasena": "oyente123",
            },
        )
        assert respuesta.status_code == 302, "El login del oyente no redirigio"
        destino = respuesta.headers.get("Location", "")
        assert not destino.endswith("/admin"), (
            "El oyente fue redirigido al panel de administracion"
        )

        respuesta = cliente.get("/admin")
        assert respuesta.status_code == 302, (
            "El oyente pudo acceder al panel sin ser redirigido"
        )

    finally:
        eliminadas = limpiar_reproduccion_prueba()
        print(f"Reproducciones de prueba eliminadas: {eliminadas}")

    print("OK")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:  # noqa: BLE001
        print(f"FALLO: {error}", file=sys.stderr)
        sys.exit(1)
