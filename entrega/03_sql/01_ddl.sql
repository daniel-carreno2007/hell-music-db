-- ============================================================================
-- Proyecto : Hell Music
-- Archivo  : 01_ddl.sql (entrega final)
-- Contenido: DDL desde servidor vacio: crea hell_music y las 15 tablas finales
--            con PK/FK/UK/CHECK nombrados e indices, segun la estructura
--            relacional literal de los companeros y las excepciones aprobadas:
--            * Duraciones y escuchas en SEGUNDOS enteros.
--            * contrasena_hash (nunca texto plano).
--            * Duracion de album CALCULADA por SUMA (sin columna ni triggers).
--            * id_cancion local entero PK + jamendo_id BIGINT UNIQUE
--              (y jamendo_id UNIQUE en artista/album donde ya existe).
-- Extras web conservados (atributos, no cambian claves): usuario.activo,
--   usuario.es_admin; artista.biografia/pais_origen/foto_url/jamendo_id;
--   album.portada_url/jamendo_id; cancion.ruta_archivo_audio/portada_url/
--   licencia_url/num_pista/es_explicita.
-- Motor    : MySQL 8.0.16+ / MariaDB 10.5+
-- ============================================================================

CREATE DATABASE IF NOT EXISTS hell_music
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
USE hell_music;
SET NAMES utf8mb4;

-- ----------------------------------------------------------------------------
-- 1. Usuario: superclase de oyente, artista y disquera. Sin discriminador:
--    la especializacion se prueba por la existencia de la fila en la subtabla
--    y el login de oyente exige fila en oyente. Extras web: activo, es_admin.
-- ----------------------------------------------------------------------------
CREATE TABLE usuario (
    id_usuario      INTEGER      NOT NULL,
    correo          VARCHAR(120) NOT NULL,
    nombre          VARCHAR(50)  NOT NULL,
    fecha_registro  DATE         NOT NULL,
    pais            VARCHAR(60)  NOT NULL,
    contrasena_hash VARCHAR(255) NOT NULL,
    activo          BOOLEAN      NOT NULL DEFAULT TRUE,
    es_admin        BOOLEAN      NOT NULL DEFAULT FALSE,
    CONSTRAINT pk_usuario PRIMARY KEY (id_usuario),
    CONSTRAINT uq_usuario_correo UNIQUE (correo)
);

-- ----------------------------------------------------------------------------
-- 2. Oyente: subclase de usuario. nombre_usuario es la clave natural con la
--    que se referencian historial, calificacion, favorito, seguir y playlists.
-- ----------------------------------------------------------------------------
CREATE TABLE oyente (
    id_usuario_oyente INT          NOT NULL,
    nombre_usuario    VARCHAR(50)  NOT NULL,
    fecha_nacimiento  DATE         NOT NULL,
    sexo              VARCHAR(20)  NOT NULL,
    CONSTRAINT pk_oyente PRIMARY KEY (id_usuario_oyente),
    CONSTRAINT fk_oyente_usuario FOREIGN KEY (id_usuario_oyente)
        REFERENCES usuario (id_usuario) ON DELETE CASCADE,
    CONSTRAINT uq_oyente_nombre_usuario UNIQUE (nombre_usuario)
);

-- ----------------------------------------------------------------------------
-- 3. Disquera: subclase de usuario con datos comerciales publicos.
-- ----------------------------------------------------------------------------
CREATE TABLE disquera (
    id_usuario_disquera INT          NOT NULL,
    nombre_disquera     VARCHAR(100) NOT NULL,
    pais_sede           VARCHAR(60)  NOT NULL,
    correo_contacto     VARCHAR(120) NOT NULL,
    CONSTRAINT pk_disquera PRIMARY KEY (id_usuario_disquera),
    CONSTRAINT fk_disquera_usuario FOREIGN KEY (id_usuario_disquera)
        REFERENCES usuario (id_usuario) ON DELETE CASCADE,
    CONSTRAINT uq_disquera_nombre UNIQUE (nombre_disquera)
);

-- ----------------------------------------------------------------------------
-- 4. Artista: subclase de usuario. id_usuario_disquera opcional
--    (NULL = independiente). Extras web: biografia, pais_origen, foto_url,
--    jamendo_id UNIQUE (clave de sincronizacion Jamendo).
-- ----------------------------------------------------------------------------
CREATE TABLE artista (
    id_usuario_artista    INTEGER      NOT NULL,
    nombre_artista        VARCHAR(100) NOT NULL,
    tipo_artista          VARCHAR(40)  NOT NULL,
    id_usuario_disquera   INTEGER,
    biografia             VARCHAR(500),
    pais_origen           VARCHAR(60),
    foto_url              VARCHAR(512),
    jamendo_id            BIGINT,
    CONSTRAINT pk_artista PRIMARY KEY (id_usuario_artista),
    CONSTRAINT fk_artista_usuario FOREIGN KEY (id_usuario_artista)
        REFERENCES usuario (id_usuario) ON DELETE CASCADE,
    CONSTRAINT fk_artista_disquera FOREIGN KEY (id_usuario_disquera)
        REFERENCES disquera (id_usuario_disquera),
    CONSTRAINT uq_artista_nombre UNIQUE (nombre_artista),
    CONSTRAINT uq_artista_jamendo UNIQUE (jamendo_id),
    CONSTRAINT ck_artista_tipo CHECK (tipo_artista IN ('INDEPENDIENTE', 'VINCULADO'))
);

-- ----------------------------------------------------------------------------
-- 5. Genero: catalogo. Sin descripcion (no se utiliza).
-- ----------------------------------------------------------------------------
CREATE TABLE genero (
    id_genero     INTEGER     NOT NULL,
    nombre_genero VARCHAR(50) NOT NULL,
    CONSTRAINT pk_genero PRIMARY KEY (id_genero),
    CONSTRAINT uq_genero_nombre UNIQUE (nombre_genero)
);

-- ----------------------------------------------------------------------------
-- 6. Album: pertenece a un artista. Sin duracion almacenada (se calcula por
--    SUMA de duracion_segundos), sin id_disquera ni tipo_produccion.
--    Extras web: portada_url, jamendo_id UNIQUE.
-- ----------------------------------------------------------------------------
CREATE TABLE album (
    id_album           INTEGER      NOT NULL,
    titulo_album       VARCHAR(120) NOT NULL,
    anio_lanzamiento   INTEGER      NOT NULL,
    id_usuario_artista INTEGER      NOT NULL,
    portada_url        VARCHAR(512),
    jamendo_id         BIGINT,
    CONSTRAINT pk_album PRIMARY KEY (id_album),
    CONSTRAINT fk_album_artista FOREIGN KEY (id_usuario_artista)
        REFERENCES artista (id_usuario_artista),
    CONSTRAINT uq_album_titulo UNIQUE (id_usuario_artista, titulo_album, anio_lanzamiento),
    CONSTRAINT uq_album_jamendo UNIQUE (jamendo_id),
    CONSTRAINT ck_album_anio CHECK (anio_lanzamiento BETWEEN 1900 AND 2100)
);

-- ----------------------------------------------------------------------------
-- 7. Cancion: PK local entera + jamendo_id UNIQUE de sincronizacion.
--    Genero UNICO obligatorio por FK directa (id_genero). Extras web
--    necesarios para reproducir/mostrar: ruta_archivo_audio, portada_url,
--    licencia_url, num_pista, es_explicita.
-- ----------------------------------------------------------------------------
CREATE TABLE cancion (
    id_cancion         INTEGER      NOT NULL,
    jamendo_id         BIGINT,
    titulo_cancion     VARCHAR(150) NOT NULL,
    duracion_segundos  INTEGER      NOT NULL,
    id_album           INTEGER,
    id_genero          INTEGER      NOT NULL,
    ruta_archivo_audio VARCHAR(500) NOT NULL,
    portada_url        VARCHAR(512),
    licencia_url       VARCHAR(512),
    num_pista          INTEGER,
    es_explicita       BOOLEAN      NOT NULL DEFAULT FALSE,
    CONSTRAINT pk_cancion PRIMARY KEY (id_cancion),
    CONSTRAINT fk_cancion_album FOREIGN KEY (id_album)
        REFERENCES album (id_album),
    CONSTRAINT fk_cancion_id_genero FOREIGN KEY (id_genero)
        REFERENCES genero (id_genero),
    CONSTRAINT uq_cancion_jamendo UNIQUE (jamendo_id),
    CONSTRAINT ck_cancion_duracion CHECK (duracion_segundos > 0),
    CONSTRAINT ck_cancion_pista CHECK (num_pista IS NULL OR num_pista > 0)
);

-- ----------------------------------------------------------------------------
-- 8. Cancion-Artista: M:N de autoria. Sin rol: el artista principal de una
--    cancion es, deterministicamente, el de menor id_usuario_artista
--    registrado en esta tabla. El disparador de 05 impide retirar al
--    ultimo autor de una cancion.
-- ----------------------------------------------------------------------------
CREATE TABLE cancion_artista (
    id_cancion         INTEGER NOT NULL,
    id_usuario_artista INTEGER NOT NULL,
    CONSTRAINT pk_cancion_artista PRIMARY KEY (id_cancion, id_usuario_artista),
    CONSTRAINT fk_ca_cancion FOREIGN KEY (id_cancion)
        REFERENCES cancion (id_cancion) ON DELETE CASCADE,
    CONSTRAINT fk_ca_artista FOREIGN KEY (id_usuario_artista)
        REFERENCES artista (id_usuario_artista)
);

-- ----------------------------------------------------------------------------
-- 9. Playlist creada por un oyente, referenciada por nombre_usuario.
-- ----------------------------------------------------------------------------
CREATE TABLE playlist (
    id_playlist     INTEGER      NOT NULL,
    nombre_playlist VARCHAR(100) NOT NULL,
    fecha_creacion  DATE         NOT NULL,
    es_publica      BOOLEAN      NOT NULL DEFAULT TRUE,
    nombre_usuario  VARCHAR(50)  NOT NULL,
    CONSTRAINT pk_playlist PRIMARY KEY (id_playlist),
    CONSTRAINT fk_playlist_oyente FOREIGN KEY (nombre_usuario)
        REFERENCES oyente (nombre_usuario) ON DELETE CASCADE,
    CONSTRAINT uq_playlist_nombre UNIQUE (nombre_usuario, nombre_playlist)
);

-- ----------------------------------------------------------------------------
-- 10. Playlist-Cancion: M:N sin atributos extra. La PK impide repetir una
--     cancion en la misma playlist.
-- ----------------------------------------------------------------------------
CREATE TABLE playlist_cancion (
    id_playlist INTEGER NOT NULL,
    id_cancion  INTEGER NOT NULL,
    CONSTRAINT pk_playlist_cancion PRIMARY KEY (id_playlist, id_cancion),
    CONSTRAINT fk_pc_playlist FOREIGN KEY (id_playlist)
        REFERENCES playlist (id_playlist) ON DELETE CASCADE,
    CONSTRAINT fk_pc_cancion FOREIGN KEY (id_cancion)
        REFERENCES cancion (id_cancion)
);

-- ----------------------------------------------------------------------------
-- 11. Historial de reproduccion: PK oyente+cancion+instante.
--     CHECK basico >= 0; el disparador de 05 valida ademas
--     segundos_escuchados <= duracion_segundos de la cancion.
-- ----------------------------------------------------------------------------
CREATE TABLE historial_reproduccion (
    nombre_usuario            VARCHAR(50)  NOT NULL,
    id_cancion                INTEGER      NOT NULL,
    fecha_hora_reproduccion   TIMESTAMP(6) NOT NULL,
    segundos_escuchados       INTEGER      NOT NULL,
    CONSTRAINT pk_historial_reproduccion
        PRIMARY KEY (nombre_usuario, id_cancion, fecha_hora_reproduccion),
    CONSTRAINT fk_hist_oyente FOREIGN KEY (nombre_usuario)
        REFERENCES oyente (nombre_usuario),
    CONSTRAINT fk_hist_cancion FOREIGN KEY (id_cancion)
        REFERENCES cancion (id_cancion),
    CONSTRAINT ck_hist_segundos CHECK (segundos_escuchados >= 0)
);

-- ----------------------------------------------------------------------------
-- 12. Calificacion: definicion unica del modelo relacional. Una sola
--     columna calificacion 1..5. El disparador de 05 exige historial previo
--     del oyente; el de auditoria registra cada cambio.
-- ----------------------------------------------------------------------------
CREATE TABLE calificacion (
    nombre_usuario     VARCHAR(50)  NOT NULL,
    id_cancion         INTEGER      NOT NULL,
    calificacion       TINYINT      NOT NULL,
    fecha_calificacion TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_calificacion PRIMARY KEY (nombre_usuario, id_cancion),
    CONSTRAINT fk_cal_oyente FOREIGN KEY (nombre_usuario)
        REFERENCES oyente (nombre_usuario) ON DELETE CASCADE,
    CONSTRAINT fk_cal_cancion FOREIGN KEY (id_cancion)
        REFERENCES cancion (id_cancion) ON DELETE CASCADE,
    CONSTRAINT ck_cal_calificacion CHECK (calificacion BETWEEN 1 AND 5)
);

-- ----------------------------------------------------------------------------
-- 13. Favorito: tabla propia de canciones marcadas por un oyente
--     (sustituye a la antigua playlist del sistema).
-- ----------------------------------------------------------------------------
CREATE TABLE favorito (
    nombre_usuario VARCHAR(50) NOT NULL,
    id_cancion     INTEGER     NOT NULL,
    CONSTRAINT pk_favorito PRIMARY KEY (nombre_usuario, id_cancion),
    CONSTRAINT fk_fav_oyente FOREIGN KEY (nombre_usuario)
        REFERENCES oyente (nombre_usuario) ON DELETE CASCADE,
    CONSTRAINT fk_fav_cancion FOREIGN KEY (id_cancion)
        REFERENCES cancion (id_cancion) ON DELETE CASCADE
);

-- ----------------------------------------------------------------------------
-- 14. Seguir artista: toggle oyente-artista sin duplicados.
-- ----------------------------------------------------------------------------
CREATE TABLE seguir (
    nombre_usuario     VARCHAR(50) NOT NULL,
    id_usuario_artista INTEGER     NOT NULL,
    CONSTRAINT pk_seguir PRIMARY KEY (nombre_usuario, id_usuario_artista),
    CONSTRAINT fk_seg_oyente FOREIGN KEY (nombre_usuario)
        REFERENCES oyente (nombre_usuario) ON DELETE CASCADE,
    CONSTRAINT fk_seg_artista FOREIGN KEY (id_usuario_artista)
        REFERENCES artista (id_usuario_artista) ON DELETE CASCADE
);

-- ----------------------------------------------------------------------------
-- 15. Auditoria de calificaciones (RN-13): SIN FK hacia calificacion a
--     proposito, para que el registro sobreviva al borrado de la nota.
--     Unica excepcion AUTO_INCREMENT del esquema.
-- ----------------------------------------------------------------------------
CREATE TABLE auditoria_calificacion (
    id_auditoria          BIGINT       NOT NULL AUTO_INCREMENT,
    nombre_usuario        VARCHAR(50)  NOT NULL,
    id_cancion            INTEGER      NOT NULL,
    calificacion_anterior TINYINT,
    calificacion_nueva    TINYINT,
    usuario_bd            VARCHAR(120) NOT NULL,
    fecha_hora_cambio     TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_auditoria_calificacion PRIMARY KEY (id_auditoria)
);

-- ----------------------------------------------------------------------------
-- Indices de apoyo para consultas analiticas y busquedas de la interfaz.
-- (jamendo_id ya esta indexado por su UNIQUE.)
-- ----------------------------------------------------------------------------
CREATE INDEX ix_hist_fecha          ON historial_reproduccion (fecha_hora_reproduccion);
CREATE INDEX ix_hist_cancion        ON historial_reproduccion (id_cancion);
CREATE INDEX ix_cancion_album       ON cancion (id_album);
CREATE INDEX ix_cancion_id_genero   ON cancion (id_genero);
CREATE INDEX ix_ca_artista          ON cancion_artista (id_usuario_artista);
CREATE INDEX ix_album_artista       ON album (id_usuario_artista);
CREATE INDEX ix_playlist_usuario    ON playlist (nombre_usuario);
CREATE INDEX ix_artista_disquera    ON artista (id_usuario_disquera);
CREATE INDEX ix_pc_cancion          ON playlist_cancion (id_cancion);
CREATE INDEX ix_calificacion_cancion ON calificacion (id_cancion);
CREATE INDEX ix_favorito_cancion    ON favorito (id_cancion);
CREATE INDEX ix_seguir_id_artista   ON seguir (id_usuario_artista);
CREATE INDEX ix_auditoria_cancion   ON auditoria_calificacion (id_cancion);
CREATE INDEX ix_auditoria_usuario   ON auditoria_calificacion (nombre_usuario);
