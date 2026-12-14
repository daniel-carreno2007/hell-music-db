-- ============================================================================
-- Proyecto : Hell Music (entrega final)
-- Archivo  : 04_vistas.sql
-- Contenido: 9 vistas finales (sin vw_suscripcion_actual: no hay planes).
--            Ocultan datos sensibles (correo, contrasena_hash,
--            fecha_nacimiento). La vista de catalogo expone el genero
--            directo (id_genero/nombre_genero) y el artista principal como
--            id_artista/artista_principal (determinista: menor
--            id_usuario_artista en cancion_artista), que la interfaz enlaza.
-- Motor    : MySQL 8.0+ / MariaDB 10.5+
-- Nota     : El filtrado por fila (un oyente solo ve SU historial) lo hace
--            la aplicacion con WHERE nombre_usuario = :usuario_actual.
-- ============================================================================

USE hell_music;

-- ----------------------------------------------------------------------------
-- Perfiles publicos (sin datos personales sensibles) -- RF-01 / RN-01
-- ----------------------------------------------------------------------------
CREATE VIEW vw_usuario_publico AS
SELECT u.id_usuario,
       u.nombre,
       u.pais,
       u.fecha_registro
FROM usuario u
WHERE u.activo = TRUE;

CREATE VIEW vw_oyente_publico AS
SELECT o.id_usuario_oyente,
       o.nombre_usuario,
       u.pais,
       u.fecha_registro
FROM oyente o
JOIN usuario u ON u.id_usuario = o.id_usuario_oyente
WHERE u.activo = TRUE;

CREATE VIEW vw_artista_publico AS
SELECT a.id_usuario_artista,
       a.nombre_artista,
       a.biografia,
       a.tipo_artista,
       a.pais_origen,
       a.foto_url,
       a.jamendo_id,
       a.id_usuario_disquera
FROM artista a;

CREATE VIEW vw_disquera_publica AS
SELECT d.id_usuario_disquera,
       d.nombre_disquera,
       d.pais_sede,
       d.correo_contacto
FROM disquera d;

-- ----------------------------------------------------------------------------
-- Album con artista (y disquera del artista, si existe) y catalogo de
-- canciones con genero directo y artista principal. -- RF-02/03
-- ----------------------------------------------------------------------------
CREATE VIEW vw_album_detalle AS
SELECT al.id_album,
       al.titulo_album,
       al.anio_lanzamiento,
       al.portada_url,
       al.jamendo_id,
       al.id_usuario_artista,
       al.id_usuario_artista AS id_artista,
       ar.nombre_artista,
       ar.nombre_artista AS nombre_artistico,
       d.nombre_disquera AS disquera
FROM album al
JOIN artista ar ON ar.id_usuario_artista = al.id_usuario_artista
LEFT JOIN disquera d ON d.id_usuario_disquera = ar.id_usuario_disquera;

CREATE VIEW vw_catalogo_canciones AS
SELECT c.id_cancion,
       c.titulo_cancion,
       c.duracion_segundos,
       c.es_explicita,
       c.ruta_archivo_audio,
       c.portada_url,
       c.licencia_url,
       c.jamendo_id,
       c.num_pista,
       c.id_album,
       al.titulo_album,
       al.anio_lanzamiento,
       c.id_genero,
       g.nombre_genero,
       c.id_genero AS id_genero_principal,
       g.nombre_genero AS genero_principal,
       ap.id_usuario_artista AS id_artista,
       ar.nombre_artista AS artista_principal
FROM cancion c
JOIN genero g ON g.id_genero = c.id_genero
LEFT JOIN album al ON al.id_album = c.id_album
LEFT JOIN (
    SELECT id_cancion, MIN(id_usuario_artista) AS id_usuario_artista
    FROM cancion_artista
    GROUP BY id_cancion
) ap ON ap.id_cancion = c.id_cancion
LEFT JOIN artista ar ON ar.id_usuario_artista = ap.id_usuario_artista;

-- ----------------------------------------------------------------------------
-- Playlists publicas con contador de canciones -- RF-04
-- ----------------------------------------------------------------------------
CREATE VIEW vw_playlist_publica AS
SELECT pl.id_playlist,
       pl.nombre_playlist,
       pl.fecha_creacion,
       pl.es_publica,
       pl.nombre_usuario AS creador,
       (SELECT COUNT(*) FROM playlist_cancion pc
         WHERE pc.id_playlist = pl.id_playlist) AS num_canciones
FROM playlist pl
WHERE pl.es_publica = TRUE;

-- ----------------------------------------------------------------------------
-- Historial detallado: solo para perfiles de analisis/admin. La app filtra
-- por nombre_usuario de la sesion. -- RF-09
-- ----------------------------------------------------------------------------
CREATE VIEW vw_historial_analitica AS
SELECT h.nombre_usuario,
       h.id_cancion,
       c.titulo_cancion,
       h.fecha_hora_reproduccion,
       h.segundos_escuchados
FROM historial_reproduccion h
JOIN cancion c ON c.id_cancion = h.id_cancion;

-- ----------------------------------------------------------------------------
-- Favoritos de cada oyente con el titulo de la cancion -- RF-08
-- ----------------------------------------------------------------------------
CREATE VIEW vw_favorito_cancion AS
SELECT f.nombre_usuario,
       f.id_cancion,
       c.titulo_cancion
FROM favorito f
JOIN cancion c ON c.id_cancion = f.id_cancion;
