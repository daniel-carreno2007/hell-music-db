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

        # --- Vistas de detalle ( Fase 2 y 3 ) ---
        respuesta = cliente.get("/api/album/1")
        assert respuesta.status_code == 200, "GET /api/album/1 no devolvio 200"
        datos_album = respuesta.get_json()
        assert "album" in datos_album, "Falta clave 'album' en /api/album/1"
        assert "canciones" in datos_album, "Falta clave 'canciones' en /api/album/1"
        assert "imagen" in datos_album, "Falta clave 'imagen' en /api/album/1"
        assert datos_album["album"]["titulo_album"] == "Horizonte Nocturno"

        respuesta = cliente.get("/api/artista/4")
        assert respuesta.status_code == 200, "GET /api/artista/4 no devolvio 200"
        datos_artista = respuesta.get_json()
        assert "artista" in datos_artista, "Falta clave 'artista' en /api/artista/4"
        assert datos_artista["artista"]["nombre_artistico"] == "Aurora Vega"

        respuesta = cliente.get("/api/playlist/1")
        assert respuesta.status_code == 200, "GET /api/playlist/1 no devolvio 200"
        datos_playlist = respuesta.get_json()
        assert (
            "playlist" in datos_playlist
        ), "Falta clave 'playlist' en /api/playlist/1"
        assert datos_playlist["playlist"]["nombre_playlist"] == "Road trip 01"

        # 404 para id inexistente
        respuesta = cliente.get("/api/album/999999")
        assert respuesta.status_code == 404, "ID inexistente deberia devolver 404"

        # Ruta HTML de detalle (GET /album/1)
        respuesta = cliente.get("/album/1")
        assert respuesta.status_code == 200, "GET /album/1 no devolvio 200"
        html = respuesta.get_data(as_text=True)
        assert "Horizonte Nocturno" in html, "El HTML no contiene el titulo del album"
        assert "boton-reproducir-detalle" in html, (
            "El HTML no contiene botones de reproduccion de detalle"
        )

        # Reproduccion desde detalle (origen ALBUM)
        respuesta = cliente.post(
            "/api/reproduccion",
            json={
                "id_cancion": 1,
                "segundos_escuchados": 10,
                "origen": "ALBUM",
            },
        )
        assert respuesta.status_code == 200, "Reproduccion desde detalle fallo"
        assert respuesta.get_json().get("ok") is True, (
            "Reproduccion desde detalle no devolvio ok=true"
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
