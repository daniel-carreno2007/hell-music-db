"""
Sincroniza artistas pequenos de Jamendo hacia la base local Hell Music.

Uso (desde la raiz del proyecto):
    web\\.venv\\Scripts\\python.exe web\\tools\\sincronizar_jamendo.py --dry-run
    web\\.venv\\Scripts\\python.exe web\\tools\\sincronizar_jamendo.py

Solo stdlib + PyMySQL. Lee JAMENDO_CLIENT_ID del entorno o de web/.env
(nunca lo imprime ni lo escribe en codigo versionable). Seleccion
deterministica: pagina /v3.0/artists/ por popularidad con imagen y acepta
solo artistas con <= --max-canciones-por-artista canciones (sencillos
incluidos) y <= --max-albumes-por-artista albumes, hasta --max-artistas.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import secrets
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import pymysql

BASE_WEB = Path(__file__).resolve().parents[1]
API_BASE = "https://api.jamendo.com/v3.0"
GENER0_POR_DEFECTO = "Sin género"
SINONIMOS_GENERO = {
    "electronic": "Electronica",
    "electrónica": "Electronica",
    "hip-hop": "Hip Hop",
    "hiphop": "Hip Hop",
    "rap": "Hip Hop",
    "classical": "Clasica",
    "reggaetón": "Reggaeton",
    "alternative": "Indie",
}


def leer_env_local() -> dict:
    """Lee web/.env manualmente (clave=valor), sin exponer valores."""
    datos = {}
    ruta = BASE_WEB / ".env"
    if ruta.exists():
        for linea in ruta.read_text(encoding="utf-8", errors="ignore").splitlines():
            linea = linea.strip()
            if not linea or linea.startswith("#") or "=" not in linea:
                continue
            clave, valor = linea.split("=", 1)
            datos[clave.strip()] = valor.strip().strip('"').strip("'")
    return datos


def redactar(texto: str, client_id: str) -> str:
    """Quita el client_id de cualquier mensaje antes de imprimirlo."""
    if client_id:
        return texto.replace(client_id, "***")
    return texto


class ClienteJamendo:
    """Cliente GET read-only con reintentos y pausa entre requests."""

    def __init__(self, client_id: str):
        self.client_id = client_id

    def get(self, ruta: str, **parametros) -> dict:
        parametros["client_id"] = self.client_id
        parametros["format"] = "json"
        url = f"{API_BASE}/{ruta}?" + urllib.parse.urlencode(parametros)
        ultimo_error = None
        for intento in range(6):
            try:
                peticion = urllib.request.Request(
                    url, headers={"User-Agent": "Mozilla/5.0"}
                )
                with urllib.request.urlopen(peticion, timeout=30) as respuesta:
                    datos = json.load(respuesta)
                time.sleep(random.uniform(0.05, 0.15))
                cabecera = datos.get("headers", {})
                if cabecera.get("status") not in (None, "success"):
                    raise RuntimeError(
                        f"Jamendo respondio error: {cabecera.get('error_message', '')}"
                    )
                return datos
            except urllib.error.HTTPError as error:
                ultimo_error = error
                if error.code not in (429, 500, 502, 503, 504) or intento == 5:
                    raise RuntimeError(
                        redactar(f"HTTP {error.code} en {ruta}", self.client_id)
                    ) from error
                retry_after = (error.headers.get("Retry-After") or "").strip()
                if retry_after.isdigit():
                    espera = min(60, int(retry_after))
                else:
                    espera = min(30, (2 ** intento) * 2 + random.uniform(0, 0.5))
                time.sleep(espera)
            except RuntimeError:
                raise
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
                ultimo_error = error
                if intento == 5:
                    raise RuntimeError(
                        redactar(f"Fallo de red en {ruta}: {error}", self.client_id)
                    ) from error
                time.sleep(min(30, (2 ** intento) * 2 + random.uniform(0, 0.5)))
        raise RuntimeError(
            redactar(f"Fallo en {ruta}: {ultimo_error}", self.client_id)
        )


def probar_audio(url: str) -> bool:
    """Range de 1 byte: True si el preview responde audio utilizable."""
    if not url:
        return False
    try:
        peticion = urllib.request.Request(
            url,
            headers={"Range": "bytes=0-0", "User-Agent": "Mozilla/5.0"},
        )
        with urllib.request.urlopen(peticion, timeout=15) as respuesta:
            tipo = (respuesta.headers.get("Content-Type") or "").lower()
            respuesta.read(1)
            return respuesta.status in (200, 206) and (
                tipo.startswith("audio/") or "octet-stream" in tipo
            )
    except Exception:  # noqa: BLE001 - cualquier fallo = fallback a descarga
        return False


def anio_desde(fecha) -> int:
    try:
        anio = int(str(fecha)[:4])
    except (TypeError, ValueError):
        return 2000
    return max(1900, min(2100, anio))


def siguiente_id(cursor, tabla: str, columna: str) -> int:
    # tabla/columna provienen solo de constantes internas de este script.
    cursor.execute(f"SELECT COALESCE(MAX({columna}), 0) + 1 AS siguiente FROM {tabla}")
    return int(cursor.fetchone()["siguiente"])


def cargar_generos(cursor) -> dict:
    """Mapa nombre_en_minusculas -> (id_genero, nombre) + genero por defecto."""
    cursor.execute("SELECT id_genero, nombre_genero FROM genero")
    mapa = {
        fila["nombre_genero"].lower(): (int(fila["id_genero"]), fila["nombre_genero"])
        for fila in cursor.fetchall()
    }
    clave_defecto = GENER0_POR_DEFECTO.lower()
    if clave_defecto not in mapa:
        nuevo_id = siguiente_id(cursor, "genero", "id_genero")
        cursor.execute(
            "INSERT INTO genero (id_genero, nombre_genero, descripcion) "
            "VALUES (%s, %s, 'Asignado por sincronizacion Jamendo sin genero')",
            (nuevo_id, GENER0_POR_DEFECTO),
        )
        mapa[clave_defecto] = (nuevo_id, GENER0_POR_DEFECTO)
    return mapa


def resolver_genero(cursor, pista: dict, mapa_generos: dict, contadores: dict) -> int:
    """Primer tag de genero reconocible (musicinfo.tags.genres) o el defecto."""
    etiqueta = None
    info = pista.get("musicinfo") or {}
    tags = info.get("tags") if isinstance(info, dict) else None
    if isinstance(tags, dict):
        generos_tag = tags.get("genres") or []
        if generos_tag:
            etiqueta = str(generos_tag[0])
    elif isinstance(tags, list) and tags:
        etiqueta = str(tags[0])
    if not etiqueta:
        etiqueta = pista.get("genre")
    if etiqueta:
        clave = etiqueta.strip().lower()
        if clave in mapa_generos:
            return mapa_generos[clave][0]
        destino = SINONIMOS_GENERO.get(clave)
        if destino and destino.lower() in mapa_generos:
            return mapa_generos[destino.lower()][0]
    return mapa_generos[GENER0_POR_DEFECTO.lower()][0]


def seleccionar_artistas(cliente: ClienteJamendo, args) -> tuple:
    """Pagina artistas populares y conserva los que cumplen el criterio."""
    seleccionados = []
    candidatos = 0
    paginas = 0
    for pagina in range(args.max_paginas):
        if len(seleccionados) >= args.max_artistas:
            break
        paginas += 1
        datos = cliente.get(
            "artists/",
            order="popularity_total_desc",
            hasimage="true",
            limit=200,
            offset=pagina * 200,
        )
        artistas = datos.get("results", [])
        if not artistas:
            break
        for artista in artistas:
            if len(seleccionados) >= args.max_artistas:
                break
            candidatos += 1
            jamendo_id = artista.get("id")
            if jamendo_id is None:
                continue
            try:
                datos_albumes = cliente.get(
                    "albums/", artist_id=jamendo_id, limit=args.max_albumes_por_artista + 1
                )
            except RuntimeError:
                continue
            total_full = datos_albumes.get("results_fullcount")
            n_albumes = (
                int(total_full)
                if total_full is not None
                else len(datos_albumes.get("results", []))
            )
            if n_albumes > args.max_albumes_por_artista:
                continue
            try:
                datos_pistas = cliente.get(
                    "tracks/",
                    artist_id=jamendo_id,
                    type="single albumtrack",
                    limit=args.max_canciones_por_artista + 1,
                )
            except RuntimeError:
                continue
            total_full = datos_pistas.get("results_fullcount")
            n_pistas = (
                int(total_full)
                if total_full is not None
                else len(datos_pistas.get("results", []))
            )
            if 0 < n_pistas <= args.max_canciones_por_artista:
                seleccionados.append(
                    {
                        "jamendo_id": int(jamendo_id),
                        "nombre": artista.get("name") or "",
                        "image": artista.get("image") or "",
                        "albumes": n_albumes,
                        "canciones": n_pistas,
                    }
                )
    return seleccionados, paginas, candidatos


def obtener_todos(cliente: ClienteJamendo, ruta: str, **parametros) -> list:
    """Pagina hasta agotar resultados (fullcount si la API lo devuelve)."""
    resultados = []
    offset = 0
    limite = 200
    while True:
        datos = cliente.get(ruta, limit=limite, offset=offset, **parametros)
        pagina = datos.get("results", [])
        resultados.extend(pagina)
        total_full = datos.get("results_fullcount")
        if total_full is not None and len(resultados) >= int(total_full):
            break
        if len(pagina) < limite:
            break
        offset += limite
    return resultados


def hash_inutilizable() -> str:
    try:
        from werkzeug.security import generate_password_hash

        return generate_password_hash(secrets.token_urlsafe(32))
    except Exception:  # noqa: BLE001
        return "jamendo-sin-acceso$" + secrets.token_hex(24)


def asegurar_artista(cursor, artista_jamendo: dict) -> int:
    jamendo_id = int(artista_jamendo["jamendo_id"])
    imagen = artista_jamendo.get("image") or None
    cursor.execute(
        "SELECT id_usuario FROM artista WHERE jamendo_id = %s", (jamendo_id,)
    )
    fila = cursor.fetchone()
    if fila is not None:
        if imagen:
            cursor.execute(
                "UPDATE artista SET foto_url = %s WHERE jamendo_id = %s",
                (imagen[:512], jamendo_id),
            )
        return int(fila["id_usuario"])

    correo = f"jamendo-{jamendo_id}@jamendo.local"
    nombre_usuario = f"jamendo_{jamendo_id}"[:50]
    id_usuario = siguiente_id(cursor, "usuario", "id_usuario")
    cursor.execute(
        """
        INSERT INTO usuario (
            id_usuario, correo, nombre_usuario, contrasena_hash,
            fecha_registro, pais, tipo_usuario, activo, es_admin
        ) VALUES (%s, %s, %s, %s, CURDATE(), 'Desconocido', 'ARTISTA', TRUE, FALSE)
        """,
        (id_usuario, correo, nombre_usuario, hash_inutilizable()),
    )

    nombre_artistico = (artista_jamendo.get("name") or f"Artista Jamendo {jamendo_id}")[:80]
    cursor.execute(
        "SELECT id_usuario FROM artista WHERE nombre_artistico = %s",
        (nombre_artistico,),
    )
    if cursor.fetchone() is not None:
        sufijo = f" ({jamendo_id})"
        nombre_artistico = nombre_artistico[: 80 - len(sufijo)] + sufijo
    cursor.execute(
        """
        INSERT INTO artista (
            id_usuario, tipo_usuario, nombre_artistico, biografia,
            tipo_artista, pais_origen, foto_url, jamendo_id, id_disquera
        ) VALUES (%s, 'ARTISTA', %s, NULL, 'INDEPENDIENTE', 'Desconocido', %s, %s, NULL)
        """,
        (id_usuario, nombre_artistico, imagen[:512] if imagen else None, jamendo_id),
    )
    return id_usuario


def asegurar_album(cursor, jamendo_id, titulo, anio, tipo, portada, id_artista) -> int:
    jamendo_id = int(jamendo_id)
    titulo = (titulo or "Sin título")[:120]
    cursor.execute(
        "SELECT id_album FROM album WHERE jamendo_id = %s", (jamendo_id,)
    )
    fila = cursor.fetchone()
    if fila is not None:
        cursor.execute(
            """
            UPDATE album SET titulo_album = %s, anio_lanzamiento = %s,
                   tipo_produccion = %s, portada_url = %s
            WHERE jamendo_id = %s
            """,
            (titulo, anio, tipo, portada[:512] if portada else None, jamendo_id),
        )
        return int(fila["id_album"])

    cursor.execute(
        """
        SELECT id_album FROM album
        WHERE id_artista = %s AND titulo_album = %s AND anio_lanzamiento = %s
        """,
        (id_artista, titulo, anio),
    )
    fila = cursor.fetchone()
    if fila is not None:
        cursor.execute(
            "UPDATE album SET jamendo_id = %s, portada_url = COALESCE(%s, portada_url) "
            "WHERE id_album = %s",
            (jamendo_id, portada[:512] if portada else None, fila["id_album"]),
        )
        return int(fila["id_album"])

    id_album = siguiente_id(cursor, "album", "id_album")
    cursor.execute(
        """
        INSERT INTO album (
            id_album, titulo_album, anio_lanzamiento, tipo_produccion,
            portada_url, id_artista, id_disquera, jamendo_id
        ) VALUES (%s, %s, %s, %s, %s, %s, NULL, %s)
        """,
        (
            id_album,
            titulo,
            anio,
            tipo,
            portada[:512] if portada else None,
            id_artista,
            jamendo_id,
        ),
    )
    return id_album


def asegurar_cancion(
    cursor,
    pista: dict,
    id_artista,
    id_album,
    num_pista,
    ruta_audio,
    id_genero,
) -> int:
    jamendo_id = int(pista["id"])
    titulo = (pista.get("name") or "Sin título")[:150]
    duracion = int(pista.get("duration") or 0)
    portada = pista.get("image") or pista.get("album_image")
    licencia = pista.get("license_ccurl")

    cursor.execute(
        "SELECT id_cancion FROM cancion WHERE jamendo_id = %s", (jamendo_id,)
    )
    fila = cursor.fetchone()
    if fila is not None:
        id_cancion = int(fila["id_cancion"])
        cursor.execute(
            """
            UPDATE cancion
            SET titulo_cancion = %s, num_pista = %s, duracion_segundos = %s,
                ruta_archivo_audio = %s, id_album = %s, proveedor = 'JAMENDO',
                id_externo = %s, portada_url = %s, licencia_url = %s
            WHERE id_cancion = %s
            """,
            (
                titulo,
                num_pista,
                duracion,
                ruta_audio[:500],
                id_album,
                str(jamendo_id),
                portada[:512] if portada else None,
                licencia[:512] if licencia else None,
                id_cancion,
            ),
        )
    else:
        cursor.execute(
            # Reuso por proveedor/id_externo (UNIQUE en 01) si existiera.
            "SELECT id_cancion FROM cancion WHERE proveedor = 'JAMENDO' AND id_externo = %s",
            (str(jamendo_id),),
        )
        fila_externo = cursor.fetchone()
        if fila_externo is not None:
            id_cancion = int(fila_externo["id_cancion"])
            cursor.execute(
                "UPDATE cancion SET jamendo_id = %s WHERE id_cancion = %s",
                (jamendo_id, id_cancion),
            )
        else:
            id_cancion = siguiente_id(cursor, "cancion", "id_cancion")
            cursor.execute(
                """
                INSERT INTO cancion (
                    id_cancion, titulo_cancion, num_pista, duracion_segundos,
                    ruta_archivo_audio, es_explicita, id_album, proveedor,
                    id_externo, jamendo_id, licencia_url, portada_url
                ) VALUES (%s, %s, %s, %s, %s, FALSE, %s, 'JAMENDO', %s, %s, %s, %s)
                """,
                (
                    id_cancion,
                    titulo,
                    num_pista,
                    duracion,
                    ruta_audio[:500],
                    id_album,
                    str(jamendo_id),
                    jamendo_id,
                    licencia[:512] if licencia else None,
                    portada[:512] if portada else None,
                ),
            )

    cursor.execute(
        "INSERT IGNORE INTO cancion_artista (id_cancion, id_artista, rol) "
        "VALUES (%s, %s, 'PRINCIPAL')",
        (id_cancion, id_artista),
    )
    cursor.execute(
        "INSERT IGNORE INTO cancion_genero (id_cancion, id_genero) VALUES (%s, %s)",
        (id_cancion, id_genero),
    )
    return id_cancion


def importar_artista(conexion, cliente, artista_sel, args, mapa_generos, contadores):
    jamendo_id = artista_sel["jamendo_id"]
    cursor = conexion.cursor()
    try:
        id_artista = asegurar_artista(cursor, artista_sel)

        albumes = obtener_todos(cliente, "albums/", artist_id=jamendo_id)
        mapa_albumes = {}
        for album in albumes:
            tipo_api = str(album.get("type") or "").lower()
            tipo_local = "SENCILLO" if tipo_api == "single" else (
                "EP" if tipo_api == "ep" else "LP"
            )
            mapa_albumes[int(album["id"])] = asegurar_album(
                cursor,
                album["id"],
                album.get("name"),
                anio_desde(album.get("releasedate")),
                tipo_local,
                album.get("image") or album.get("album_image"),
                id_artista,
            )
            contadores["albumes"] += 1

        pistas = obtener_todos(
            cliente,
            "tracks/",
            artist_id=jamendo_id,
            type="single albumtrack",
            include="musicinfo",
        )
        vistas = set()
        pista_secuencial = {}
        for pista in pistas:
            pid = int(pista.get("id") or 0)
            if pid in vistas:
                continue
            vistas.add(pid)
            duracion = int(pista.get("duration") or 0)
            if duracion <= 0:
                contadores["sin_duracion"] += 1
                continue

            id_album = None
            jamendo_album = pista.get("album_id")
            if jamendo_album is not None and int(jamendo_album) in mapa_albumes:
                id_album = mapa_albumes[int(jamendo_album)]
            elif jamendo_album is not None and pista.get("album_name"):
                # Sencillo/album no devuelto por /albums/: se crea como SENCILLO.
                id_album = asegurar_album(
                    cursor,
                    jamendo_album,
                    pista.get("album_name"),
                    anio_desde(pista.get("releasedate")),
                    "SENCILLO",
                    pista.get("album_image") or pista.get("image"),
                    id_artista,
                )
                mapa_albumes[int(jamendo_album)] = id_album
                contadores["albumes"] += 1

            num_pista = None
            try:
                if pista.get("position") is not None:
                    num_pista = int(pista["position"])
            except (TypeError, ValueError):
                num_pista = None
            if id_album is not None and num_pista is None:
                pista_secuencial[id_album] = pista_secuencial.get(id_album, 0) + 1
                num_pista = pista_secuencial[id_album]

            ruta_audio = pista.get("audio")
            if ruta_audio and not args.sin_probar_audio:
                if not probar_audio(ruta_audio):
                    # Fallback documentado: si el preview no responde audio,
                    # se guarda la URL de descarga de Jamendo.
                    if pista.get("audiodownload"):
                        ruta_audio = pista["audiodownload"]
                        contadores["audio_fallback_descarga"] += 1
            if not ruta_audio:
                contadores["sin_audio"] += 1
                continue

            id_genero = resolver_genero(cursor, pista, mapa_generos, contadores)
            asegurar_cancion(
                cursor, pista, id_artista, id_album, num_pista, ruta_audio, id_genero
            )
            contadores["canciones"] += 1
            if pista.get("image") or pista.get("album_image"):
                contadores["canciones_con_imagen"] += 1
            contadores["canciones_con_audio"] += 1

        conexion.commit()
        contadores["artistas"] += 1
    except Exception as error:  # noqa: BLE001 - se reporta y se sigue
        conexion.rollback()
        contadores["errores"].append(
            f"artista jamendo_id={jamendo_id}: {error}"
        )
    finally:
        cursor.close()


def conectar_bd(env_local: dict):
    return pymysql.connect(
        host=os.getenv("DB_HOST") or env_local.get("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT") or env_local.get("DB_PORT", "3307")),
        user=os.getenv("DB_USER") or env_local.get("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD") or env_local.get("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME") or env_local.get("DB_NAME", "hell_music"),
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=False,
        charset="utf8mb4",
    )


def main() -> int:
    try:
        # Nombres de artista pueden traer caracteres fuera de cp1252.
        sys.stdout.reconfigure(errors="backslashreplace")
    except Exception:  # noqa: BLE001
        pass
    parser = argparse.ArgumentParser(description="Sincroniza Jamendo -> Hell Music")
    parser.add_argument("--dry-run", action="store_true",
                        help="Solo selecciona y reporta; no escribe la BD")
    parser.add_argument("--max-artistas", type=int, default=50)
    parser.add_argument("--max-canciones-por-artista", type=int, default=30)
    parser.add_argument("--max-albumes-por-artista", type=int, default=8)
    parser.add_argument("--max-paginas", type=int, default=20)
    parser.add_argument("--sin-probar-audio", action="store_true",
                        help="No prueba cada URL de audio (mas rapido)")
    args = parser.parse_args()

    env_local = leer_env_local()
    client_id = os.getenv("JAMENDO_CLIENT_ID") or env_local.get("JAMENDO_CLIENT_ID")
    if not client_id:
        print(
            "FALLO: falta JAMENDO_CLIENT_ID en el entorno o en web/.env.",
            file=sys.stderr,
        )
        return 2

    cliente = ClienteJamendo(client_id)
    seleccionados, paginas, candidatos = seleccionar_artistas(cliente, args)
    print(f"Paginas de artistas escaneadas: {paginas}")
    print(f"Candidatos evaluados: {candidatos}")
    print(
        f"Artistas seleccionados: {len(seleccionados)} "
        f"(objetivo {args.max_artistas}; canciones<= {args.max_canciones_por_artista}, "
        f"albumes<= {args.max_albumes_por_artista})"
    )
    for artista in seleccionados:
        print(
            f"  jamendo_id={artista['jamendo_id']} "
            f"albumes={artista['albumes']} canciones={artista['canciones']} "
            f"'{artista['nombre']}'"
        )

    if args.dry_run:
        print("Dry-run: no se escribio nada en la base de datos.")
        return 0

    conexion = conectar_bd(env_local)
    contadores = {
        "artistas": 0,
        "albumes": 0,
        "canciones": 0,
        "canciones_con_imagen": 0,
        "canciones_con_audio": 0,
        "audio_fallback_descarga": 0,
        "sin_audio": 0,
        "sin_duracion": 0,
        "errores": [],
    }
    try:
        cursor = conexion.cursor()
        mapa_generos = cargar_generos(cursor)
        generos_antes = len(mapa_generos)
        conexion.commit()
        cursor.close()

        for indice, artista_sel in enumerate(seleccionados, start=1):
            antes_canciones = contadores["canciones"]
            importar_artista(
                conexion, cliente, artista_sel, args, mapa_generos, contadores
            )
            print(
                f"[{indice}/{len(seleccionados)}] jamendo_id={artista_sel['jamendo_id']} "
                f"canciones={contadores['canciones'] - antes_canciones}"
            )

        cursor = conexion.cursor()
        cursor.execute("SELECT COUNT(*) AS total FROM genero")
        generos_despues = int(cursor.fetchone()["total"])
        cursor.close()
    finally:
        conexion.close()

    print(f"Artistas importados: {contadores['artistas']}")
    print(f"Albumes importados: {contadores['albumes']}")
    print(f"Canciones importadas: {contadores['canciones']}")
    print(f"Canciones con imagen: {contadores['canciones_con_imagen']}")
    print(f"Canciones con audio: {contadores['canciones_con_audio']}")
    print(f"Audio fallback a descarga: {contadores['audio_fallback_descarga']}")
    print(f"Canciones omitidas sin audio: {contadores['sin_audio']}")
    print(f"Canciones omitidas sin duracion: {contadores['sin_duracion']}")
    print(f"Generos creados en esta corrida: {max(0, generos_despues - generos_antes)}")
    print(f"Errores: {len(contadores['errores'])}")
    for error in contadores["errores"]:
        print(f"  ERROR: {redactar(error, client_id)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
