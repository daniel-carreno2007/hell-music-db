"""
Hell Music - reproductor web (copia de entrega, esquema final 03_sql).

Dos perfiles:
  * OYENTE: iniciar sesion, buscar canciones, reproducir audio, registrar
    reproducciones, calificar tras escuchar, favoritos y recomendacion.
  * ADMIN: panel con estadisticas de actividad de los usuarios.

Solo usa Flask + Jinja, JavaScript sin frameworks, audio HTML5 y MySQL.
La conexion se lee solo de variables de entorno (DB_HOST/DB_PORT/DB_USER/
DB_PASSWORD/DB_NAME, ver .env.example y LEEME.txt). Todo dato de usuario
viaja como parametro %s; los unicos f-strings de SQL interpolan constantes
internas sin datos de usuario (marcadores %s, lista de columnas y clausula
WHERE construida solo con fragmentos constantes), documentado en cada sitio.
"""

from __future__ import annotations

import hashlib
import os
from datetime import date, timedelta
from functools import wraps
from pathlib import Path

import pymysql
from dotenv import load_dotenv
from flask import (
    Flask,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_NAME = os.getenv("DB_NAME", "hell_music")

# historial_reproduccion (estructura literal) no almacena origen:
# la API de reproduccion ignora cualquier `origen` que envie el cliente.

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("FLASK_SECRET_KEY", "change-me")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"


# ----------------------------------------------------------------------------
# Conexion a MySQL: una conexion por request, cerrada en teardown_appcontext.
# ----------------------------------------------------------------------------
def crear_conexion() -> pymysql.connections.Connection:
    """Crea una conexion nueva con DictCursor y autocommit."""
    return pymysql.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME,
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True,
        charset="utf8mb4",
    )


def get_db() -> pymysql.connections.Connection:
    """Devuelve la conexion asociada al request actual."""
    if "db" not in g:
        g.db = crear_conexion()
    return g.db


@app.teardown_appcontext
def cerrar_db(exception: BaseException | None = None) -> None:
    """Cierra la conexion al terminar el request."""
    conexion = g.pop("db", None)
    if conexion is not None:
        conexion.close()


def _clase_gradiente(identificador) -> str:
    """Devuelve una clase CSS gradiente-N deterministica a partir de un id.

    Usa MD5 del id (en lugar de hash() de Python) para que el resultado sea
    estable entre procesos y reinicios del interprete.
    """
    digest = hashlib.md5(str(identificador).encode("utf-8")).hexdigest()
    return "gradiente-" + str(int(digest, 16) % 8)


app.jinja_env.globals["clase_gradiente"] = _clase_gradiente


def _verificar_esquema_web() -> None:
    """Comprueba al arrancar que el esquema final (03_sql/01 a 05) este aplicado."""
    try:
        conexion = crear_conexion()
    except pymysql.err.OperationalError as exc:
        raise RuntimeError(
            "No se pudo conectar a MySQL con la configuracion de web/.env. "
            "Verifique que el servidor este activo y que las credenciales sean "
            "correctas."
        ) from exc

    try:
        with conexion.cursor() as cursor:
            cursor.execute(
                """
                SELECT COUNT(*) AS total
                FROM information_schema.COLUMNS
                WHERE TABLE_SCHEMA = %s
                  AND TABLE_NAME = 'usuario'
                  AND COLUMN_NAME = 'es_admin'
                """,
                (DB_NAME,),
            )
            fila = cursor.fetchone()

            cursor.execute(
                """
                SELECT TABLE_NAME, COLUMN_NAME
                FROM information_schema.COLUMNS
                WHERE TABLE_SCHEMA = %s
                  AND (
                        (TABLE_NAME = 'artista' AND COLUMN_NAME = 'foto_url')
                     OR (TABLE_NAME = 'cancion' AND COLUMN_NAME = 'jamendo_id')
                     OR (TABLE_NAME = 'calificacion' AND COLUMN_NAME = 'calificacion')
                     OR (TABLE_NAME = 'cancion' AND COLUMN_NAME = 'id_genero')
                     OR (TABLE_NAME = 'historial_reproduccion' AND COLUMN_NAME = 'segundos_escuchados')
                  )
                """,
                (DB_NAME,),
            )
            columnas_hibridas = {
                (fila_h["TABLE_NAME"], fila_h["COLUMN_NAME"])
                for fila_h in cursor.fetchall()
            }
    finally:
        conexion.close()

    if not fila or fila["total"] == 0:
        raise RuntimeError(
            "Falta la columna usuario.es_admin. Ejecute '03_sql/01_ddl.sql' "
            "a '05_programacion.sql' antes de iniciar la aplicacion."
        )

    esperadas_hibridas = {
        ("artista", "foto_url"),
        ("cancion", "jamendo_id"),
        ("calificacion", "calificacion"),
        ("cancion", "id_genero"),
        ("historial_reproduccion", "segundos_escuchados"),
    }
    if columnas_hibridas != esperadas_hibridas:
        raise RuntimeError(
            "Falta aplicar el esquema final: ejecute '03_sql/01_ddl.sql' "
            "a '05_programacion.sql' antes de iniciar la aplicacion."
        )


# ----------------------------------------------------------------------------
# Decoradores de autenticacion y autorizacion.
# ----------------------------------------------------------------------------
def login_required(view):
    """Redirige a /login cuando no hay sesion iniciada."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped


def api_login_required(view):
    """Responde 401 JSON cuando no hay sesion iniciada."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            return jsonify({"error": "No autenticado"}), 401
        return view(*args, **kwargs)

    return wrapped


def admin_required(view):
    """Restringe el acceso a usuarios con es_admin = TRUE."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("es_admin"):
            flash("Acceso restringido a administradores.", "error")
            return redirect(url_for("index"))
        return view(*args, **kwargs)

    return wrapped


# ----------------------------------------------------------------------------
# Utilidades de la version hibrida: generos, calificaciones, favoritos.
# ----------------------------------------------------------------------------
def _enriquecer_canciones(cursor, canciones, nombre_usuario=None):
    """Agrega genero directo, portada, calificaciones y favorito a una lista.

    Campos agregados por cancion: `generos` (lista con el genero directo),
    `genero_principal`, `genero` (alias), `portada_url` (propia o del album),
    `album_portada_url`, `licencia_url`, `jamendo_id`, `puntaje_promedio`,
    `total_calificaciones`, `mi_puntaje`, `es_favorita`/`es_favorito`,
    `tiene_reproduccion` e `id_artista` (artista principal determinista,
    para enlazar a `/artista/<id>`).
    """
    if not canciones:
        return canciones

    ids = [cancion["id_cancion"] for cancion in canciones]
    # Solo marcadores %s (sin datos): los valores viajan parametrizados.
    marcadores = ", ".join(["%s"] * len(ids))

    cursor.execute(
        f"""
        SELECT c.id_cancion, g.id_genero, g.nombre_genero
        FROM cancion c
        JOIN genero g ON g.id_genero = c.id_genero
        WHERE c.id_cancion IN ({marcadores})
        """,
        ids,
    )
    generos = {}
    for fila in cursor.fetchall():
        generos.setdefault(fila["id_cancion"], []).append(
            {"id_genero": fila["id_genero"], "nombre_genero": fila["nombre_genero"]}
        )

    cursor.execute(
        f"""
        SELECT c.id_cancion, c.portada_url, c.licencia_url, c.jamendo_id,
               al.portada_url AS album_portada_url
        FROM cancion c
        LEFT JOIN album al ON al.id_album = c.id_album
        WHERE c.id_cancion IN ({marcadores})
        """,
        ids,
    )
    portadas = {fila["id_cancion"]: fila for fila in cursor.fetchall()}

    # Artista principal determinista: menor id_usuario_artista de la cancion.
    cursor.execute(
        f"""
        SELECT id_cancion, MIN(id_usuario_artista) AS id_usuario_artista
        FROM cancion_artista
        WHERE id_cancion IN ({marcadores})
        GROUP BY id_cancion
        """,
        ids,
    )
    artistas_principales = {
        fila["id_cancion"]: fila["id_usuario_artista"] for fila in cursor.fetchall()
    }

    cursor.execute(
        f"""
        SELECT id_cancion, AVG(calificacion) AS puntaje_promedio,
               COUNT(*) AS total_calificaciones
        FROM calificacion
        WHERE id_cancion IN ({marcadores})
        GROUP BY id_cancion
        """,
        ids,
    )
    agregados = {fila["id_cancion"]: fila for fila in cursor.fetchall()}

    mi_puntaje = {}
    favoritas = set()
    reproducidas = set()
    if nombre_usuario is not None:
        cursor.execute(
            f"""
            SELECT id_cancion, calificacion FROM calificacion
            WHERE nombre_usuario = %s AND id_cancion IN ({marcadores})
            """,
            [nombre_usuario] + ids,
        )
        mi_puntaje = {
            fila["id_cancion"]: int(fila["calificacion"]) for fila in cursor.fetchall()
        }

        cursor.execute(
            f"""
            SELECT id_cancion FROM favorito
            WHERE nombre_usuario = %s AND id_cancion IN ({marcadores})
            """,
            [nombre_usuario] + ids,
        )
        favoritas = {fila["id_cancion"] for fila in cursor.fetchall()}

        cursor.execute(
            f"""
            SELECT DISTINCT id_cancion FROM historial_reproduccion
            WHERE nombre_usuario = %s AND id_cancion IN ({marcadores})
            """,
            [nombre_usuario] + ids,
        )
        reproducidas = {fila["id_cancion"] for fila in cursor.fetchall()}

    for cancion in canciones:
        id_cancion = cancion["id_cancion"]
        lista_generos = generos.get(id_cancion, [])
        cancion["generos"] = lista_generos
        cancion["genero_principal"] = (
            lista_generos[0]["nombre_genero"] if lista_generos else None
        )
        cancion["genero"] = cancion["genero_principal"]

        datos_portada = portadas.get(id_cancion, {})
        cancion["album_portada_url"] = datos_portada.get("album_portada_url")
        cancion["portada_url"] = (
            datos_portada.get("portada_url") or cancion["album_portada_url"]
        )
        cancion["licencia_url"] = datos_portada.get("licencia_url")
        cancion["jamendo_id"] = datos_portada.get("jamendo_id")
        cancion["id_artista"] = cancion.get("id_artista") or artistas_principales.get(
            id_cancion
        )

        agregado = agregados.get(id_cancion)
        promedio = agregado["puntaje_promedio"] if agregado else None
        cancion["puntaje_promedio"] = float(promedio) if promedio is not None else None
        cancion["total_calificaciones"] = (
            int(agregado["total_calificaciones"]) if agregado else 0
        )
        cancion["mi_puntaje"] = mi_puntaje.get(id_cancion)
        cancion["es_favorita"] = id_cancion in favoritas
        cancion["es_favorito"] = cancion["es_favorita"]
        cancion["tiene_reproduccion"] = id_cancion in reproducidas

    return canciones

def _formato_duracion_total(segundos: int) -> str:
    """Formatea una duracion total en segundos: '12 min', '1 h 5 min'."""
    total = max(0, int(segundos or 0))
    horas, resto = divmod(total, 3600)
    minutos, segs = divmod(resto, 60)
    if horas:
        return f"{horas} h {minutos} min" if minutos else f"{horas} h"
    if minutos:
        return f"{minutos} min"
    return f"{segs} s"


def _primera_cancion_reproducible(canciones):
    """Primera cancion con audio disponible (o la primera si ninguna tiene)."""
    for cancion in canciones:
        if cancion.get("ruta_archivo_audio"):
            return cancion
    return canciones[0] if canciones else None


# ----------------------------------------------------------------------------
# Autenticacion.
# ----------------------------------------------------------------------------
@app.route("/login", methods=["GET", "POST"])
def login():
    """Formulario de ingreso con correo y contrasena."""
    if session.get("user_id"):
        destino = "admin" if session.get("es_admin") else "index"
        return redirect(url_for(destino))

    if request.method == "POST":
        correo = (request.form.get("correo") or "").strip()
        contrasena = request.form.get("contrasena") or ""

        if not correo or not contrasena:
            flash("Ingrese correo y contrasena.", "error")
            return render_template("login.html")

        with get_db().cursor() as cursor:
            cursor.execute(
                """
                SELECT u.id_usuario,
                       u.nombre,
                       u.contrasena_hash,
                       u.activo,
                       u.es_admin,
                       o.nombre_usuario AS oyente_nombre_usuario,
                       o.id_usuario_oyente
                FROM usuario u
                LEFT JOIN oyente o ON o.id_usuario_oyente = u.id_usuario
                WHERE u.correo = %s
                """,
                (correo,),
            )
            usuario = cursor.fetchone()

        # Sin discriminador: se exige fila en oyente (o ser admin).
        credenciales_ok = (
            usuario is not None
            and check_password_hash(usuario["contrasena_hash"], contrasena)
            and bool(usuario["activo"])
            and (bool(usuario["es_admin"]) or usuario["id_usuario_oyente"] is not None)
        )

        if not credenciales_ok:
            flash("Correo o contrasena incorrectos, o usuario inactivo.", "error")
            return render_template("login.html")

        session.clear()
        session["user_id"] = usuario["id_usuario"]
        session["nombre_usuario"] = usuario["oyente_nombre_usuario"]
        session["user_name"] = usuario["oyente_nombre_usuario"] or usuario["nombre"]
        session["es_admin"] = bool(usuario["es_admin"])

        flash(f"Bienvenido, {session['user_name']}.", "ok")
        destino = "admin" if session["es_admin"] else "index"
        return redirect(url_for(destino))

    return render_template("login.html")


@app.get("/logout")
def logout():
    """Cierra la sesion y vuelve al login."""
    session.clear()
    return redirect(url_for("login"))


# ----------------------------------------------------------------------------
# Paginas.
# ----------------------------------------------------------------------------
@app.get("/")
@login_required
def index():
    """Reproductor del oyente."""
    return render_template("index.html")


# ----------------------------------------------------------------------------
# Rutas HTML de detalle.
# ----------------------------------------------------------------------------
@app.get("/album/<int:id_album>")
@login_required
def detalle_album(id_album: int):
    """Detalle de un album con lista de canciones."""
    with get_db().cursor() as cursor:
        cursor.execute(
            "SELECT * FROM vw_album_detalle WHERE id_album = %s",
            (id_album,),
        )
        album = cursor.fetchone()
        if album is None:
            return (
                render_template("error.html", codigo=404, mensaje="Album no encontrado"),
                404,
            )

        cursor.execute(
            """
            SELECT id_cancion, titulo_cancion, duracion_segundos, es_explicita,
                   ruta_archivo_audio, id_album, titulo_album, anio_lanzamiento,
                   artista_principal
            FROM vw_catalogo_canciones
            WHERE id_album = %s
            ORDER BY id_cancion
            """,
            (id_album,),
        )
        canciones = cursor.fetchall()
        canciones = _enriquecer_canciones(cursor, canciones, session.get("nombre_usuario"))

        # La vista no expone el artista del album: se lee de la tabla.
        cursor.execute(
            "SELECT id_usuario_artista FROM album WHERE id_album = %s", (id_album,)
        )
        fila_artista = cursor.fetchone()
        if fila_artista is not None:
            album["id_artista"] = fila_artista["id_usuario_artista"]

    total_segundos = sum(int(c["duracion_segundos"] or 0) for c in canciones)
    album["total_canciones"] = len(canciones)
    album["duracion_total_segundos"] = total_segundos
    album["duracion_total_formato"] = _formato_duracion_total(total_segundos)

    for cancion in canciones:
        cancion["es_explicita"] = bool(cancion["es_explicita"])
        cancion["gradiente"] = _clase_gradiente(cancion["id_cancion"])
        dur = int(cancion["duracion_segundos"])
        cancion["duracion_formato"] = "{}:{:02d}".format(dur // 60, dur % 60)

    return render_template(
        "detalle_album.html",
        album=album,
        canciones=canciones,
        primera_cancion=_primera_cancion_reproducible(canciones),
        gradiente_album=_clase_gradiente(id_album),
    )


@app.get("/artista/<int:id_artista>")
@login_required
def detalle_artista(id_artista: int):
    """Detalle de un artista con lista de canciones principales."""
    with get_db().cursor() as cursor:
        cursor.execute(
            """
            SELECT v.id_usuario_artista AS id_artista, v.nombre_artista AS nombre_artistico, v.biografia,
                   v.tipo_artista, v.pais_origen,
                   a.foto_url, a.jamendo_id, a.id_usuario_disquera AS id_disquera,
                   EXISTS (
                       SELECT 1 FROM seguir s
                       WHERE s.id_usuario_artista = v.id_usuario_artista AND s.nombre_usuario = %s
                   ) AS lo_sigo,
                   (SELECT COUNT(*) FROM seguir s
                    WHERE s.id_usuario_artista = v.id_usuario_artista) AS total_seguidores
            FROM vw_artista_publico v
            JOIN artista a ON a.id_usuario_artista = v.id_usuario_artista
            WHERE v.id_usuario_artista = %s
            """,
            (session.get("nombre_usuario"), id_artista),
        )
        artista = cursor.fetchone()
        if artista is None:
            return (
                render_template(
                    "error.html", codigo=404, mensaje="Artista no encontrado"
                ),
                404,
            )
        artista["lo_sigo"] = bool(artista["lo_sigo"])
        artista["total_seguidores"] = int(artista["total_seguidores"])

        cursor.execute(
            """
            SELECT c.id_cancion, c.titulo_cancion, c.duracion_segundos,
                   c.es_explicita, c.ruta_archivo_audio, c.id_album,
                   al.titulo_album, al.anio_lanzamiento,
                   al.portada_url AS album_portada_url,
                   ar.id_usuario_artista AS id_artista,
                   ar.nombre_artista AS artista_principal,
                   (SELECT COUNT(*) FROM historial_reproduccion r
                     WHERE r.id_cancion = c.id_cancion) AS total_reproducciones
            FROM cancion c
            JOIN (
                SELECT id_cancion,
                       MIN(id_usuario_artista) AS id_usuario_artista
                FROM cancion_artista
                GROUP BY id_cancion
            ) ca ON ca.id_cancion = c.id_cancion
            JOIN artista ar ON ar.id_usuario_artista = ca.id_usuario_artista
            LEFT JOIN album al ON al.id_album = c.id_album
            WHERE ca.id_usuario_artista = %s
            ORDER BY c.id_cancion
            """,
            (id_artista,),
        )
        canciones = cursor.fetchall()
        canciones = _enriquecer_canciones(cursor, canciones, session.get("nombre_usuario"))

        cursor.execute(
            """
            SELECT id_album, titulo_album, anio_lanzamiento, portada_url
            FROM album
            WHERE id_usuario_artista = %s
            ORDER BY anio_lanzamiento DESC, titulo_album
            """,
            (id_artista,),
        )
        albumes = cursor.fetchall()

    artista["total_canciones"] = len(canciones)
    artista["total_albumes"] = len(albumes)
    for album in albumes:
        album["gradiente"] = _clase_gradiente(album["id_album"])

    for cancion in canciones:
        cancion["es_explicita"] = bool(cancion["es_explicita"])
        cancion["gradiente"] = _clase_gradiente(cancion["id_cancion"])
        cancion["total_reproducciones"] = int(
            cancion.get("total_reproducciones") or 0
        )
        dur = int(cancion["duracion_segundos"])
        cancion["duracion_formato"] = "{}:{:02d}".format(dur // 60, dur % 60)

    return render_template(
        "detalle_artista.html",
        artista=artista,
        canciones=canciones,
        albumes=albumes,
        primera_cancion=_primera_cancion_reproducible(canciones),
        gradiente_artista=_clase_gradiente(id_artista),
    )


@app.get("/usuario/<int:id_usuario>")
@login_required
def detalle_usuario(id_usuario: int):
    """Detalle de un usuario con reproducciones recientes."""
    with get_db().cursor() as cursor:
        cursor.execute(
            "SELECT * FROM vw_usuario_publico WHERE id_usuario = %s",
            (id_usuario,),
        )
        usuario = cursor.fetchone()
        if usuario is None:
            return (
                render_template(
                    "error.html", codigo=404, mensaje="Usuario no encontrado"
                ),
                404,
            )

        cursor.execute(
            """
            SELECT id_cancion, titulo_cancion, fecha_hora_reproduccion,
                   segundos_escuchados
            FROM vw_historial_analitica
            WHERE nombre_usuario = (SELECT nombre_usuario FROM oyente WHERE id_usuario_oyente = %s)
            ORDER BY fecha_hora_reproduccion DESC
            LIMIT 50
            """,
            (id_usuario,),
        )
        reproducciones = cursor.fetchall()

    for rep in reproducciones:
        rep["gradiente"] = _clase_gradiente(rep["id_cancion"])
        if rep["fecha_hora_reproduccion"] is not None:
            rep["fecha_hora_reproduccion"] = rep[
                "fecha_hora_reproduccion"
            ].isoformat()

    return render_template(
        "detalle_usuario.html",
        usuario=usuario,
        reproducciones=reproducciones,
        gradiente_usuario=_clase_gradiente(id_usuario),
    )


@app.get("/playlist/<int:id_playlist>")
@login_required
def detalle_playlist(id_playlist: int):
    """Detalle de una playlist con lista de canciones."""
    with get_db().cursor() as cursor:
        # Directo (no vw_playlist_publica): el dueno debe ver su playlist
        # privada aunque es_publica = FALSE.
        cursor.execute(
            """
            SELECT p.id_playlist, p.nombre_playlist,
                   p.fecha_creacion, p.es_publica,
                   o.nombre_usuario AS creador,
                   (SELECT COUNT(*) FROM playlist_cancion pc2
                    WHERE pc2.id_playlist = p.id_playlist) AS num_canciones
            FROM playlist p
            JOIN oyente o ON o.nombre_usuario = p.nombre_usuario
            WHERE p.id_playlist = %s
              AND (p.es_publica = TRUE OR p.nombre_usuario = %s)
            """,
            (id_playlist, session.get("nombre_usuario")),
        )
        playlist = cursor.fetchone()
        if playlist is None:
            return (
                render_template(
                    "error.html", codigo=404, mensaje="Playlist no encontrada"
                ),
                404,
            )

        cursor.execute(
            """
            SELECT c.id_cancion, c.titulo_cancion, c.duracion_segundos,
                   c.es_explicita, c.ruta_archivo_audio, c.id_album,
                   al.titulo_album, al.anio_lanzamiento,
                   al.portada_url AS album_portada_url,
                   ar.id_usuario_artista AS id_artista,
                   ar.nombre_artista AS artista_principal
            FROM playlist_cancion pc
            JOIN cancion c ON c.id_cancion = pc.id_cancion
            LEFT JOIN album al ON al.id_album = c.id_album
            LEFT JOIN (
                SELECT id_cancion,
                       MIN(id_usuario_artista) AS id_usuario_artista
                FROM cancion_artista
                GROUP BY id_cancion
            ) ca ON ca.id_cancion = c.id_cancion
            LEFT JOIN artista ar ON ar.id_usuario_artista = ca.id_usuario_artista
            WHERE pc.id_playlist = %s
            ORDER BY c.id_cancion
            """,
            (id_playlist,),
        )
        canciones = cursor.fetchall()
        canciones = _enriquecer_canciones(cursor, canciones, session.get("nombre_usuario"))

    for cancion in canciones:
        cancion["es_explicita"] = bool(cancion["es_explicita"])
        cancion["gradiente"] = _clase_gradiente(cancion["id_cancion"])
        dur = int(cancion["duracion_segundos"])
        cancion["duracion_formato"] = "{}:{:02d}".format(dur // 60, dur % 60)

    return render_template(
        "detalle_playlist.html",
        playlist=playlist,
        canciones=canciones,
        primera_cancion=_primera_cancion_reproducible(canciones),
        gradiente_playlist=_clase_gradiente(id_playlist),
    )


@app.get("/favoritos")
@login_required
def favoritos():
    """Pagina de canciones favoritas del oyente (tabla favorito)."""
    with get_db().cursor() as cursor:
        cursor.execute(
            """
            SELECT c.id_cancion, c.titulo_cancion, c.duracion_segundos,
                   c.es_explicita, c.ruta_archivo_audio, c.id_album,
                   al.titulo_album, al.anio_lanzamiento,
                   al.portada_url AS album_portada_url,
                   ar.id_usuario_artista AS id_artista,
                   ar.nombre_artista AS artista_principal
            FROM favorito f
            JOIN cancion c ON c.id_cancion = f.id_cancion
            LEFT JOIN album al ON al.id_album = c.id_album
            LEFT JOIN (
                SELECT id_cancion,
                       MIN(id_usuario_artista) AS id_usuario_artista
                FROM cancion_artista
                GROUP BY id_cancion
            ) ap ON ap.id_cancion = c.id_cancion
            LEFT JOIN artista ar
              ON ar.id_usuario_artista = ap.id_usuario_artista
            WHERE f.nombre_usuario = %s
            ORDER BY c.titulo_cancion
            """,
            (session.get("nombre_usuario"),),
        )
        canciones = cursor.fetchall()
        canciones = _enriquecer_canciones(
            cursor, canciones, session.get("nombre_usuario")
        )
    for cancion in canciones:
        cancion["es_explicita"] = bool(cancion["es_explicita"])
        cancion["gradiente"] = _clase_gradiente(cancion["id_cancion"])
        dur = int(cancion["duracion_segundos"])
        cancion["duracion_formato"] = "{}:{:02d}".format(dur // 60, dur % 60)
    primera = _primera_cancion_reproducible(canciones)
    return render_template(
        "favoritos.html", canciones=canciones, primera_cancion=primera
    )


@app.get("/admin")
@login_required
@admin_required
def admin():
    """Panel de actividad para administradores."""
    with get_db().cursor() as cursor:
        cursor.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM usuario WHERE activo = TRUE) AS usuarios_activos,
                (SELECT COUNT(*) FROM oyente) AS oyentes,
                (SELECT COUNT(*) FROM cancion) AS canciones,
                (SELECT COUNT(*) FROM historial_reproduccion) AS reproducciones,
                (SELECT COUNT(*) FROM historial_reproduccion
                  WHERE DATE(fecha_hora_reproduccion) = CURDATE()) AS reproducciones_hoy
            """
        )
        stats = cursor.fetchone()

        cursor.execute(
            """
            SELECT titulo_cancion, COUNT(*) AS reproducciones
            FROM vw_historial_analitica
            GROUP BY id_cancion, titulo_cancion
            ORDER BY reproducciones DESC
            LIMIT 5
            """
        )
        top_canciones = cursor.fetchall()

        cursor.execute(
            """
            SELECT nombre_usuario, COUNT(*) AS reproducciones
            FROM vw_historial_analitica
            WHERE fecha_hora_reproduccion >= NOW() - INTERVAL 7 DAY
            GROUP BY nombre_usuario
            ORDER BY reproducciones DESC
            LIMIT 10
            """
        )
        usuarios_activos_7d = cursor.fetchall()

        cursor.execute(
            """
            SELECT *
            FROM vw_historial_analitica
            ORDER BY fecha_hora_reproduccion DESC
            LIMIT 20
            """
        )
        actividad_reciente = cursor.fetchall()

        cursor.execute(
            """
            SELECT DATE(fecha_hora_reproduccion) AS dia, COUNT(*) AS total
            FROM historial_reproduccion
            WHERE fecha_hora_reproduccion >= CURDATE() - INTERVAL 6 DAY
            GROUP BY DATE(fecha_hora_reproduccion)
            ORDER BY dia
            """
        )
        reproducciones_por_dia = cursor.fetchall()

        cursor.execute(
            """
            SELECT u.id_usuario,
                   u.nombre AS nombre,
                   o.nombre_usuario AS nombre_usuario,
                   u.pais,
                   COUNT(r.id_cancion) AS reproducciones,
                   MAX(r.fecha_hora_reproduccion) AS ultima_reproduccion
            FROM usuario u
            JOIN oyente o ON o.id_usuario_oyente = u.id_usuario
            LEFT JOIN historial_reproduccion r ON r.nombre_usuario = o.nombre_usuario
            WHERE u.activo = TRUE
            GROUP BY u.id_usuario, u.nombre, o.nombre_usuario, u.pais
            ORDER BY reproducciones DESC
            LIMIT 20
            """
        )
        usuarios_mas_activos = cursor.fetchall()

    # Barras CSS simples: se calcula el maximo de cada bloque.
    max_top = max((fila["reproducciones"] for fila in top_canciones), default=0) or 1
    for fila in top_canciones:
        fila["porcentaje"] = round(fila["reproducciones"] * 100 / max_top, 1)

    max_usuarios = max(
        (fila["reproducciones"] for fila in usuarios_activos_7d), default=0
    ) or 1
    for fila in usuarios_activos_7d:
        fila["porcentaje"] = round(fila["reproducciones"] * 100 / max_usuarios, 1)

    # Rellenar los siete dias aunque no tengan reproducciones.
    conteo_por_dia = {fila["dia"]: fila["total"] for fila in reproducciones_por_dia}
    hoy = date.today()
    dias = []
    for desplazamiento in range(6, -1, -1):
        dia = hoy - timedelta(days=desplazamiento)
        dias.append(
            {
                "dia": dia,
                "etiqueta": dia.strftime("%d/%m"),
                "total": conteo_por_dia.get(dia, 0),
            }
        )
    max_dia = max((fila["total"] for fila in dias), default=0) or 1
    for fila in dias:
        fila["porcentaje"] = round(fila["total"] * 100 / max_dia, 1)

    return render_template(
        "admin.html",
        stats=stats,
        top_canciones=top_canciones,
        usuarios_activos_7d=usuarios_activos_7d,
        actividad_reciente=actividad_reciente,
        reproducciones_por_dia=dias,
        usuarios_mas_activos=usuarios_mas_activos,
        max_usuarios=max_usuarios,
    )


# ----------------------------------------------------------------------------
# API del reproductor.
# ----------------------------------------------------------------------------
@app.get("/api/canciones")
@api_login_required
def api_canciones():
    """Busca canciones por titulo, artista, album o genero.

    Parametros: `q` (texto libre, tambien busca por nombre de genero) y
    `genero` (id numerico o nombre de genero). Incluye generos, portada,
    promedio/total de calificaciones, `mi_puntaje` del oyente en sesion y
    `es_favorita` segun la tabla favorito.
    """
    consulta = (request.args.get("q") or "").strip()
    genero = (request.args.get("genero") or "").strip()

    condiciones = []
    parametros = []
    if consulta:
        patron = f"%{consulta}%"
        condiciones.append(
            """
            (c.titulo_cancion LIKE %s
             OR ap.nombre_artista LIKE %s
             OR al.titulo_album LIKE %s
             OR g.nombre_genero LIKE %s)
            """
        )
        parametros.extend([patron, patron, patron, patron])

    if genero:
        if genero.isdigit():
            condiciones.append(
                """
                c.id_genero = %s
                """
            )
            parametros.append(int(genero))
        else:
            condiciones.append(
                """
                g.nombre_genero LIKE %s
                """
            )
            parametros.append(f"%{genero}%")

    limite = 50 if (consulta or genero) else 20
    # clausula_where: solo fragmentos constantes con %s (sin datos de
    # usuario); todo valor de request va en `parametros`. Cero concatenacion
    # de entrada. El LIMIT tambien viaja parametrizado.
    clausula_where = f"WHERE {' AND '.join(condiciones)}" if condiciones else ""
    parametros = [*parametros, limite]

    with get_db().cursor() as cursor:
        cursor.execute(
            f"""
            SELECT c.id_cancion, c.titulo_cancion, c.duracion_segundos,
                   c.es_explicita, c.ruta_archivo_audio, c.id_album,
                   al.titulo_album, al.anio_lanzamiento,
                   ca.id_usuario_artista AS id_artista,
                   ap.nombre_artista AS artista_principal,
                   al.portada_url AS album_portada_url
            FROM cancion c
            JOIN genero g ON g.id_genero = c.id_genero
            LEFT JOIN album al ON al.id_album = c.id_album
            LEFT JOIN (
                SELECT id_cancion,
                       MIN(id_usuario_artista) AS id_usuario_artista
                FROM cancion_artista
                GROUP BY id_cancion
            ) ca ON ca.id_cancion = c.id_cancion
            LEFT JOIN artista ap ON ap.id_usuario_artista = ca.id_usuario_artista
            {clausula_where}
            ORDER BY c.titulo_cancion
            LIMIT %s
            """,
            parametros,
        )
        canciones = cursor.fetchall()
        canciones = _enriquecer_canciones(cursor, canciones, session.get("nombre_usuario"))

    for cancion in canciones:
        cancion["es_explicita"] = bool(cancion["es_explicita"])

    return jsonify(canciones)


@app.get("/api/generos")
@api_login_required
def api_generos():
    """Lista los generos con el conteo de canciones registradas."""
    with get_db().cursor() as cursor:
        cursor.execute(
            """
            SELECT g.id_genero, g.nombre_genero,
                   COUNT(c.id_cancion) AS total_canciones
            FROM genero g
            LEFT JOIN cancion c ON c.id_genero = g.id_genero
            GROUP BY g.id_genero, g.nombre_genero
            ORDER BY total_canciones DESC, g.nombre_genero
            """
        )
        generos = cursor.fetchall()

    for genero in generos:
        genero["total_canciones"] = int(genero["total_canciones"])

    return jsonify(generos)


@app.get("/api/inicio")
@api_login_required
def api_inicio():
    """Devuelve el contenido de la pagina de inicio del oyente."""
    # Constante interna (nombres de columna fijos, sin datos de usuario):
    # se interpola en los SELECT de abajo; ningun valor de request entra aqui.
    columnas_cancion = (
        "v.id_cancion, v.titulo_cancion, v.duracion_segundos, v.es_explicita, "
        "v.ruta_archivo_audio, v.id_album, v.titulo_album, v.anio_lanzamiento, "
        "v.artista_principal"
    )

    with get_db().cursor() as cursor:
        cursor.execute(
            f"""
            SELECT {columnas_cancion},
                   COUNT(r.id_cancion) AS reproducciones
            FROM vw_catalogo_canciones v
            LEFT JOIN historial_reproduccion r ON r.id_cancion = v.id_cancion
            GROUP BY {columnas_cancion}
            ORDER BY reproducciones DESC, v.titulo_cancion
            LIMIT 10
            """
        )
        top_canciones = cursor.fetchall()

        cursor.execute(
            """
            SELECT v.id_album,
                   v.titulo_album,
                   v.anio_lanzamiento,
                   v.portada_url,
                   v.nombre_artista AS nombre_artistico,
                   v.disquera,
                   (SELECT a.id_usuario_artista FROM album a
                     WHERE a.id_album = v.id_album) AS id_artista
            FROM vw_album_detalle v
            ORDER BY v.anio_lanzamiento DESC, v.titulo_album
            LIMIT 12
            """
        )
        albumes = cursor.fetchall()

        cursor.execute(
            """
            SELECT v.id_usuario_artista AS id_artista,
                   v.nombre_artista AS nombre_artistico,
                   v.biografia,
                   v.tipo_artista,
                   v.pais_origen,
                   a.foto_url,
                   a.jamendo_id,
                   EXISTS (
                       SELECT 1 FROM seguir s
                       WHERE s.id_usuario_artista = v.id_usuario_artista AND s.nombre_usuario = %s
                   ) AS lo_sigo,
                   (SELECT COUNT(*) FROM seguir s
                    WHERE s.id_usuario_artista = v.id_usuario_artista) AS total_seguidores
            FROM vw_artista_publico v
            JOIN artista a ON a.id_usuario_artista = v.id_usuario_artista
            ORDER BY v.nombre_artista
            LIMIT 12
            """,
            (session.get("nombre_usuario"),),
        )
        artistas = cursor.fetchall()

        cursor.execute(
            """
            SELECT g.id_genero, g.nombre_genero,
                   COUNT(c.id_cancion) AS total_canciones
            FROM genero g
            LEFT JOIN cancion c ON c.id_genero = g.id_genero
            GROUP BY g.id_genero, g.nombre_genero
            ORDER BY total_canciones DESC, g.nombre_genero
            LIMIT 30
            """
        )
        generos = cursor.fetchall()

        cursor.execute(
            f"""
            SELECT {columnas_cancion},
                   MAX(r.fecha_hora_reproduccion) AS ultima_reproduccion
            FROM vw_catalogo_canciones v
            JOIN historial_reproduccion r ON r.id_cancion = v.id_cancion
            WHERE r.nombre_usuario = %s
            GROUP BY {columnas_cancion}
            ORDER BY ultima_reproduccion DESC
            LIMIT 10
            """,
            (session.get("nombre_usuario"),),
        )
        recientes = cursor.fetchall()

        top_canciones = _enriquecer_canciones(
            cursor, top_canciones, session.get("nombre_usuario")
        )
        recientes = _enriquecer_canciones(cursor, recientes, session.get("nombre_usuario"))

    for cancion in top_canciones:
        cancion["es_explicita"] = bool(cancion["es_explicita"])
        cancion["reproducciones"] = int(cancion["reproducciones"])

    for cancion in recientes:
        cancion["es_explicita"] = bool(cancion["es_explicita"])
        ultima_reproduccion = cancion["ultima_reproduccion"]
        cancion["ultima_reproduccion"] = (
            ultima_reproduccion.isoformat() if ultima_reproduccion else None
        )

    for artista in artistas:
        artista["lo_sigo"] = bool(artista["lo_sigo"])
        artista["total_seguidores"] = int(artista["total_seguidores"])

    for genero in generos:
        genero["total_canciones"] = int(genero["total_canciones"])

    return jsonify(
        {
            "top_canciones": top_canciones,
            "albumes": albumes,
            "artistas": artistas,
            "recientes": recientes,
            "generos": generos,
        }
    )


@app.post("/api/reproduccion")
@api_login_required
def api_reproduccion():
    """Registra una reproduccion del oyente autenticado."""
    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        return jsonify({"error": "Se espera un cuerpo JSON."}), 400

    try:
        id_cancion = int(datos.get("id_cancion"))
        segundos_escuchados = int(datos.get("segundos_escuchados"))
    except (TypeError, ValueError):
        return (
            jsonify(
                {
                    "error": (
                        "id_cancion y segundos_escuchados deben ser enteros."
                    )
                }
            ),
            400,
        )

    # historial_reproduccion no almacena origen/dispositivo: solo se
    # registra oyente (nombre_usuario de sesion), cancion e instante.
    with get_db().cursor() as cursor:
        cursor.execute(
            "SELECT id_cancion, duracion_segundos FROM cancion WHERE id_cancion = %s",
            (id_cancion,),
        )
        cancion = cursor.fetchone()
        if cancion is None:
            return jsonify({"error": "La cancion no existe."}), 404

        # Clamp: nunca menos de 0, ni mas que la duracion real.
        segundos_escuchados = max(
            0, min(segundos_escuchados, int(cancion["duracion_segundos"]))
        )

        # El trigger trg_historial_bi valida segundos <= duracion: si
        # rechaza, el mensaje vuelve en JSON sin cerrar la aplicacion.
        try:
            cursor.execute(
                """
                INSERT INTO historial_reproduccion (
                    nombre_usuario,
                    id_cancion,
                    fecha_hora_reproduccion,
                    segundos_escuchados
                )
                VALUES (%s, %s, NOW(6), %s)
                ON DUPLICATE KEY UPDATE
                    segundos_escuchados = GREATEST(
                        segundos_escuchados,
                        VALUES(segundos_escuchados)
                    )
                """,
                (
                    session.get("nombre_usuario"),
                    id_cancion,
                    segundos_escuchados,
                ),
            )
        except pymysql.err.DatabaseError as exc:
            mensaje = exc.args[1] if len(exc.args) > 1 else str(exc)
            return jsonify({"error": mensaje}), 400

    return jsonify({"ok": True})
    return jsonify({"ok": True})


# ----------------------------------------------------------------------------
# Endpoints API de detalle.
# ----------------------------------------------------------------------------
@app.get("/api/album/<int:id_album>")
@api_login_required
def api_album_detalle(id_album: int):
    """Devuelve el detalle de un album con sus canciones."""
    with get_db().cursor() as cursor:
        cursor.execute(
            "SELECT * FROM vw_album_detalle WHERE id_album = %s",
            (id_album,),
        )
        album = cursor.fetchone()
        if album is None:
            return jsonify({"error": "Album no encontrado"}), 404

        cursor.execute(
            """
            SELECT id_cancion, titulo_cancion, duracion_segundos, es_explicita,
                   ruta_archivo_audio, id_album, titulo_album, anio_lanzamiento,
                   artista_principal
            FROM vw_catalogo_canciones
            WHERE id_album = %s
            ORDER BY id_cancion
            """,
            (id_album,),
        )
        canciones = cursor.fetchall()
        canciones = _enriquecer_canciones(cursor, canciones, session.get("nombre_usuario"))

        cursor.execute(
            "SELECT id_usuario_artista FROM album WHERE id_album = %s", (id_album,)
        )
        fila_artista = cursor.fetchone()
        if fila_artista is not None:
            album["id_artista"] = fila_artista["id_usuario_artista"]

    total_segundos = sum(int(c["duracion_segundos"] or 0) for c in canciones)
    album["total_canciones"] = len(canciones)
    album["duracion_total_segundos"] = total_segundos
    album["duracion_total_formato"] = _formato_duracion_total(total_segundos)

    for cancion in canciones:
        cancion["es_explicita"] = bool(cancion["es_explicita"])

    return jsonify(
        {
            "album": album,
            "canciones": canciones,
            "imagen": _clase_gradiente(id_album),
        }
    )


@app.get("/api/artista/<int:id_artista>")
@api_login_required
def api_artista_detalle(id_artista: int):
    """Devuelve el detalle de un artista con sus canciones principales."""
    with get_db().cursor() as cursor:
        cursor.execute(
            """
            SELECT v.id_usuario_artista AS id_artista, v.nombre_artista AS nombre_artistico, v.biografia,
                   v.tipo_artista, v.pais_origen,
                   a.foto_url, a.jamendo_id, a.id_usuario_disquera AS id_disquera,
                   EXISTS (
                       SELECT 1 FROM seguir s
                       WHERE s.id_usuario_artista = v.id_usuario_artista AND s.nombre_usuario = %s
                   ) AS lo_sigo,
                   (SELECT COUNT(*) FROM seguir s
                    WHERE s.id_usuario_artista = v.id_usuario_artista) AS total_seguidores
            FROM vw_artista_publico v
            JOIN artista a ON a.id_usuario_artista = v.id_usuario_artista
            WHERE v.id_usuario_artista = %s
            """,
            (session.get("nombre_usuario"), id_artista),
        )
        artista = cursor.fetchone()
        if artista is None:
            return jsonify({"error": "Artista no encontrado"}), 404
        artista["lo_sigo"] = bool(artista["lo_sigo"])
        artista["total_seguidores"] = int(artista["total_seguidores"])

        cursor.execute(
            """
            SELECT c.id_cancion, c.titulo_cancion, c.duracion_segundos,
                   c.es_explicita, c.ruta_archivo_audio, c.id_album,
                   al.titulo_album, al.anio_lanzamiento,
                   al.portada_url AS album_portada_url,
                   ar.id_usuario_artista AS id_artista,
                   ar.nombre_artista AS artista_principal,
                   (SELECT COUNT(*) FROM historial_reproduccion r
                     WHERE r.id_cancion = c.id_cancion) AS total_reproducciones
            FROM cancion c
            JOIN (
                SELECT id_cancion,
                       MIN(id_usuario_artista) AS id_usuario_artista
                FROM cancion_artista
                GROUP BY id_cancion
            ) ca ON ca.id_cancion = c.id_cancion
            JOIN artista ar ON ar.id_usuario_artista = ca.id_usuario_artista
            LEFT JOIN album al ON al.id_album = c.id_album
            WHERE ca.id_usuario_artista = %s
            ORDER BY c.id_cancion
            """,
            (id_artista,),
        )
        canciones = cursor.fetchall()
        canciones = _enriquecer_canciones(cursor, canciones, session.get("nombre_usuario"))

        cursor.execute(
            """
            SELECT id_album, titulo_album, anio_lanzamiento, portada_url
            FROM album
            WHERE id_usuario_artista = %s
            ORDER BY anio_lanzamiento DESC, titulo_album
            """,
            (id_artista,),
        )
        albumes = cursor.fetchall()

    artista["total_canciones"] = len(canciones)
    artista["total_albumes"] = len(albumes)

    for cancion in canciones:
        cancion["es_explicita"] = bool(cancion["es_explicita"])
        cancion["total_reproducciones"] = int(
            cancion.get("total_reproducciones") or 0
        )

    return jsonify(
        {
            "artista": artista,
            "canciones": canciones,
            "albumes": albumes,
            "imagen": _clase_gradiente(id_artista),
        }
    )


@app.get("/api/usuario/<int:id_usuario>")
@api_login_required
def api_usuario_detalle(id_usuario: int):
    """Devuelve el detalle de un usuario con reproducciones recientes."""
    with get_db().cursor() as cursor:
        cursor.execute(
            "SELECT * FROM vw_usuario_publico WHERE id_usuario = %s",
            (id_usuario,),
        )
        usuario = cursor.fetchone()
        if usuario is None:
            return jsonify({"error": "Usuario no encontrado"}), 404

        cursor.execute(
            """
            SELECT id_cancion, titulo_cancion, fecha_hora_reproduccion,
                   segundos_escuchados
            FROM vw_historial_analitica
            WHERE nombre_usuario = (SELECT nombre_usuario FROM oyente WHERE id_usuario_oyente = %s)
            ORDER BY fecha_hora_reproduccion DESC
            LIMIT 50
            """,
            (id_usuario,),
        )
        reproducciones = cursor.fetchall()

    for rep in reproducciones:
        if rep["fecha_hora_reproduccion"] is not None:
            rep["fecha_hora_reproduccion"] = rep[
                "fecha_hora_reproduccion"
            ].isoformat()

    return jsonify({"usuario": usuario, "reproducciones": reproducciones})


@app.get("/api/playlist/<int:id_playlist>")
@api_login_required
def api_playlist_detalle(id_playlist: int):
    """Devuelve el detalle de una playlist con sus canciones."""
    with get_db().cursor() as cursor:
        cursor.execute(
            """
            SELECT p.id_playlist, p.nombre_playlist,
                   p.fecha_creacion, p.es_publica,
                   o.nombre_usuario AS creador,
                   (SELECT COUNT(*) FROM playlist_cancion pc2
                    WHERE pc2.id_playlist = p.id_playlist) AS num_canciones
            FROM playlist p
            JOIN oyente o ON o.nombre_usuario = p.nombre_usuario
            WHERE p.id_playlist = %s
              AND (p.es_publica = TRUE OR p.nombre_usuario = %s)
            """,
            (id_playlist, session.get("nombre_usuario")),
        )
        playlist = cursor.fetchone()
        if playlist is None:
            return jsonify({"error": "Playlist no encontrada"}), 404

        cursor.execute(
            """
            SELECT c.id_cancion, c.titulo_cancion, c.duracion_segundos,
                   c.es_explicita, c.ruta_archivo_audio, c.id_album,
                   al.titulo_album, al.anio_lanzamiento,
                   al.portada_url AS album_portada_url,
                   ar.id_usuario_artista AS id_artista,
                   ar.nombre_artista AS artista_principal
            FROM playlist_cancion pc
            JOIN cancion c ON c.id_cancion = pc.id_cancion
            LEFT JOIN album al ON al.id_album = c.id_album
            LEFT JOIN (
                SELECT id_cancion,
                       MIN(id_usuario_artista) AS id_usuario_artista
                FROM cancion_artista
                GROUP BY id_cancion
            ) ca ON ca.id_cancion = c.id_cancion
            LEFT JOIN artista ar ON ar.id_usuario_artista = ca.id_usuario_artista
            WHERE pc.id_playlist = %s
            ORDER BY c.id_cancion
            """,
            (id_playlist,),
        )
        canciones = cursor.fetchall()
        canciones = _enriquecer_canciones(cursor, canciones, session.get("nombre_usuario"))

    for cancion in canciones:
        cancion["es_explicita"] = bool(cancion["es_explicita"])

    return jsonify(
        {
            "playlist": playlist,
            "canciones": canciones,
        }
    )


# ----------------------------------------------------------------------------
# Interaccion social: calificaciones, favoritos y seguir artistas.
# ----------------------------------------------------------------------------
@app.post("/api/canciones/<int:id_cancion>/calificacion")
@api_login_required
def api_calificar_cancion(id_cancion: int):
    """Califica una cancion (1..5). Exige una reproduccion previa del oyente.

    Upsert sobre calificacion; el trigger trg_calificacion_auditoria_update
    audita los cambios de puntaje en auditoria_calificacion.
    """
    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        return jsonify({"error": "Se espera un cuerpo JSON."}), 400

    puntaje_crudo = datos.get("puntaje", datos.get("calificacion"))
    if isinstance(puntaje_crudo, bool):
        return jsonify({"error": "El puntaje debe ser un entero entre 1 y 5."}), 400
    try:
        puntaje = int(puntaje_crudo)
    except (TypeError, ValueError):
        return jsonify({"error": "El puntaje debe ser un entero entre 1 y 5."}), 400
    if isinstance(puntaje_crudo, float) and not puntaje_crudo.is_integer():
        return jsonify({"error": "El puntaje debe ser un entero entre 1 y 5."}), 400
    if puntaje < 1 or puntaje > 5:
        return jsonify({"error": "El puntaje debe estar entre 1 y 5."}), 400

    with get_db().cursor() as cursor:
        cursor.execute(
            "SELECT id_cancion FROM cancion WHERE id_cancion = %s",
            (id_cancion,),
        )
        if cursor.fetchone() is None:
            return jsonify({"error": "La cancion no existe."}), 404

        cursor.execute(
            """
            SELECT 1 AS hay_reproduccion FROM historial_reproduccion
            WHERE nombre_usuario = %s AND id_cancion = %s
            LIMIT 1
            """,
            (session.get("nombre_usuario"), id_cancion),
        )
        if cursor.fetchone() is None:
            return (
                jsonify(
                    {
                        "error": (
                            "Debes reproducir la cancion al menos una vez "
                            "antes de calificarla."
                        )
                    }
                ),
                403,
            )

        # Esquema final: UNA columna calificacion en la tabla.
        # El trigger trg_calificacion_bi/bu exige historial previo: si
        # rechaza, el mensaje vuelve en JSON sin cerrar la aplicacion
        # (social.js lo muestra junto a la cancion).
        try:
            cursor.execute(
                """
                INSERT INTO calificacion (
                    nombre_usuario, id_cancion, calificacion, fecha_calificacion
                ) VALUES (%s, %s, %s, CURDATE())
                ON DUPLICATE KEY UPDATE
                    calificacion = VALUES(calificacion),
                    fecha_calificacion = VALUES(fecha_calificacion)
                """,
                (session.get("nombre_usuario"), id_cancion, puntaje),
            )
        except pymysql.err.DatabaseError as exc:
            mensaje = exc.args[1] if len(exc.args) > 1 else str(exc)
            return jsonify({"error": mensaje}), 400

    return jsonify({"ok": True, "puntaje": puntaje, "calificacion": puntaje})


@app.post("/api/canciones/<int:id_cancion>/favorito")
@api_login_required
def api_favorito_cancion(id_cancion: int):
    """Alterna "Me gusta" en la tabla favorito del oyente en sesion."""
    with get_db().cursor() as cursor:
        cursor.execute(
            "SELECT id_cancion FROM cancion WHERE id_cancion = %s",
            (id_cancion,),
        )
        if cursor.fetchone() is None:
            return jsonify({"error": "La cancion no existe."}), 404

        cursor.execute(
            """
            SELECT 1 AS ya_esta FROM favorito
            WHERE nombre_usuario = %s AND id_cancion = %s
            """,
            (session.get("nombre_usuario"), id_cancion),
        )
        if cursor.fetchone() is not None:
            cursor.execute(
                """
                DELETE FROM favorito
                WHERE nombre_usuario = %s AND id_cancion = %s
                """,
                (session.get("nombre_usuario"), id_cancion),
            )
            es_favorito = False
        else:
            cursor.execute(
                """
                INSERT INTO favorito (nombre_usuario, id_cancion)
                VALUES (%s, %s)
                """,
                (session.get("nombre_usuario"), id_cancion),
            )
            es_favorito = True

    return jsonify({"ok": True, "es_favorito": es_favorito, "es_favorita": es_favorito})


@app.post("/api/artistas/<int:id_artista>/seguir")
@api_login_required
def api_seguir(id_artista: int):
    """Alterna seguir/dejar de seguir a un artista (tabla seguir)."""
    with get_db().cursor() as cursor:
        cursor.execute(
            "SELECT id_usuario_artista FROM artista WHERE id_usuario_artista = %s",
            (id_artista,),
        )
        if cursor.fetchone() is None:
            return jsonify({"error": "El artista no existe."}), 404

        cursor.execute(
            """
            SELECT 1 AS ya_lo_sigue FROM seguir
            WHERE nombre_usuario = %s AND id_usuario_artista = %s
            """,
            (session.get("nombre_usuario"), id_artista),
        )
        if cursor.fetchone() is not None:
            cursor.execute(
                """
                DELETE FROM seguir
                WHERE nombre_usuario = %s AND id_usuario_artista = %s
                """,
                (session.get("nombre_usuario"), id_artista),
            )
            lo_sigo = False
        else:
            cursor.execute(
                """
                INSERT INTO seguir (nombre_usuario, id_usuario_artista)
                VALUES (%s, %s)
                """,
                (session.get("nombre_usuario"), id_artista),
            )
            lo_sigo = True

    return jsonify({"ok": True, "lo_sigo": lo_sigo})


# ----------------------------------------------------------------------------
# Programacion almacenada desde la interfaz (bonificacion, Seccion 8).
# ----------------------------------------------------------------------------
@app.get("/api/recomendacion")
@api_login_required
def api_recomendacion():
    """Recomendacion del oyente via fn_recomendar_cancion (RF-07/RN-11).

    Devuelve {"recomendacion": <cancion enriquecida>} o
    {"recomendacion": null, "mensaje": ...} sin historial previo.
    """
    with get_db().cursor() as cursor:
        cursor.execute(
            "SELECT fn_recomendar_cancion(%s) AS id_recomendada",
            (session.get("nombre_usuario"),),
        )
        fila = cursor.fetchone()
        id_recomendada = fila["id_recomendada"] if fila else None
        if id_recomendada is None:
            return jsonify(
                {
                    "recomendacion": None,
                    "mensaje": (
                        "Reproduce una cancion primero y te recomendamos "
                        "otra del mismo genero."
                    ),
                }
            )
        cursor.execute(
            """
            SELECT c.id_cancion, c.titulo_cancion, c.duracion_segundos,
                   c.es_explicita, c.ruta_archivo_audio, c.id_album,
                   al.titulo_album, al.anio_lanzamiento,
                   ca.id_usuario_artista AS id_artista,
                   ap.nombre_artista AS artista_principal,
                   al.portada_url AS album_portada_url
            FROM cancion c
            JOIN genero g ON g.id_genero = c.id_genero
            LEFT JOIN album al ON al.id_album = c.id_album
            LEFT JOIN (
                SELECT id_cancion,
                       MIN(id_usuario_artista) AS id_usuario_artista
                FROM cancion_artista
                GROUP BY id_cancion
            ) ca ON ca.id_cancion = c.id_cancion
            LEFT JOIN artista ap ON ap.id_usuario_artista = ca.id_usuario_artista
            WHERE c.id_cancion = %s
            """,
            (id_recomendada,),
        )
        cancion = cursor.fetchone()
        if cancion is None:
            return jsonify(
                {"recomendacion": None, "mensaje": "Sin recomendacion disponible."}
            )
        canciones = _enriquecer_canciones(cursor, [cancion], session.get("nombre_usuario"))
    cancion["es_explicita"] = bool(cancion["es_explicita"])
    return jsonify({"recomendacion": canciones[0]})


@app.post("/api/registro-oyente")
def api_registro_oyente():
    """Alta de oyente via SP sp_registrar_oyente (RF-01/RN-01).

    JSON: {correo, nombre, contrasena, pais, nombre_usuario, sexo?,
    fecha_nacimiento?}. `nombre` va a usuario.nombre y `nombre_usuario`
    a oyente.nombre_usuario; si falta uno, el otro hace de respaldo mutuo.
    La contrasena se hashea aqui y el SP inserta usuario+oyente
    atomicamente; un duplicado vuelve en JSON (409) sin cerrar la app.
    """
    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        return jsonify({"error": "Se espera un cuerpo JSON."}), 400
    correo = (datos.get("correo") or "").strip()
    contrasena = datos.get("contrasena") or ""
    pais = (datos.get("pais") or "").strip()
    sexo = (datos.get("sexo") or "No especificado").strip() or "No especificado"
    nacimiento = datos.get("fecha_nacimiento") or None
    nombre_in = (datos.get("nombre") or "").strip()
    oyente_in = (datos.get("nombre_usuario") or "").strip()
    nombre_usuario = nombre_in or oyente_in
    nombre_oyente = oyente_in or nombre_in
    if not correo or not nombre_usuario or not contrasena or not pais or not nombre_oyente:
        return (
            jsonify(
                {
                    "error": (
                        "correo, nombre, contrasena, pais y "
                        "nombre_usuario son obligatorios."
                    )
                }
            ),
            400,
        )
    contrasena_hash = generate_password_hash(contrasena)
    with get_db().cursor() as cursor:
        try:
            cursor.execute(
                "CALL sp_registrar_oyente(%s, %s, %s, %s, %s, %s, %s)",
                (
                    correo,
                    nombre_usuario,
                    contrasena_hash,
                    pais,
                    nombre_oyente,
                    sexo,
                    nacimiento,
                ),
            )
            cursor.fetchall()
        except pymysql.err.DatabaseError as exc:
            mensaje = exc.args[1] if len(exc.args) > 1 else str(exc)
            codigo = exc.args[0] if exc.args else 400
            estado = 409 if codigo == 1062 else 400
            return jsonify({"error": mensaje}), estado
        cursor.execute(
            "SELECT id_usuario FROM usuario WHERE correo = %s", (correo,)
        )
        fila = cursor.fetchone()
    return jsonify({"ok": True, "id_usuario": fila["id_usuario"] if fila else None})


# ----------------------------------------------------------------------------
# Manejo de errores.
# ----------------------------------------------------------------------------
@app.errorhandler(pymysql.err.IntegrityError)
def manejar_error_integridad(error):
    """Restricciones/triggers violados: mensaje en JSON o pagina, sin caer."""
    mensaje = error.args[1] if len(error.args) > 1 else str(error)
    app.logger.warning("Restriccion violada: %s", mensaje)
    if request.path.startswith("/api/"):
        return jsonify({"error": mensaje}), 400
    return (
        render_template("error.html", codigo=400, mensaje=mensaje),
        400,
    )


@app.errorhandler(pymysql.err.OperationalError)
def manejar_error_operacional(error):
    """Muestra un mensaje amigable cuando MySQL no responde."""
    app.logger.error("Error de conexion con MySQL: %s", error)
    if request.path.startswith("/api/"):
        return (
            jsonify({"error": "No se pudo conectar con la base de datos."}),
            503,
        )
    return (
        render_template(
            "error.html",
            codigo=503,
            mensaje=(
                "No se pudo conectar con la base de datos. "
                "Intente nuevamente en unos segundos."
            ),
        ),
        503,
    )


# La comprobacion de esquema se ejecuta al arrancar la aplicacion.
_verificar_esquema_web()


if __name__ == "__main__":
    puerto = int(os.getenv("FLASK_PORT", "5000"))
    app.run(host="127.0.0.1", port=puerto)
