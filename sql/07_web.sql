-- ============================================================================
-- Proyecto : Hell Music
-- Archivo  : 07_web.sql
-- Contenido: Migracion para el reproductor web minimalista
-- Motor    : MySQL 8.0+
-- Nota     : Este script es idempotente: puede ejecutarse varias veces.
--
-- Credenciales de demostracion:
--   Administrador : admin@hellmusic.demo  / admin123  (usuario 14)
--   Oyente        : oyente@hellmusic.demo / oyente123 (usuario 15)
--
-- Los archivos /static/audio/demo_*.wav son clips de demostracion generados
-- localmente. En produccion, ruta_archivo_audio puede apuntar a las URL reales
-- del proveedor (Jamendo, Audius o audio propio) sin cambiar la aplicacion.
-- ============================================================================

USE hell_music;

-- ----------------------------------------------------------------------------
-- 1. Agregar usuario.es_admin solo si no existe.
--    Se usa information_schema + PREPARE para que la migracion sea segura de
--    reejecutar en MySQL 8.0 (que no soporta ADD COLUMN IF NOT EXISTS).
-- ----------------------------------------------------------------------------
SET @agregar_es_admin = (
    SELECT IF(
        COUNT(*) = 0,
        'ALTER TABLE usuario ADD COLUMN es_admin BOOLEAN NOT NULL DEFAULT FALSE',
        'SELECT 1'
    )
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE()
      AND TABLE_NAME = 'usuario'
      AND COLUMN_NAME = 'es_admin'
);

PREPARE stmt_es_admin FROM @agregar_es_admin;
EXECUTE stmt_es_admin;
DEALLOCATE PREPARE stmt_es_admin;

-- ----------------------------------------------------------------------------
-- 2. Precision de microsegundos en la PK de reproduccion.
--    NOW(6) necesita TIMESTAMP(6); la operacion es idempotente.
-- ----------------------------------------------------------------------------
ALTER TABLE reproduccion
    MODIFY fecha_hora_reproduccion TIMESTAMP(6) NOT NULL;

-- ----------------------------------------------------------------------------
-- 3. Credenciales con hash real (PBKDF2-SHA256 generado con Werkzeug).
--    No se modifican nombre_usuario ni oyente.apodo_publico.
-- ----------------------------------------------------------------------------
UPDATE usuario
SET correo = 'admin@hellmusic.demo',
    contrasena_hash = 'pbkdf2:sha256:1000000$TCcs9d6qRZFwqWzg$8b793035b361e76aaae793c15f9bfefa7d83d0a09c11e3d007e0bcf80d301b1d',
    es_admin = TRUE
WHERE id_usuario = 14;

UPDATE usuario
SET correo = 'oyente@hellmusic.demo',
    contrasena_hash = 'pbkdf2:sha256:1000000$4wrb3RUnDcF3xr5n$2d6e9495f1598f0c93802daf462722d8b60ca2982d2d32c64a6ebad080996417',
    es_admin = FALSE
WHERE id_usuario = 15;

-- ----------------------------------------------------------------------------
-- 4. Audio de demostracion: cinco clips rotan entre las 200 canciones.
--    Reemplace estas rutas por las URL reales cuando exista el audio licenciado.
-- ----------------------------------------------------------------------------
UPDATE cancion
SET ruta_archivo_audio = CONCAT(
    '/static/audio/demo_',
    ((id_cancion - 1) % 5) + 1,
    '.wav'
);
