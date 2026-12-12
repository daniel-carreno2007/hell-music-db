"""
Hell Music - reproductor web minimalista.

Dos perfiles:
  * OYENTE: iniciar sesion, buscar canciones, reproducir audio y registrar
    reproducciones.
  * ADMIN: panel con estadisticas de actividad de los usuarios.

Solo usa Flask + Jinja, JavaScript sin frameworks, audio HTML5 y MySQL.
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
from werkzeug.security import check_password_hash

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_NAME = os.getenv("DB_NAME", "hell_music")

ORIGENES_VALIDOS = {
    "PLAYLIST", "RECOMENDACION", "BUSQUEDA", "ALBUM", "OTRO", "ARTISTA", "USUARIO"
}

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
    """Comprueba al arrancar que la migracion sql/07_web.sql este aplicada."""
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
                     OR (TABLE_NAME = 'calificacion' AND COLUMN_NAME = 'puntaje')
                     OR (TABLE_NAME = 'playlist' AND COLUMN_NAME = 'es_favoritos')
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
            "Falta la columna usuario.es_admin. Ejecute la migracion "
            "'sql/07_web.sql' antes de iniciar la aplicacion."
        )

    esperadas_hibridas = {
        ("artista", "foto_url"),
        ("cancion", "jamendo_id"),
        ("calificacion", "puntaje"),
        ("playlist", "es_favoritos"),
    }
    if columnas_hibridas != esperadas_hibridas:
        raise RuntimeError(
            "Falta aplicar la migracion hibrida 'sql/09_hybrid_jamendo.sql' "
            "antes de iniciar la aplicacion."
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
def _enriquecer_canciones(cursor, canciones, id_oyente=None):
    """Agrega generos, portada, calificaciones y favorito a una lista.

    Campos agregados por cancion: `generos` (lista), `genero_principal`,
    `genero` (alias), `portada_url` (propia o del album), `album_portada_url`,
    `licencia_url`, `jamendo_id`, `puntaje_promedio`, `total_calificaciones`,
    `mi_puntaje`, `es_favorita`/`es_favorito`, `tiene_reproduccion` e
    `id_artista` (artista principal, para enlazar a `/artista/<id>`).
    """
    if not canciones:
        return canciones

    ids = [cancion["id_cancion"] for cancion in canciones]
    marcadores = ", ".join(["%s"] * len(ids))

    cursor.execute(
        f"""
        SELECT cg.id_cancion, g.id_genero, g.nombre_genero
        FROM cancion_genero cg
        JOIN genero g ON g.id_genero = cg.id_genero
        WHERE cg.id_cancion IN ({marcadores})
        ORDER BY cg.id_cancion, cg.id_genero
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

    cursor.execute(
        f"""
        SELECT ca.id_cancion, ca.id_artista
        FROM cancion_artista ca
        WHERE ca.rol = 'PRINCIPAL' AND ca.id_cancion IN ({marcadores})
        """,
        ids,
    )
    artistas_principales = {
        fila["id_cancion"]: fila["id_artista"] for fila in cursor.fetchall()
    }

    cursor.execute(
        f"""
        SELECT id_cancion, AVG(puntaje) AS puntaje_promedio,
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
    if id_oyente is not None:
        cursor.execute(
            f"""
            SELECT id_cancion, puntaje FROM calificacion
            WHERE id_oyente = %s AND id_cancion IN ({marcadores})
            """,
            [id_oyente] + ids,
        )
        mi_puntaje = {
            fila["id_cancion"]: int(fila["puntaje"]) for fila in cursor.fetchall()
        }

        cursor.execute(
            f"""
            SELECT pc.id_cancion
            FROM playlist_cancion pc
            JOIN playlist p ON p.id_playlist = pc.id_playlist
            WHERE p.id_oyente = %s AND p.es_favoritos = TRUE
              AND pc.id_cancion IN ({marcadores})
            """,
            [id_oyente] + ids,
        )
        favoritas = {fila["id_cancion"] for fila in cursor.fetchall()}

        cursor.execute(
            f"""
            SELECT DISTINCT id_cancion FROM reproduccion
            WHERE id_oyente = %s AND id_cancion IN ({marcadores})
            """,
            [id_oyente] + ids,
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


def _obtener_playlist_favoritos(cursor, id_oyente):
    """Devuelve (get-or-create) la playlist del sistema 'Me gusta' del oyente."""
    cursor.execute(
        """
        SELECT id_playlist FROM playlist
        WHERE id_oyente = %s AND es_favoritos = TRUE
        ORDER BY id_playlist
        LIMIT 1
        """,
        (id_oyente,),
    )
    fila = cursor.fetchone()
    if fila is not None:
        return fila["id_playlist"]

    # Una playlist manual llamada "Me gusta" se promueve a favoritos.
    cursor.execute(
        """
        SELECT id_playlist FROM playlist
        WHERE id_oyente = %s AND nombre_playlist = 'Me gusta'
        LIMIT 1
        """,
        (id_oyente,),
    )
    fila = cursor.fetchone()
    if fila is not None:
        cursor.execute(
            "UPDATE playlist SET es_favoritos = TRUE, es_publica = FALSE "
            "WHERE id_playlist = %s",
            (fila["id_playlist"],),
        )
        return fila["id_playlist"]

    cursor.execute("SELECT COALESCE(MAX(id_playlist), 0) + 1 AS siguiente FROM playlist")
    nuevo_id = cursor.fetchone()["siguiente"]
    cursor.execute(
        """
        INSERT INTO playlist (
            id_playlist, id_oyente, nombre_playlist, tematica,
            fecha_creacion, es_publica, es_favoritos
        ) VALUES (%s, %s, 'Me gusta', NULL, CURDATE(), FALSE, TRUE)
        """,
        (nuevo_id, id_oyente),
    )
    return nuevo_id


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
                       u.nombre_usuario,
                       u.contrasena_hash,
                       u.tipo_usuario,
                       u.activo,
                       u.es_admin,
                       o.apodo_publico
                FROM usuario u
                LEFT JOIN oyente o ON o.id_usuario = u.id_usuario
                WHERE u.correo = %s
                """,
                (correo,),
            )
            usuario = cursor.fetchone()

        credenciales_ok = (
            usuario is not None
            and check_password_hash(usuario["contrasena_hash"], contrasena)
            and usuario["tipo_usuario"] == "OYENTE"
            and bool(usuario["activo"])
        )

        if not credenciales_ok:
            flash("Correo o contrasena incorrectos, o usuario inactivo.", "error")
            return render_template("login.html")

        session.clear()
        session["user_id"] = usuario["id_usuario"]
        session["user_name"] = usuario["apodo_publico"] or usuario["nombre_usuario"]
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
        canciones = _enriquecer_canciones(cursor, canciones, session["user_id"])

        # La vista no expone el artista del album: se lee de la tabla.
        cursor.execute(
            "SELECT id_artista FROM album WHERE id_album = %s", (id_album,)
        )
        fila_artista = cursor.fetchone()
        if fila_artista is not None:
            album["id_artista"] = fila_artista["id_artista"]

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
            SELECT v.id_usuario, v.nombre_artistico, v.biografia,
                   v.tipo_artista, v.pais_origen,
                   a.foto_url, a.jamendo_id, a.id_disquera,
                   EXISTS (
                       SELECT 1 FROM seguir_artista s
                       WHERE s.id_artista = v.id_usuario AND s.id_oyente = %s
                   ) AS lo_sigo,
                   (SELECT COUNT(*) FROM seguir_artista s
                    WHERE s.id_artista = v.id_usuario) AS total_seguidores
            FROM vw_artista_publico v
            JOIN artista a ON a.id_usuario = v.id_usuario
            WHERE v.id_usuario = %s
            """,
            (session["user_id"], id_artista),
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
                   ar.id_usuario AS id_artista,
                   ar.nombre_artistico AS artista_principal,
                   (SELECT COUNT(*) FROM reproduccion r
                     WHERE r.id_cancion = c.id_cancion) AS total_reproducciones
            FROM cancion c
            JOIN cancion_artista ca
              ON ca.id_cancion = c.id_cancion AND ca.rol = 'PRINCIPAL'
            JOIN artista ar ON ar.id_usuario = ca.id_artista
            LEFT JOIN album al ON al.id_album = c.id_album
            WHERE ca.id_artista = %s
            ORDER BY c.id_cancion
            """,
            (id_artista,),
        )
        canciones = cursor.fetchall()
        canciones = _enriquecer_canciones(cursor, canciones, session["user_id"])

        cursor.execute(
            """
            SELECT id_album, titulo_album, anio_lanzamiento, portada_url
            FROM album
            WHERE id_artista = %s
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
                   segundos_escuchados, origen
            FROM vw_reproduccion_analitica
            WHERE id_oyente = %s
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
        # privada "Me gusta" aunque es_publica = FALSE.
        cursor.execute(
            """
            SELECT p.id_playlist, p.nombre_playlist, p.tematica,
                   p.fecha_creacion, p.es_publica, p.es_favoritos,
                   o.apodo_publico AS creador,
                   (SELECT COUNT(*) FROM playlist_cancion pc2
                    WHERE pc2.id_playlist = p.id_playlist) AS num_canciones,
                   (SELECT COUNT(*) FROM playlist_seguidor ps
                    WHERE ps.id_playlist = p.id_playlist) AS num_seguidores
            FROM playlist p
            JOIN oyente o ON o.id_usuario = p.id_oyente
            WHERE p.id_playlist = %s
              AND (p.es_publica = TRUE OR p.id_oyente = %s)
            """,
            (id_playlist, session["user_id"]),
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
                   ar.id_usuario AS id_artista,
                   ar.nombre_artistico AS artista_principal,
                   pc.orden
            FROM playlist_cancion pc
            JOIN cancion c ON c.id_cancion = pc.id_cancion
            LEFT JOIN album al ON al.id_album = c.id_album
            LEFT JOIN cancion_artista ca
              ON ca.id_cancion = c.id_cancion AND ca.rol = 'PRINCIPAL'
            LEFT JOIN artista ar ON ar.id_usuario = ca.id_artista
            WHERE pc.id_playlist = %s
            ORDER BY pc.orden
            """,
            (id_playlist,),
        )
        canciones = cursor.fetchall()
        canciones = _enriquecer_canciones(cursor, canciones, session["user_id"])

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
    """Redirige a la playlist del sistema 'Me gusta' del oyente."""
    with get_db().cursor() as cursor:
        id_playlist = _obtener_playlist_favoritos(cursor, session["user_id"])
    return redirect(url_for("detalle_playlist", id_playlist=id_playlist))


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
                (SELECT COUNT(*) FROM usuario
                  WHERE tipo_usuario = 'OYENTE' AND activo = TRUE) AS oyentes,
                (SELECT COUNT(*) FROM cancion) AS canciones,
                (SELECT COUNT(*) FROM reproduccion) AS reproducciones,
                (SELECT COUNT(*) FROM reproduccion
                  WHERE DATE(fecha_hora_reproduccion) = CURDATE()) AS reproducciones_hoy
            """
        )
        stats = cursor.fetchone()

        cursor.execute(
            """
            SELECT titulo_cancion, COUNT(*) AS reproducciones
            FROM vw_reproduccion_analitica
            GROUP BY id_cancion, titulo_cancion
            ORDER BY reproducciones DESC
            LIMIT 5
            """
        )
        top_canciones = cursor.fetchall()

        cursor.execute(
            """
            SELECT apodo_publico, COUNT(*) AS reproducciones
            FROM vw_reproduccion_analitica
            WHERE fecha_hora_reproduccion >= NOW() - INTERVAL 7 DAY
            GROUP BY id_oyente, apodo_publico
            ORDER BY reproducciones DESC
            LIMIT 10
            """
        )
        usuarios_activos_7d = cursor.fetchall()

        cursor.execute(
            """
            SELECT *
            FROM vw_reproduccion_analitica
            ORDER BY fecha_hora_reproduccion DESC
            LIMIT 20
            """
        )
        actividad_reciente = cursor.fetchall()

        cursor.execute(
            """
            SELECT DATE(fecha_hora_reproduccion) AS dia, COUNT(*) AS total
            FROM reproduccion
            WHERE fecha_hora_reproduccion >= CURDATE() - INTERVAL 6 DAY
            GROUP BY DATE(fecha_hora_reproduccion)
            ORDER BY dia
            """
        )
        reproducciones_por_dia = cursor.fetchall()

        cursor.execute(
            """
            SELECT u.id_usuario,
                   u.nombre_usuario,
                   o.apodo_publico,
                   u.pais,
                   COUNT(r.id_cancion) AS reproducciones,
                   MAX(r.fecha_hora_reproduccion) AS ultima_reproduccion
            FROM usuario u
            JOIN oyente o ON o.id_usuario = u.id_usuario
            LEFT JOIN reproduccion r ON r.id_oyente = u.id_usuario
            WHERE u.activo = TRUE
            GROUP BY u.id_usuario, u.nombre_usuario, o.apodo_publico, u.pais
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
    `es_favorita` segun su playlist del sistema.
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
             OR ap.nombre_artistico LIKE %s
             OR al.titulo_album LIKE %s
             OR EXISTS (
                    SELECT 1 FROM cancion_genero cg
                    JOIN genero g ON g.id_genero = cg.id_genero
                    WHERE cg.id_cancion = c.id_cancion
                      AND g.nombre_genero LIKE %s))
            """
        )
        parametros.extend([patron, patron, patron, patron])

    if genero:
        if genero.isdigit():
            condiciones.append(
                """
                EXISTS (
                    SELECT 1 FROM cancion_genero cg
                    WHERE cg.id_cancion = c.id_cancion AND cg.id_genero = %s)
                """
            )
            parametros.append(int(genero))
        else:
            condiciones.append(
                """
                EXISTS (
                    SELECT 1 FROM cancion_genero cg
                    JOIN genero g ON g.id_genero = cg.id_genero
                    WHERE cg.id_cancion = c.id_cancion
                      AND g.nombre_genero LIKE %s)
                """
            )
            parametros.append(f"%{genero}%")

    limite = 50 if (consulta or genero) else 20
    clausula_where = f"WHERE {' AND '.join(condiciones)}" if condiciones else ""

    with get_db().cursor() as cursor:
        cursor.execute(
            f"""
            SELECT c.id_cancion, c.titulo_cancion, c.duracion_segundos,
                   c.es_explicita, c.ruta_archivo_audio, c.id_album,
                   al.titulo_album, al.anio_lanzamiento,
                   ca.id_artista AS id_artista,
                   ap.nombre_artistico AS artista_principal,
                   al.portada_url AS album_portada_url
            FROM cancion c
            LEFT JOIN album al ON al.id_album = c.id_album
            LEFT JOIN cancion_artista ca
              ON ca.id_cancion = c.id_cancion AND ca.rol = 'PRINCIPAL'
            LEFT JOIN artista ap ON ap.id_usuario = ca.id_artista
            {clausula_where}
            ORDER BY c.titulo_cancion
            LIMIT {limite}
            """,
            parametros,
        )
        canciones = cursor.fetchall()
        canciones = _enriquecer_canciones(cursor, canciones, session["user_id"])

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
                   COUNT(cg.id_cancion) AS total_canciones
            FROM genero g
            LEFT JOIN cancion_genero cg ON cg.id_genero = g.id_genero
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
            LEFT JOIN reproduccion r ON r.id_cancion = v.id_cancion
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
                   v.tipo_produccion,
                   v.portada_url,
                   v.nombre_artistico,
                   v.disquera,
                   (SELECT a.id_artista FROM album a
                     WHERE a.id_album = v.id_album) AS id_artista
            FROM vw_album_detalle v
            ORDER BY v.anio_lanzamiento DESC, v.titulo_album
            LIMIT 12
            """
        )
        albumes = cursor.fetchall()

        cursor.execute(
            """
            SELECT v.id_usuario,
                   v.nombre_artistico,
                   v.biografia,
                   v.tipo_artista,
                   v.pais_origen,
                   a.foto_url,
                   a.jamendo_id,
                   EXISTS (
                       SELECT 1 FROM seguir_artista s
                       WHERE s.id_artista = v.id_usuario AND s.id_oyente = %s
                   ) AS lo_sigo,
                   (SELECT COUNT(*) FROM seguir_artista s
                    WHERE s.id_artista = v.id_usuario) AS total_seguidores
            FROM vw_artista_publico v
            JOIN artista a ON a.id_usuario = v.id_usuario
            ORDER BY v.nombre_artistico
            LIMIT 12
            """,
            (session["user_id"],),
        )
        artistas = cursor.fetchall()

        cursor.execute(
            """
            SELECT g.id_genero, g.nombre_genero,
                   COUNT(cg.id_cancion) AS total_canciones
            FROM genero g
            LEFT JOIN cancion_genero cg ON cg.id_genero = g.id_genero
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
            JOIN reproduccion r ON r.id_cancion = v.id_cancion
            WHERE r.id_oyente = %s
            GROUP BY {columnas_cancion}
            ORDER BY ultima_reproduccion DESC
            LIMIT 10
            """,
            (session["user_id"],),
        )
        recientes = cursor.fetchall()

        top_canciones = _enriquecer_canciones(
            cursor, top_canciones, session["user_id"]
        )
        recientes = _enriquecer_canciones(cursor, recientes, session["user_id"])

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

    origen = datos.get("origen")
    if origen not in ORIGENES_VALIDOS:
        return jsonify({"error": "Origen de reproduccion invalido."}), 400

    with get_db().cursor() as cursor:
        cursor.execute(
            "SELECT id_cancion, duracion_segundos FROM cancion WHERE id_cancion = %s",
            (id_cancion,),
        )
        cancion = cursor.fetchone()
        if cancion is None:
            return jsonify({"error": "La cancion no existe."}), 404

        # Clamp: nunca menos de 0, ni mas que la duracion real o 86400 segundos.
        limite_superior = min(int(cancion["duracion_segundos"]), 86400)
        segundos_escuchados = max(0, min(segundos_escuchados, limite_superior))

        id_playlist_origen = None
        if origen == "PLAYLIST":
            try:
                id_playlist_origen = int(datos.get("id_playlist_origen"))
            except (TypeError, ValueError):
                return (
                    jsonify(
                        {
                            "error": (
                                "id_playlist_origen es obligatorio para el "
                                "origen PLAYLIST."
                            )
                        }
                    ),
                    400,
                )

            cursor.execute(
                """
                SELECT id_playlist
                FROM playlist
                WHERE id_playlist = %s
                  AND (es_publica = TRUE OR id_oyente = %s)
                """,
                (id_playlist_origen, session["user_id"]),
            )
            if cursor.fetchone() is None:
                return (
                    jsonify(
                        {"error": "Playlist inexistente o sin permiso de acceso."}
                    ),
                    400,
                )

        cursor.execute(
            """
            INSERT INTO reproduccion (
                id_oyente,
                id_cancion,
                fecha_hora_reproduccion,
                segundos_escuchados,
                dispositivo,
                id_cancion_previa,
                origen,
                id_playlist_origen
            )
            VALUES (%s, %s, NOW(6), %s, 'Web', NULL, %s, %s)
            ON DUPLICATE KEY UPDATE
                segundos_escuchados = GREATEST(
                    segundos_escuchados,
                    VALUES(segundos_escuchados)
                )
            """,
            (
                session["user_id"],
                id_cancion,
                segundos_escuchados,
                origen,
                id_playlist_origen,
            ),
        )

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
        canciones = _enriquecer_canciones(cursor, canciones, session["user_id"])

        cursor.execute(
            "SELECT id_artista FROM album WHERE id_album = %s", (id_album,)
        )
        fila_artista = cursor.fetchone()
        if fila_artista is not None:
            album["id_artista"] = fila_artista["id_artista"]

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
            SELECT v.id_usuario, v.nombre_artistico, v.biografia,
                   v.tipo_artista, v.pais_origen,
                   a.foto_url, a.jamendo_id, a.id_disquera,
                   EXISTS (
                       SELECT 1 FROM seguir_artista s
                       WHERE s.id_artista = v.id_usuario AND s.id_oyente = %s
                   ) AS lo_sigo,
                   (SELECT COUNT(*) FROM seguir_artista s
                    WHERE s.id_artista = v.id_usuario) AS total_seguidores
            FROM vw_artista_publico v
            JOIN artista a ON a.id_usuario = v.id_usuario
            WHERE v.id_usuario = %s
            """,
            (session["user_id"], id_artista),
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
                   ar.id_usuario AS id_artista,
                   ar.nombre_artistico AS artista_principal,
                   (SELECT COUNT(*) FROM reproduccion r
                     WHERE r.id_cancion = c.id_cancion) AS total_reproducciones
            FROM cancion c
            JOIN cancion_artista ca
              ON ca.id_cancion = c.id_cancion AND ca.rol = 'PRINCIPAL'
            JOIN artista ar ON ar.id_usuario = ca.id_artista
            LEFT JOIN album al ON al.id_album = c.id_album
            WHERE ca.id_artista = %s
            ORDER BY c.id_cancion
            """,
            (id_artista,),
        )
        canciones = cursor.fetchall()
        canciones = _enriquecer_canciones(cursor, canciones, session["user_id"])

        cursor.execute(
            """
            SELECT id_album, titulo_album, anio_lanzamiento, portada_url
            FROM album
            WHERE id_artista = %s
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
                   segundos_escuchados, origen
            FROM vw_reproduccion_analitica
            WHERE id_oyente = %s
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
            SELECT p.id_playlist, p.nombre_playlist, p.tematica,
                   p.fecha_creacion, p.es_publica, p.es_favoritos,
                   o.apodo_publico AS creador,
                   (SELECT COUNT(*) FROM playlist_cancion pc2
                    WHERE pc2.id_playlist = p.id_playlist) AS num_canciones,
                   (SELECT COUNT(*) FROM playlist_seguidor ps
                    WHERE ps.id_playlist = p.id_playlist) AS num_seguidores
            FROM playlist p
            JOIN oyente o ON o.id_usuario = p.id_oyente
            WHERE p.id_playlist = %s
              AND (p.es_publica = TRUE OR p.id_oyente = %s)
            """,
            (id_playlist, session["user_id"]),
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
                   ar.id_usuario AS id_artista,
                   ar.nombre_artistico AS artista_principal,
                   pc.orden
            FROM playlist_cancion pc
            JOIN cancion c ON c.id_cancion = pc.id_cancion
            LEFT JOIN album al ON al.id_album = c.id_album
            LEFT JOIN cancion_artista ca
              ON ca.id_cancion = c.id_cancion AND ca.rol = 'PRINCIPAL'
            LEFT JOIN artista ar ON ar.id_usuario = ca.id_artista
            WHERE pc.id_playlist = %s
            ORDER BY pc.orden
            """,
            (id_playlist,),
        )
        canciones = cursor.fetchall()
        canciones = _enriquecer_canciones(cursor, canciones, session["user_id"])

    for cancion in canciones:
        cancion["es_explicita"] = bool(cancion["es_explicita"])

    return jsonify(
        {
            "playlist": playlist,
            "canciones": canciones,
        }
    )


# ----------------------------------------------------------------------------
# Interaccion social: calificaciones, Me gusta y seguir artistas.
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

    puntaje_crudo = datos.get("puntaje")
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
            SELECT 1 AS hay_reproduccion FROM reproduccion
            WHERE id_oyente = %s AND id_cancion = %s
            LIMIT 1
            """,
            (session["user_id"], id_cancion),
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

        cursor.execute(
            """
            INSERT INTO calificacion (
                id_oyente, id_cancion, puntaje, valor, fecha_calificacion
            ) VALUES (%s, %s, %s, %s, CURDATE())
            ON DUPLICATE KEY UPDATE
                puntaje = VALUES(puntaje),
                valor = VALUES(valor),
                fecha_calificacion = VALUES(fecha_calificacion)
            """,
            (session["user_id"], id_cancion, puntaje, puntaje),
        )

    return jsonify({"ok": True, "puntaje": puntaje})


@app.post("/api/canciones/<int:id_cancion>/favorito")
@api_login_required
def api_favorito_cancion(id_cancion: int):
    """Alterna "Me gusta" sobre la playlist del sistema del oyente."""
    with get_db().cursor() as cursor:
        cursor.execute(
            "SELECT id_cancion FROM cancion WHERE id_cancion = %s",
            (id_cancion,),
        )
        if cursor.fetchone() is None:
            return jsonify({"error": "La cancion no existe."}), 404

        id_playlist = _obtener_playlist_favoritos(cursor, session["user_id"])

        cursor.execute(
            """
            SELECT 1 AS ya_esta FROM playlist_cancion
            WHERE id_playlist = %s AND id_cancion = %s
            """,
            (id_playlist, id_cancion),
        )
        if cursor.fetchone() is not None:
            cursor.execute(
                """
                DELETE FROM playlist_cancion
                WHERE id_playlist = %s AND id_cancion = %s
                """,
                (id_playlist, id_cancion),
            )
            es_favorito = False
        else:
            cursor.execute(
                """
                SELECT COALESCE(MAX(orden), 0) + 1 AS siguiente_orden
                FROM playlist_cancion WHERE id_playlist = %s
                """,
                (id_playlist,),
            )
            siguiente_orden = cursor.fetchone()["siguiente_orden"]
            cursor.execute(
                """
                INSERT INTO playlist_cancion (
                    id_playlist, id_cancion, orden, fecha_agregado
                ) VALUES (%s, %s, %s, NOW())
                """,
                (id_playlist, id_cancion, siguiente_orden),
            )
            es_favorito = True

    return jsonify({"ok": True, "es_favorito": es_favorito})


@app.post("/api/artistas/<int:id_artista>/seguir")
@api_login_required
def api_seguir_artista(id_artista: int):
    """Alterna seguir/dejar de seguir a un artista."""
    with get_db().cursor() as cursor:
        cursor.execute(
            "SELECT id_usuario FROM artista WHERE id_usuario = %s",
            (id_artista,),
        )
        if cursor.fetchone() is None:
            return jsonify({"error": "El artista no existe."}), 404

        cursor.execute(
            """
            SELECT 1 AS ya_lo_sigue FROM seguir_artista
            WHERE id_oyente = %s AND id_artista = %s
            """,
            (session["user_id"], id_artista),
        )
        if cursor.fetchone() is not None:
            cursor.execute(
                """
                DELETE FROM seguir_artista
                WHERE id_oyente = %s AND id_artista = %s
                """,
                (session["user_id"], id_artista),
            )
            lo_sigo = False
        else:
            cursor.execute(
                """
                INSERT INTO seguir_artista (id_oyente, id_artista)
                VALUES (%s, %s)
                """,
                (session["user_id"], id_artista),
            )
            lo_sigo = True

    return jsonify({"ok": True, "lo_sigo": lo_sigo})


# ----------------------------------------------------------------------------
# Manejo de errores.
# ----------------------------------------------------------------------------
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
    app.run(host="127.0.0.1", port=5000)
