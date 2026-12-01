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
    finally:
        conexion.close()

    if not fila or fila["total"] == 0:
        raise RuntimeError(
            "Falta la columna usuario.es_admin. Ejecute la migracion "
            "'sql/07_web.sql' antes de iniciar la aplicacion."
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

    for cancion in canciones:
        cancion["es_explicita"] = bool(cancion["es_explicita"])
        cancion["gradiente"] = _clase_gradiente(cancion["id_cancion"])
        dur = int(cancion["duracion_segundos"])
        cancion["duracion_formato"] = "{}:{:02d}".format(dur // 60, dur % 60)

    return render_template(
        "detalle_album.html",
        album=album,
        canciones=canciones,
        gradiente_album=_clase_gradiente(id_album),
    )


@app.get("/artista/<int:id_artista>")
@login_required
def detalle_artista(id_artista: int):
    """Detalle de un artista con lista de canciones principales."""
    with get_db().cursor() as cursor:
        cursor.execute(
            "SELECT * FROM vw_artista_publico WHERE id_usuario = %s",
            (id_artista,),
        )
        artista = cursor.fetchone()
        if artista is None:
            return (
                render_template(
                    "error.html", codigo=404, mensaje="Artista no encontrado"
                ),
                404,
            )

        cursor.execute(
            """
            SELECT c.id_cancion, c.titulo_cancion, c.duracion_segundos,
                   c.es_explicita, c.ruta_archivo_audio, c.id_album,
                   al.titulo_album, al.anio_lanzamiento,
                   ar.nombre_artistico AS artista_principal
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

    for cancion in canciones:
        cancion["es_explicita"] = bool(cancion["es_explicita"])
        cancion["gradiente"] = _clase_gradiente(cancion["id_cancion"])
        dur = int(cancion["duracion_segundos"])
        cancion["duracion_formato"] = "{}:{:02d}".format(dur // 60, dur % 60)

    return render_template(
        "detalle_artista.html",
        artista=artista,
        canciones=canciones,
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
        cursor.execute(
            "SELECT * FROM vw_playlist_publica WHERE id_playlist = %s",
            (id_playlist,),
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

    for cancion in canciones:
        cancion["es_explicita"] = bool(cancion["es_explicita"])
        cancion["gradiente"] = _clase_gradiente(cancion["id_cancion"])
        dur = int(cancion["duracion_segundos"])
        cancion["duracion_formato"] = "{}:{:02d}".format(dur // 60, dur % 60)

    return render_template(
        "detalle_playlist.html",
        playlist=playlist,
        canciones=canciones,
        gradiente_playlist=_clase_gradiente(id_playlist),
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
    """Busca canciones por titulo, artista o album."""
    consulta = (request.args.get("q") or "").strip()
    columnas = (
        "id_cancion, titulo_cancion, duracion_segundos, es_explicita, "
        "ruta_archivo_audio, id_album, titulo_album, anio_lanzamiento, "
        "artista_principal"
    )

    with get_db().cursor() as cursor:
        if consulta:
            patron = f"%{consulta}%"
            cursor.execute(
                f"""
                SELECT {columnas}
                FROM vw_catalogo_canciones
                WHERE titulo_cancion LIKE %s
                   OR artista_principal LIKE %s
                   OR titulo_album LIKE %s
                ORDER BY titulo_cancion
                LIMIT 50
                """,
                (patron, patron, patron),
            )
        else:
            cursor.execute(
                f"""
                SELECT {columnas}
                FROM vw_catalogo_canciones
                ORDER BY titulo_cancion
                LIMIT 20
                """
            )
        canciones = cursor.fetchall()

    for cancion in canciones:
        cancion["es_explicita"] = bool(cancion["es_explicita"])

    return jsonify(canciones)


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
            SELECT id_album,
                   titulo_album,
                   anio_lanzamiento,
                   tipo_produccion,
                   portada_url,
                   nombre_artistico,
                   disquera
            FROM vw_album_detalle
            ORDER BY anio_lanzamiento DESC, titulo_album
            LIMIT 12
            """
        )
        albumes = cursor.fetchall()

        cursor.execute(
            """
            SELECT id_usuario,
                   nombre_artistico,
                   biografia,
                   tipo_artista,
                   pais_origen
            FROM vw_artista_publico
            ORDER BY nombre_artistico
            LIMIT 12
            """
        )
        artistas = cursor.fetchall()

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

    for cancion in top_canciones:
        cancion["es_explicita"] = bool(cancion["es_explicita"])
        cancion["reproducciones"] = int(cancion["reproducciones"])

    for cancion in recientes:
        cancion["es_explicita"] = bool(cancion["es_explicita"])
        ultima_reproduccion = cancion["ultima_reproduccion"]
        cancion["ultima_reproduccion"] = (
            ultima_reproduccion.isoformat() if ultima_reproduccion else None
        )

    return jsonify(
        {
            "top_canciones": top_canciones,
            "albumes": albumes,
            "artistas": artistas,
            "recientes": recientes,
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
            "SELECT * FROM vw_artista_publico WHERE id_usuario = %s",
            (id_artista,),
        )
        artista = cursor.fetchone()
        if artista is None:
            return jsonify({"error": "Artista no encontrado"}), 404

        cursor.execute(
            """
            SELECT c.id_cancion, c.titulo_cancion, c.duracion_segundos,
                   c.es_explicita, c.ruta_archivo_audio, c.id_album,
                   al.titulo_album, al.anio_lanzamiento,
                   ar.nombre_artistico AS artista_principal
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

    for cancion in canciones:
        cancion["es_explicita"] = bool(cancion["es_explicita"])

    return jsonify(
        {
            "artista": artista,
            "canciones": canciones,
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
            "SELECT * FROM vw_playlist_publica WHERE id_playlist = %s",
            (id_playlist,),
        )
        playlist = cursor.fetchone()
        if playlist is None:
            return jsonify({"error": "Playlist no encontrada"}), 404

        cursor.execute(
            """
            SELECT c.id_cancion, c.titulo_cancion, c.duracion_segundos,
                   c.es_explicita, c.ruta_archivo_audio, c.id_album,
                   al.titulo_album, al.anio_lanzamiento,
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

    for cancion in canciones:
        cancion["es_explicita"] = bool(cancion["es_explicita"])

    return jsonify(
        {
            "playlist": playlist,
            "canciones": canciones,
        }
    )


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
