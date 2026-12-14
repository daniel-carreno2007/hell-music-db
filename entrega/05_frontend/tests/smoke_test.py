"""
Prueba de humo del reproductor web de Hell Music (entrega final).

Requiere el esquema final aplicado (03_sql/01_ddl.sql a 05_programacion.sql)
en la base configurada en .env (copie .env.example a .env). Ejecutar con el
Python del entorno virtual creado segun LEEME.txt:

    .venv\\Scripts\\python.exe tests\\smoke_test.py
"""

from __future__ import annotations

import sys
from pathlib import Path

RUTA_WEB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RUTA_WEB))

import html as _html_mod  # noqa: E402
from urllib.parse import quote  # noqa: E402

import pymysql  # noqa: E402

from app import (  # noqa: E402
    DB_HOST,
    DB_NAME,
    DB_PASSWORD,
    DB_PORT,
    DB_USER,
    app,
)


def limpiar_reproduccion_prueba(id_cancion: int) -> int:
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
                DELETE FROM historial_reproduccion
                WHERE nombre_usuario = 'melomano_01'
                  AND id_cancion = %s
                  AND fecha_hora_reproduccion >= NOW() - INTERVAL 1 MINUTE
                """,
                (id_cancion,),
            )
            return cursor.rowcount
    finally:
        conexion.close()


def _limpiar_interaccion_prueba(id_cancion: int, id_artista: int) -> int:
    """Borra historial/calificacion/auditoria/favorito/seguir de la prueba.

    Actua sobre el oyente de demostracion (melomano_02) y la
    cancion/artista elegidos; el favorito vive en la tabla `favorito`.
    """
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
    total = 0
    try:
        with conexion.cursor() as cursor:
            cursor.execute(
                """
                DELETE FROM auditoria_calificacion
                WHERE nombre_usuario = 'melomano_02' AND id_cancion = %s
                """,
                (id_cancion,),
            )
            total += cursor.rowcount
            cursor.execute(
                "DELETE FROM calificacion "
                "WHERE nombre_usuario = 'melomano_02' AND id_cancion = %s",
                (id_cancion,),
            )
            total += cursor.rowcount
            cursor.execute(
                "DELETE FROM historial_reproduccion "
                "WHERE nombre_usuario = 'melomano_02' AND id_cancion = %s",
                (id_cancion,),
            )
            total += cursor.rowcount
            cursor.execute(
                "DELETE FROM seguir "
                "WHERE nombre_usuario = 'melomano_02' "
                "AND id_usuario_artista = %s",
                (id_artista,),
            )
            total += cursor.rowcount
            cursor.execute(
                "DELETE FROM favorito "
                "WHERE nombre_usuario = 'melomano_02' AND id_cancion = %s",
                (id_cancion,),
            )
            total += cursor.rowcount
            return total
    finally:
        conexion.close()


def main() -> int:
    cliente = app.test_client()
    id_cancion_prueba = None
    id_cancion_prueba_hibrida = None
    id_artista_prueba_hibrida = None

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

        # Cancion Jamendo dinamica: el catalogo visible es solo Jamendo, asi
        # que la prueba no depende de ids/titulos del catalogo local borrado.
        respuesta = cliente.get("/api/inicio")
        assert respuesta.status_code == 200, "GET /api/inicio (seleccion) fallo"
        inicio_inicial = respuesta.get_json()
        top_jamendo = [
            cancion
            for cancion in inicio_inicial.get("top_canciones", [])
            if cancion.get("jamendo_id") is not None
        ]
        assert top_jamendo, "top_canciones no contiene canciones Jamendo"
        cancion_jamendo = top_jamendo[0]
        id_cancion_prueba = int(cancion_jamendo["id_cancion"])
        titulo_buscado = cancion_jamendo["titulo_cancion"]
        assert cancion_jamendo.get("portada_url"), (
            "La cancion Jamendo elegida no expone portada_url"
        )
        assert "jamendo" in cancion_jamendo["portada_url"], (
            "La portada de la cancion elegida no es de Jamendo"
        )
        assert cancion_jamendo.get("id_album"), (
            "La cancion Jamendo elegida no expone id_album"
        )
        assert cancion_jamendo.get("id_artista"), (
            "La cancion Jamendo elegida no expone id_artista"
        )
        id_album_prueba = int(cancion_jamendo["id_album"])
        id_artista_prueba = int(cancion_jamendo["id_artista"])

        respuesta = cliente.get("/api/canciones?q=" + quote(titulo_buscado))
        assert respuesta.status_code == 200, "La busqueda de canciones fallo"
        canciones = respuesta.get_json()
        assert isinstance(canciones, list) and canciones, (
            f"La busqueda de {titulo_buscado!r} no devolvio resultados"
        )
        assert any(
            cancion.get("id_cancion") == id_cancion_prueba
            and cancion.get("jamendo_id") is not None
            for cancion in canciones
        ), "Los resultados no contienen la cancion Jamendo buscada"
        assert "contrasena" not in respuesta.get_data(as_text=True), (
            "La API expone informacion de contrasenas"
        )

        respuesta = cliente.post(
            "/api/reproduccion",
            json={
                "id_cancion": id_cancion_prueba,
                "segundos_escuchados": 10,
                "origen": "BUSQUEDA",
            },
        )
        assert respuesta.status_code == 200, "El registro de reproduccion fallo"
        assert respuesta.get_json().get("ok") is True, (
            "El registro no devolvio ok=true"
        )

        # --- Vistas de detalle ( Fase 2 y 3 ) ---
        respuesta = cliente.get(f"/api/album/{id_album_prueba}")
        assert respuesta.status_code == 200, (
            f"GET /api/album/{id_album_prueba} no devolvio 200"
        )
        datos_album = respuesta.get_json()
        assert "album" in datos_album, (
            f"Falta clave 'album' en /api/album/{id_album_prueba}"
        )
        assert "canciones" in datos_album, (
            f"Falta clave 'canciones' en /api/album/{id_album_prueba}"
        )
        assert "imagen" in datos_album, (
            f"Falta clave 'imagen' en /api/album/{id_album_prueba}"
        )
        assert datos_album["album"]["titulo_album"] == cancion_jamendo.get(
            "titulo_album"
        )
        assert datos_album["album"].get("id_artista") == id_artista_prueba
        assert any(
            cancion.get("id_cancion") == id_cancion_prueba
            and cancion.get("jamendo_id") is not None
            for cancion in datos_album["canciones"]
        ), "El album Jamendo no contiene la cancion elegida"

        respuesta = cliente.get(f"/api/artista/{id_artista_prueba}")
        assert respuesta.status_code == 200, (
            f"GET /api/artista/{id_artista_prueba} no devolvio 200"
        )
        datos_artista = respuesta.get_json()
        assert "artista" in datos_artista, (
            f"Falta clave 'artista' en /api/artista/{id_artista_prueba}"
        )
        assert datos_artista["artista"]["nombre_artistico"] == cancion_jamendo.get(
            "artista_principal"
        )
        assert datos_artista["artista"].get("jamendo_id") is not None, (
            "El artista del detalle no es Jamendo"
        )
        assert "lo_sigo" in datos_artista["artista"], (
            "El detalle de artista no incluye lo_sigo"
        )
        assert "total_seguidores" in datos_artista["artista"], (
            "El detalle de artista no incluye total_seguidores"
        )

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

        # Ruta HTML de detalle (GET /album/<id Jamendo>)
        respuesta = cliente.get(f"/album/{id_album_prueba}")
        assert respuesta.status_code == 200, (
            f"GET /album/{id_album_prueba} no devolvio 200"
        )
        html = respuesta.get_data(as_text=True)
        assert datos_album["album"]["titulo_album"] in _html_mod.unescape(html), (
            "El HTML no contiene el titulo del album"
        )
        assert "boton-reproducir-detalle" in html, (
            "El HTML no contiene botones de reproduccion de detalle"
        )

        # Reproduccion desde detalle (origen ALBUM)
        respuesta = cliente.post(
            "/api/reproduccion",
            json={
                "id_cancion": id_cancion_prueba,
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
        for clave in ("top_canciones", "albumes", "artistas", "recientes", "generos"):
            assert clave in inicio, f"La respuesta de inicio no incluye {clave!r}"
        assert inicio["generos"], "generos no debe estar vacio"
        assert "total_canciones" in inicio["generos"][0], (
            "Los generos de inicio no incluyen conteo de canciones"
        )
        assert inicio["top_canciones"], "top_canciones no debe estar vacio"
        assert inicio["albumes"], "albumes no debe estar vacio"
        assert inicio["artistas"], "artistas no debe estar vacio"
        assert isinstance(inicio["recientes"], list), "recientes debe ser una lista"
        assert any(
            cancion["id_cancion"] == id_cancion_prueba
            for cancion in inicio["recientes"]
        ), "recientes no contiene la reproduccion recien insertada"
        assert all(
            cancion.get("jamendo_id") is not None
            for cancion in inicio["top_canciones"]
        ), "top_canciones contiene canciones sin jamendo_id"
        assert all(
            cancion.get("artista_principal") != "Aurora Vega"
            for cancion in inicio["top_canciones"]
        ), "top_canciones aun contiene una artista del catalogo local"

        # --- Navegacion y heroes de detalle (ids reales de la API) ---
        assert any(cancion.get("id_artista") for cancion in inicio["top_canciones"]), (
            "top_canciones no expone id_artista para enlazar al artista"
        )
        assert any(cancion.get("id_artista") for cancion in canciones), (
            "/api/canciones no expone id_artista para enlazar al artista"
        )
        album_navegacion = next(
            (a for a in inicio["albumes"] if a.get("portada_url")),
            inicio["albumes"][0],
        )
        assert album_navegacion.get("id_album"), "albumes sin id_album"
        assert album_navegacion.get("id_artista"), (
            "albumes de /api/inicio no exponen id_artista"
        )
        id_album_navegacion = int(album_navegacion["id_album"])
        id_artista_navegacion = int(album_navegacion["id_artista"])

        respuesta = cliente.get("/")
        assert respuesta.status_code == 200, "GET / (inicio) no devolvio 200"
        assert "boton-recomendacion" in respuesta.get_data(as_text=True), (
            "El inicio no contiene el boton de recomendacion"
        )

        respuesta = cliente.get(f"/album/{id_album_navegacion}")
        assert respuesta.status_code == 200, (
            f"GET /album/{id_album_navegacion} no devolvio 200"
        )
        html_album = respuesta.get_data(as_text=True)
        assert "detalle-hero" in html_album, "El detalle de album no tiene hero"
        assert f'href="/artista/{id_artista_navegacion}"' in html_album, (
            "El detalle de album no enlaza a su artista"
        )
        assert "boton-play-principal" in html_album, (
            "El detalle de album no tiene boton principal de reproduccion"
        )

        respuesta = cliente.get(f"/artista/{id_artista_navegacion}")
        assert respuesta.status_code == 200, (
            f"GET /artista/{id_artista_navegacion} no devolvio 200"
        )
        html_artista = respuesta.get_data(as_text=True)
        assert "detalle-hero" in html_artista, "El detalle de artista no tiene hero"
        assert f'href="/album/{id_album_navegacion}"' in html_artista, (
            "La discografia del artista no enlaza a su album"
        )
        assert "boton-play-principal" in html_artista, (
            "El detalle de artista no tiene boton principal de reproduccion"
        )

        js_inicio = (RUTA_WEB / "static" / "js" / "player.js").read_text(
            encoding="utf-8"
        )
        assert "/album/" in js_inicio, "player.js no genera enlaces a /album/"
        assert "/artista/" in js_inicio, "player.js no genera enlaces a /artista/"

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

        # --- Interaccion social (esquema literal), como oyente demo ---
        conexion_prueba = pymysql.connect(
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
            with conexion_prueba.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT c.id_cancion,
                           ca.id_usuario_artista AS id_artista
                    FROM cancion c
                    LEFT JOIN (
                        SELECT id_cancion,
                               MIN(id_usuario_artista) AS id_usuario_artista
                        FROM cancion_artista
                        GROUP BY id_cancion
                    ) ca ON ca.id_cancion = c.id_cancion
                    WHERE c.jamendo_id IS NOT NULL
                      AND NOT EXISTS (
                            SELECT 1 FROM historial_reproduccion r
                            WHERE r.nombre_usuario = 'melomano_02'
                              AND r.id_cancion = c.id_cancion)
                      AND NOT EXISTS (
                            SELECT 1 FROM calificacion ca2
                            WHERE ca2.nombre_usuario = 'melomano_02'
                              AND ca2.id_cancion = c.id_cancion)
                    ORDER BY c.id_cancion
                    LIMIT 1
                    """
                )
                fila_cancion = cursor.fetchone()
                if fila_cancion is None:
                    cursor.execute(
                        """
                        SELECT c.id_cancion,
                               ca.id_usuario_artista AS id_artista
                        FROM cancion c
                        LEFT JOIN (
                            SELECT id_cancion,
                                   MIN(id_usuario_artista) AS id_usuario_artista
                            FROM cancion_artista
                            GROUP BY id_cancion
                        ) ca ON ca.id_cancion = c.id_cancion
                        WHERE c.jamendo_id IS NOT NULL
                        ORDER BY c.id_cancion LIMIT 1
                        """
                    )
                    fila_cancion = cursor.fetchone()
        finally:
            conexion_prueba.close()
        assert fila_cancion is not None, "No hay canciones Jamendo en el catalogo"
        assert fila_cancion["id_artista"] is not None, (
            "La cancion Jamendo elegida no tiene artista principal"
        )
        id_cancion_prueba_hibrida = int(fila_cancion["id_cancion"])
        id_artista_prueba_hibrida = int(fila_cancion["id_artista"])
        _limpiar_interaccion_prueba(
            id_cancion_prueba_hibrida, id_artista_prueba_hibrida
        )

        respuesta = cliente.get("/api/generos")
        assert respuesta.status_code == 200, "GET /api/generos no devolvio 200"
        generos = respuesta.get_json()
        assert isinstance(generos, list) and generos, "/api/generos esta vacio"
        assert "total_canciones" in generos[0], "Falta total_canciones en /api/generos"

        nombre_genero = generos[0]["nombre_genero"]
        respuesta = cliente.get("/api/canciones?genero=" + quote(nombre_genero))
        assert respuesta.status_code == 200, "La busqueda por genero fallo"
        por_genero = respuesta.get_json()
        assert isinstance(por_genero, list) and por_genero, (
            "La busqueda por genero no devolvio resultados"
        )
        for clave in (
            "genero_principal",
            "puntaje_promedio",
            "total_calificaciones",
            "mi_puntaje",
            "es_favorita",
        ):
            assert clave in por_genero[0], f"Falta {clave!r} en /api/canciones"

        # Me gusta: encender y apagar.
        respuesta = cliente.post(
            f"/api/canciones/{id_cancion_prueba_hibrida}/favorito"
        )
        assert respuesta.status_code == 200, "POST favorito (on) fallo"
        assert respuesta.get_json().get("es_favorito") is True, (
            "El favorito no se encendio"
        )
        respuesta = cliente.post(
            f"/api/canciones/{id_cancion_prueba_hibrida}/favorito"
        )
        assert respuesta.status_code == 200, "POST favorito (off) fallo"
        assert respuesta.get_json().get("es_favorito") is False, (
            "El favorito no se apago"
        )

        # Seguir artista: encender y apagar.
        respuesta = cliente.post(
            f"/api/artistas/{id_artista_prueba_hibrida}/seguir"
        )
        assert respuesta.status_code == 200, "POST seguir (on) fallo"
        assert respuesta.get_json().get("lo_sigo") is True, "Seguir no se encendio"
        respuesta = cliente.post(
            f"/api/artistas/{id_artista_prueba_hibrida}/seguir"
        )
        assert respuesta.status_code == 200, "POST seguir (off) fallo"
        assert respuesta.get_json().get("lo_sigo") is False, "Seguir no se apago"

        # Calificacion: puntaje invalido -> 400.
        for puntaje_invalido in (0, 6):
            respuesta = cliente.post(
                f"/api/canciones/{id_cancion_prueba_hibrida}/calificacion",
                json={"puntaje": puntaje_invalido},
            )
            assert respuesta.status_code == 400, (
                f"Puntaje {puntaje_invalido} deberia devolver 400"
            )

        # Calificacion sin reproduccion previa -> 403.
        respuesta = cliente.post(
            f"/api/canciones/{id_cancion_prueba_hibrida}/calificacion",
            json={"puntaje": 5},
        )
        assert respuesta.status_code == 403, (
            "Calificar sin reproduccion previa deberia devolver 403"
        )

        # Reproduccion de prueba -> calificacion valida (upsert x2).
        respuesta = cliente.post(
            "/api/reproduccion",
            json={
                "id_cancion": id_cancion_prueba_hibrida,
                "segundos_escuchados": 10,
                "origen": "BUSQUEDA",
            },
        )
        assert respuesta.status_code == 200, "La reproduccion hibrida fallo"
        respuesta = cliente.post(
            f"/api/canciones/{id_cancion_prueba_hibrida}/calificacion",
            json={"puntaje": 5},
        )
        assert respuesta.status_code == 200, "La calificacion valida fallo"
        assert respuesta.get_json().get("puntaje") == 5, (
            "La calificacion no devolvio el puntaje enviado"
        )
        respuesta = cliente.post(
            f"/api/canciones/{id_cancion_prueba_hibrida}/calificacion",
            json={"puntaje": 4},
        )
        assert respuesta.status_code == 200, "El cambio de calificacion fallo"
        assert respuesta.get_json().get("puntaje") == 4, (
            "El cambio de calificacion no devolvio el nuevo puntaje"
        )

        # Recomendacion via fn_recomendar_cancion (con historial: no NULL).
        respuesta = cliente.get("/api/recomendacion")
        assert respuesta.status_code == 200, "GET /api/recomendacion fallo"
        assert respuesta.get_json().get("recomendacion") is not None, (
            "La recomendacion llego vacia pese al historial del oyente demo"
        )

        # /favoritos: pagina propia desde la tabla favorito (sin redirect).
        respuesta = cliente.get("/favoritos")
        assert respuesta.status_code == 200, "GET /favoritos no devolvio 200"
        html_favoritos = respuesta.get_data(as_text=True)
        assert "Mis canciones favoritas" in html_favoritos, (
            "La pagina de favoritos no muestra su titulo"
        )
        conexion_fav = pymysql.connect(
            host=DB_HOST, port=DB_PORT, user=DB_USER, password=DB_PASSWORD,
            database=DB_NAME, cursorclass=pymysql.cursors.DictCursor,
            autocommit=True, charset="utf8mb4",
        )
        try:
            with conexion_fav.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT c.titulo_cancion FROM favorito f
                    JOIN cancion c ON c.id_cancion = f.id_cancion
                    WHERE f.nombre_usuario = 'melomano_02'
                    ORDER BY c.titulo_cancion LIMIT 1
                    """
                )
                titulo_fav = cursor.fetchone()["titulo_cancion"]
        finally:
            conexion_fav.close()
        assert _html_mod.unescape(titulo_fav) in html_favoritos, (
            "La pagina de favoritos no lista las filas de la tabla favorito"
        )

        # --- Registro de oyente via SP (API), duplicado y login nuevo ---
        cliente.get("/logout")
        conexion_reg = pymysql.connect(
            host=DB_HOST, port=DB_PORT, user=DB_USER, password=DB_PASSWORD,
            database=DB_NAME, cursorclass=pymysql.cursors.DictCursor,
            autocommit=True, charset="utf8mb4",
        )
        try:
            with conexion_reg.cursor() as cursor:
                cursor.execute(
                    "DELETE FROM oyente WHERE nombre_usuario = 'smoke_melomano'"
                )
                cursor.execute(
                    "DELETE FROM usuario WHERE correo = 'smoke.oyente@demo.com'"
                )
        finally:
            conexion_reg.close()
        respuesta = cliente.post(
            "/api/registro-oyente",
            json={
                "correo": "smoke.oyente@demo.com",
                "nombre": "Oyente Smoke",
                "contrasena": "smoke123",
                "pais": "Colombia",
                "nombre_usuario": "smoke_melomano",
                "sexo": "Femenino",
                "fecha_nacimiento": "2000-01-01",
            },
        )
        assert respuesta.status_code == 200, "POST /api/registro-oyente fallo"
        assert respuesta.get_json().get("ok") is True, (
            "El registro por SP no devolvio ok=true"
        )
        respuesta = cliente.post(
            "/api/registro-oyente",
            json={
                "correo": "smoke.oyente@demo.com",
                "nombre": "Oyente Smoke",
                "contrasena": "smoke123",
                "pais": "Colombia",
                "nombre_usuario": "smoke_melomano",
                "sexo": "Femenino",
                "fecha_nacimiento": "2000-01-01",
            },
        )
        assert respuesta.status_code == 409, (
            "El registro duplicado deberia devolver 409"
        )
        respuesta = cliente.post(
            "/login",
            data={
                "correo": "smoke.oyente@demo.com",
                "contrasena": "smoke123",
            },
        )
        assert respuesta.status_code == 302, "El login del oyente nuevo fallo"
        respuesta = cliente.get("/favoritos")
        assert respuesta.status_code == 200, (
            "El oyente nuevo no puede abrir /favoritos (lista vacia)"
        )
        cliente.get("/logout")
        conexion_reg = pymysql.connect(
            host=DB_HOST, port=DB_PORT, user=DB_USER, password=DB_PASSWORD,
            database=DB_NAME, cursorclass=pymysql.cursors.DictCursor,
            autocommit=True, charset="utf8mb4",
        )
        try:
            with conexion_reg.cursor() as cursor:
                cursor.execute(
                    "DELETE FROM oyente WHERE nombre_usuario = 'smoke_melomano'"
                )
                cursor.execute(
                    "DELETE FROM usuario WHERE correo = 'smoke.oyente@demo.com'"
                )
        finally:
            conexion_reg.close()

    finally:
        if id_cancion_prueba is not None:
            eliminadas = limpiar_reproduccion_prueba(id_cancion_prueba)
            print(f"Reproducciones de prueba eliminadas: {eliminadas}")
        if id_cancion_prueba_hibrida is not None:
            eliminadas_hibridas = _limpiar_interaccion_prueba(
                id_cancion_prueba_hibrida, id_artista_prueba_hibrida
            )
            print(
                "Interacciones de prueba eliminadas: "
                f"{eliminadas_hibridas}"
            )

    print("OK")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:  # noqa: BLE001
        print(f"FALLO: {error}", file=sys.stderr)
        sys.exit(1)
