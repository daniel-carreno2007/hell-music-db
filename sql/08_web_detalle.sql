-- ============================================================================
-- Proyecto : Hell Music
-- Archivo  : 08_web_detalle.sql
-- Contenido: Migracion para vistas de detalle: ampliar CHECK ck_rep_origen
--            con ARTISTA y USUARIO (idempotente).
-- Motor    : MySQL 8.0+
-- Nota     : Se puede reejecutar sin riesgo. Si el CHECK ya incluye
--            ARTISTA y USUARIO, no hace nada.
-- ============================================================================

USE hell_music;

-- ----------------------------------------------------------------------------
-- 1. Detectar si el CHECK ck_rep_origen existe en la tabla reproduccion.
-- ----------------------------------------------------------------------------
SET @constraint_exists = (
    SELECT COUNT(*)
    FROM information_schema.TABLE_CONSTRAINTS
    WHERE CONSTRAINT_SCHEMA = DATABASE()
      AND TABLE_NAME = 'reproduccion'
      AND CONSTRAINT_NAME = 'ck_rep_origen'
);

-- ----------------------------------------------------------------------------
-- 2. Detectar si el CHECK ya cubre ARTISTA y USUARIO.
-- ----------------------------------------------------------------------------
SET @has_artista = (
    SELECT COUNT(*)
    FROM information_schema.CHECK_CONSTRAINTS cc
    JOIN information_schema.TABLE_CONSTRAINTS tc
      ON tc.CONSTRAINT_NAME = cc.CONSTRAINT_NAME
     AND tc.CONSTRAINT_SCHEMA = cc.CONSTRAINT_SCHEMA
    WHERE tc.CONSTRAINT_SCHEMA = DATABASE()
      AND tc.TABLE_NAME = 'reproduccion'
      AND cc.CONSTRAINT_NAME = 'ck_rep_origen'
      AND cc.CHECK_CLAUSE LIKE '%ARTISTA%'
);

SET @has_usuario = (
    SELECT COUNT(*)
    FROM information_schema.CHECK_CONSTRAINTS cc
    JOIN information_schema.TABLE_CONSTRAINTS tc
      ON tc.CONSTRAINT_NAME = cc.CONSTRAINT_NAME
     AND tc.CONSTRAINT_SCHEMA = cc.CONSTRAINT_SCHEMA
    WHERE tc.CONSTRAINT_SCHEMA = DATABASE()
      AND tc.TABLE_NAME = 'reproduccion'
      AND cc.CONSTRAINT_NAME = 'ck_rep_origen'
      AND cc.CHECK_CLAUSE LIKE '%USUARIO%'
);

-- ----------------------------------------------------------------------------
-- 3. Solo reconstruir el CHECK si falta al menos uno de los nuevos valores.
--    MySQL 8.0 no soporta ALTER TABLE ... MODIFY CHECK, por lo que se
--    drop y se re-add con el dominio completo.
-- ----------------------------------------------------------------------------
SET @necesita_actualizacion = IF(
    @constraint_exists > 0 AND (@has_artista = 0 OR @has_usuario = 0),
    1,
    0
);

SET @sql = IF(
    @necesita_actualizacion = 1,
    'ALTER TABLE reproduccion DROP CHECK ck_rep_origen, ADD CONSTRAINT ck_rep_origen CHECK (origen IN (''PLAYLIST'', ''RECOMENDACION'', ''BUSQUEDA'', ''ALBUM'', ''OTRO'', ''ARTISTA'', ''USUARIO''))',
    'SELECT 1'
);

PREPARE stmt_ck_origen FROM @sql;
EXECUTE stmt_ck_origen;
DEALLOCATE PREPARE stmt_ck_origen;
