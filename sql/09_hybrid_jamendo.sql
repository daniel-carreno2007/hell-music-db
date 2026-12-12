-- ============================================================================
-- Proyecto : Hell Music
-- Archivo  : 09_hybrid_jamendo.sql
-- Contenido: Version hibrida: generos normalizados, identidad Jamendo
--            (jamendo_id), calificaciones con auditoria, seguir artista,
--            favoritos como playlist del sistema (Me gusta).
-- Motor    : MySQL 8.0+
-- Nota     : Orden posterior a 08_web_detalle.sql. Idempotente: se puede
--            reejecutar sin riesgo sobre una BD existente o una instalacion
--            fresca 01 -> 09. Adaptaciones al esquema real de 01_schema.sql:
--              * genero y cancion_genero (M:N) ya existen: se conservan; el
--                genero principal de una cancion es el de menor id_genero
--                registrado en cancion_genero.
--              * calificacion ya existe con la columna `valor` (01_schema.sql:
--                valor INTEGER CHECK 1..5). Esta migracion agrega `puntaje`
--                TINYINT NOT NULL CHECK 1..5, lo backfillea desde `valor` y la
--                aplicacion escribe ambas columnas con el mismo valor.
--                Orden de instalacion: 06_tests.sql va ANTES de 09; desde 09
--                en adelante los INSERT deben incluir `puntaje`.
--              * Las PK locales no cambian ni pasan a AUTO_INCREMENT; los
--                inserts nuevos calculan MAX(id)+1 en la aplicacion.
--            Jamendo es clave externa de sincronizacion (jamendo_id UNIQUE);
--            en cancion se complementa con proveedor='JAMENDO' e
--            id_externo=CAST(jamendo_id AS CHAR), que ya tienen UNIQUE en 01.
-- ============================================================================

USE hell_music;
SET NAMES utf8mb4;

-- ----------------------------------------------------------------------------
-- 1. Genero normalizado (ya existe en 01; se asegura) + genero por defecto.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS genero (
    id_genero     INTEGER      NOT NULL,
    nombre_genero VARCHAR(50)  NOT NULL,
    descripcion   VARCHAR(300),
    CONSTRAINT pk_genero PRIMARY KEY (id_genero),
    CONSTRAINT uq_genero_nombre UNIQUE (nombre_genero)
);

CREATE TABLE IF NOT EXISTS cancion_genero (
    id_cancion INTEGER NOT NULL,
    id_genero  INTEGER NOT NULL,
    CONSTRAINT pk_cancion_genero PRIMARY KEY (id_cancion, id_genero),
    CONSTRAINT fk_cg_cancion FOREIGN KEY (id_cancion)
        REFERENCES cancion (id_cancion) ON DELETE CASCADE,
    CONSTRAINT fk_cg_genero FOREIGN KEY (id_genero)
        REFERENCES genero (id_genero)
);

SET @nuevo_id_genero = (SELECT COALESCE(MAX(id_genero), 0) + 1 FROM genero);
INSERT IGNORE INTO genero (id_genero, nombre_genero, descripcion)
VALUES (@nuevo_id_genero, 'Sin género',
        'Género asignado cuando no se conoce el género de la canción');

SET @id_sin_genero = (
    SELECT id_genero FROM genero WHERE nombre_genero = 'Sin género' LIMIT 1
);

-- Canciones sin ningun genero registrado quedan cubiertas por el defecto.
-- No se fuerza NOT NULL adicional: en el modelo M:N la cobertura es una
-- fila en cancion_genero por cancion, garantizada por este backfill.
INSERT IGNORE INTO cancion_genero (id_cancion, id_genero)
SELECT c.id_cancion, @id_sin_genero
FROM cancion c
LEFT JOIN cancion_genero cg ON cg.id_cancion = c.id_cancion
WHERE cg.id_cancion IS NULL AND @id_sin_genero IS NOT NULL;

-- ----------------------------------------------------------------------------
-- 2. jamendo_id en artista, album y cancion (si falta). UNIQUE = upsert.
-- ----------------------------------------------------------------------------
SET @sql = (
    SELECT IF(COUNT(*) = 0,
        'ALTER TABLE artista ADD COLUMN jamendo_id BIGINT NULL UNIQUE',
        'SELECT 1')
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'artista'
      AND COLUMN_NAME = 'jamendo_id'
);
PREPARE stmt_09 FROM @sql; EXECUTE stmt_09; DEALLOCATE PREPARE stmt_09;

SET @sql = (
    SELECT IF(COUNT(*) = 0,
        'ALTER TABLE album ADD COLUMN jamendo_id BIGINT NULL UNIQUE',
        'SELECT 1')
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'album'
      AND COLUMN_NAME = 'jamendo_id'
);
PREPARE stmt_09 FROM @sql; EXECUTE stmt_09; DEALLOCATE PREPARE stmt_09;

SET @sql = (
    SELECT IF(COUNT(*) = 0,
        'ALTER TABLE cancion ADD COLUMN jamendo_id BIGINT NULL UNIQUE',
        'SELECT 1')
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'cancion'
      AND COLUMN_NAME = 'jamendo_id'
);
PREPARE stmt_09 FROM @sql; EXECUTE stmt_09; DEALLOCATE PREPARE stmt_09;

-- ----------------------------------------------------------------------------
-- 3. Foto de artista, licencia y portada propia de cancion (si faltan).
--    album.portada_url (VARCHAR(255) en 01) se amplia a 512 para las URL
--    del proveedor sin truncarlas.
-- ----------------------------------------------------------------------------
SET @sql = (
    SELECT IF(COUNT(*) = 0,
        'ALTER TABLE artista ADD COLUMN foto_url VARCHAR(512) NULL',
        'SELECT 1')
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'artista'
      AND COLUMN_NAME = 'foto_url'
);
PREPARE stmt_09 FROM @sql; EXECUTE stmt_09; DEALLOCATE PREPARE stmt_09;

SET @sql = (
    SELECT IF(COUNT(*) = 0,
        'ALTER TABLE cancion ADD COLUMN licencia_url VARCHAR(512) NULL',
        'SELECT 1')
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'cancion'
      AND COLUMN_NAME = 'licencia_url'
);
PREPARE stmt_09 FROM @sql; EXECUTE stmt_09; DEALLOCATE PREPARE stmt_09;

SET @sql = (
    SELECT IF(COUNT(*) = 0,
        'ALTER TABLE cancion ADD COLUMN portada_url VARCHAR(512) NULL',
        'SELECT 1')
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'cancion'
      AND COLUMN_NAME = 'portada_url'
);
PREPARE stmt_09 FROM @sql; EXECUTE stmt_09; DEALLOCATE PREPARE stmt_09;

SET @largo_portada = (
    SELECT COALESCE(MAX(CHARACTER_MAXIMUM_LENGTH), 512)
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'album'
      AND COLUMN_NAME = 'portada_url'
);
SET @sql = IF(@largo_portada < 512,
    'ALTER TABLE album MODIFY COLUMN portada_url VARCHAR(512) NULL',
    'SELECT 1');
PREPARE stmt_09 FROM @sql; EXECUTE stmt_09; DEALLOCATE PREPARE stmt_09;

-- ----------------------------------------------------------------------------
-- 4. Artista-disquera: artista.id_disquera nullable (independientes = NULL).
-- ----------------------------------------------------------------------------
SET @sql = (
    SELECT IF(COUNT(*) = 0,
        'ALTER TABLE artista ADD COLUMN id_disquera INTEGER NULL',
        'SELECT 1')
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'artista'
      AND COLUMN_NAME = 'id_disquera'
);
PREPARE stmt_09 FROM @sql; EXECUTE stmt_09; DEALLOCATE PREPARE stmt_09;

SET @existe_fk = (
    SELECT COUNT(*) FROM information_schema.TABLE_CONSTRAINTS
    WHERE CONSTRAINT_SCHEMA = DATABASE() AND TABLE_NAME = 'artista'
      AND CONSTRAINT_NAME = 'fk_artista_disquera'
);
SET @sql = IF(@existe_fk = 0,
    'ALTER TABLE artista ADD CONSTRAINT fk_artista_disquera FOREIGN KEY (id_disquera) REFERENCES disquera (id_usuario)',
    'SELECT 1');
PREPARE stmt_09 FROM @sql; EXECUTE stmt_09; DEALLOCATE PREPARE stmt_09;

-- ----------------------------------------------------------------------------
-- 5. Calificacion: asegura la tabla y agrega `puntaje` (1..5) si falta.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS calificacion (
    id_oyente          INTEGER     NOT NULL,
    id_cancion         INTEGER     NOT NULL,
    puntaje            TINYINT     NOT NULL,
    valor              INTEGER     NOT NULL,
    fecha_calificacion DATE        NOT NULL,
    CONSTRAINT pk_calificacion PRIMARY KEY (id_oyente, id_cancion),
    CONSTRAINT fk_cal_oyente FOREIGN KEY (id_oyente)
        REFERENCES oyente (id_usuario) ON DELETE CASCADE,
    CONSTRAINT fk_cal_cancion FOREIGN KEY (id_cancion)
        REFERENCES cancion (id_cancion) ON DELETE CASCADE,
    CONSTRAINT ck_cal_valor CHECK (valor BETWEEN 1 AND 5),
    CONSTRAINT ck_cal_puntaje CHECK (puntaje BETWEEN 1 AND 5)
);

SET @sql = (
    SELECT IF(COUNT(*) = 0,
        'ALTER TABLE calificacion ADD COLUMN puntaje TINYINT NULL',
        'SELECT 1')
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'calificacion'
      AND COLUMN_NAME = 'puntaje'
);
PREPARE stmt_09 FROM @sql; EXECUTE stmt_09; DEALLOCATE PREPARE stmt_09;

UPDATE calificacion SET puntaje = valor WHERE puntaje IS NULL;
ALTER TABLE calificacion MODIFY COLUMN puntaje TINYINT NOT NULL;

SET @existe_ck = (
    SELECT COUNT(*) FROM information_schema.TABLE_CONSTRAINTS
    WHERE CONSTRAINT_SCHEMA = DATABASE() AND TABLE_NAME = 'calificacion'
      AND CONSTRAINT_NAME = 'ck_cal_puntaje'
);
SET @sql = IF(@existe_ck = 0,
    'ALTER TABLE calificacion ADD CONSTRAINT ck_cal_puntaje CHECK (puntaje BETWEEN 1 AND 5)',
    'SELECT 1');
PREPARE stmt_09 FROM @sql; EXECUTE stmt_09; DEALLOCATE PREPARE stmt_09;

-- ----------------------------------------------------------------------------
-- 6. Auditoria ligera de calificaciones (sin FK a calificacion: sobrevive
--    al borrado de la calificacion) + trigger BEFORE UPDATE.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS auditoria_calificacion (
    id_auditoria       BIGINT      NOT NULL AUTO_INCREMENT,
    id_oyente          INTEGER     NOT NULL,
    id_cancion         INTEGER     NOT NULL,
    puntaje_anterior   TINYINT     NULL,
    puntaje_nuevo      TINYINT     NULL,
    usuario_bd         VARCHAR(120) NOT NULL,
    fecha_auditoria    TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_auditoria_calificacion PRIMARY KEY (id_auditoria),
    INDEX ix_auditoria_cal_cancion (id_cancion),
    INDEX ix_auditoria_cal_oyente (id_oyente)
);

DROP TRIGGER IF EXISTS trg_calificacion_auditoria_update;
DELIMITER $$
CREATE TRIGGER trg_calificacion_auditoria_update
BEFORE UPDATE ON calificacion
FOR EACH ROW
BEGIN
    IF OLD.puntaje IS NOT NULL AND NEW.puntaje <> OLD.puntaje THEN
        INSERT INTO auditoria_calificacion
            (id_oyente, id_cancion, puntaje_anterior, puntaje_nuevo, usuario_bd)
        VALUES
            (OLD.id_oyente, OLD.id_cancion, OLD.puntaje, NEW.puntaje, CURRENT_USER());
    END IF;
END$$
DELIMITER ;

-- ----------------------------------------------------------------------------
-- 7. Seguir artista (oyente <-> artista).
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS seguir_artista (
    id_oyente         INTEGER   NOT NULL,
    id_artista        INTEGER   NOT NULL,
    fecha_seguimiento TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_seguir_artista PRIMARY KEY (id_oyente, id_artista),
    CONSTRAINT fk_seg_oyente FOREIGN KEY (id_oyente)
        REFERENCES oyente (id_usuario) ON DELETE CASCADE,
    CONSTRAINT fk_seg_artista FOREIGN KEY (id_artista)
        REFERENCES artista (id_usuario) ON DELETE CASCADE,
    INDEX ix_seguir_artista_artista (id_artista)
);

-- ----------------------------------------------------------------------------
-- 8. Favoritos como playlist del sistema ("Me gusta", una por oyente,
--    garantizada por get-or-create en la aplicacion, sin indices parciales).
-- ----------------------------------------------------------------------------
SET @sql = (
    SELECT IF(COUNT(*) = 0,
        'ALTER TABLE playlist ADD COLUMN es_favoritos BOOLEAN NOT NULL DEFAULT FALSE',
        'SELECT 1')
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'playlist'
      AND COLUMN_NAME = 'es_favoritos'
);
PREPARE stmt_09 FROM @sql; EXECUTE stmt_09; DEALLOCATE PREPARE stmt_09;

-- En 01 fecha_agregado es DATE NOT NULL sin default; pasa a TIMESTAMP con
-- DEFAULT CURRENT_TIMESTAMP para inserts sin fecha explicita (las fechas
-- DATE existentes se convierten a medianoche del mismo dia).
SET @tipo_fecha = (
    SELECT DATA_TYPE FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'playlist_cancion'
      AND COLUMN_NAME = 'fecha_agregado'
);
SET @sql = IF(@tipo_fecha <> 'timestamp',
    'ALTER TABLE playlist_cancion MODIFY COLUMN fecha_agregado TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP',
    'SELECT 1');
PREPARE stmt_09 FROM @sql; EXECUTE stmt_09; DEALLOCATE PREPARE stmt_09;

-- ----------------------------------------------------------------------------
-- 9. Indices de apoyo (los de jamendo_id los aporta el UNIQUE; genero y
--    calificacion por cancion ya existen en 01).
-- ----------------------------------------------------------------------------
SET @idx = (
    SELECT COUNT(*) FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'playlist'
      AND INDEX_NAME = 'ix_playlist_favoritos'
);
SET @sql = IF(@idx = 0,
    'CREATE INDEX ix_playlist_favoritos ON playlist (id_oyente, es_favoritos)',
    'SELECT 1');
PREPARE stmt_09 FROM @sql; EXECUTE stmt_09; DEALLOCATE PREPARE stmt_09;

SET @idx = (
    SELECT COUNT(*) FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'artista'
      AND INDEX_NAME = 'ix_artista_disquera'
);
SET @sql = IF(@idx = 0,
    'CREATE INDEX ix_artista_disquera ON artista (id_disquera)',
    'SELECT 1');
PREPARE stmt_09 FROM @sql; EXECUTE stmt_09; DEALLOCATE PREPARE stmt_09;
