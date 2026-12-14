-- ============================================================================
-- Proyecto : Hell Music (entrega final)
-- Archivo  : 05_programacion.sql
-- Contenido: Programacion almacenada DESPUES de la carga de datos
--            (02_dml_datos.sql): 2 procedimientos, 1 funcion y 7 disparadores.
--            Todos los objetos usan DROP ... IF EXISTS (re-ejecutable).
-- Motor    : MySQL 8.0+ / MariaDB 10.5+
-- Objetos:
--   SP  sp_registrar_oyente(p_correo, p_nombre, p_contrasena_hash, p_pais,
--        p_nombre_usuario, p_sexo, p_fecha_nacimiento) (RF-01/RN-01)
--   SP  sp_registrar_cancion_con_autor(... p_id_genero ...) (RF-02/RF-03/RN-04)
--   FN  fn_recomendar_cancion(p_nombre_usuario) (RF-07/RN-11)
--   TRG trg_calificacion_bi / _bu         (RF-05/RN-08: exige historial previo)
--   TRG trg_historial_bi / _bu            (RF-06/RN-10: 0 <= segundos <= duracion)
--   TRG trg_calificacion_au               (RF-09/RN-13: auditoria tras UPDATE)
--   TRG trg_cancion_artista_bd / _bu      (RN-04: conserva el ultimo autor)
-- Sin disparadores de duracion de album (RN-12: calculada por SUMA).
-- Limitacion MySQL: ON DELETE CASCADE no dispara triggers; borrar una
-- cancion elimina sus filas de cancion_artista sin pasar por el guard.
-- ============================================================================

USE hell_music;
SET NAMES utf8mb4;
DELIMITER //

-- ----------------------------------------------------------------------------
-- SP: sp_registrar_oyente -- RF-01 / RN-01
-- Inserta USUARIO y su fila OYENTE (referenciada por nombre_usuario) en una
-- sola transaccion: si falla la segunda insercion, no queda cuenta huerfana.
-- El id local se calcula como MAX(id_usuario)+1 (convencion del proyecto,
-- sin AUTO_INCREMENT en usuario). La contrasena llega ya hasheada.
-- ----------------------------------------------------------------------------
DROP PROCEDURE IF EXISTS sp_registrar_oyente //
CREATE PROCEDURE sp_registrar_oyente(
    IN p_correo            VARCHAR(120),
    IN p_nombre            VARCHAR(50),
    IN p_contrasena_hash   VARCHAR(255),
    IN p_pais              VARCHAR(60),
    IN p_nombre_usuario    VARCHAR(50),
    IN p_sexo              VARCHAR(20),
    IN p_fecha_nacimiento  DATE
)
BEGIN
    DECLARE v_id INT;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;
    START TRANSACTION;
    SELECT COALESCE(MAX(id_usuario), 0) + 1 INTO v_id FROM usuario;
    INSERT INTO usuario (id_usuario, correo, nombre, fecha_registro, pais,
                         contrasena_hash, activo, es_admin)
    VALUES (v_id, p_correo, p_nombre, CURDATE(), p_pais,
            p_contrasena_hash, TRUE, FALSE);
    INSERT INTO oyente (id_usuario_oyente, nombre_usuario, fecha_nacimiento, sexo)
    VALUES (v_id, p_nombre_usuario, p_fecha_nacimiento, p_sexo);
    COMMIT;
END //

-- ----------------------------------------------------------------------------
-- SP: sp_registrar_cancion_con_autor -- RF-02 / RF-03 / RN-04
-- Inserta CANCION (con su genero directo obligatorio) y su fila
-- CANCION_ARTISTA atomicamente, garantizando la participacion total de
-- toda cancion (al menos un autor). p_id_album/p_num_pista pueden ser NULL
-- (sencillo suelto). Los CHECK/FK del DDL validan duracion, pista, album
-- y genero.
-- ----------------------------------------------------------------------------
DROP PROCEDURE IF EXISTS sp_registrar_cancion_con_autor //
CREATE PROCEDURE sp_registrar_cancion_con_autor(
    IN p_titulo              VARCHAR(150),
    IN p_duracion_segundos   INT,
    IN p_ruta_archivo_audio  VARCHAR(500),
    IN p_id_usuario_artista  INT,
    IN p_id_genero           INT,
    IN p_id_album            INT,
    IN p_num_pista           INT,
    IN p_es_explicita        BOOLEAN
)
BEGIN
    DECLARE v_id INT;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;
    IF p_id_usuario_artista IS NULL THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'RN-04: toda cancion debe tener al menos un artista autor';
    END IF;
    START TRANSACTION;
    SELECT COALESCE(MAX(id_cancion), 0) + 1 INTO v_id FROM cancion;
    INSERT INTO cancion (id_cancion, jamendo_id, titulo_cancion, duracion_segundos,
                         id_album, id_genero, ruta_archivo_audio, portada_url,
                         licencia_url, num_pista, es_explicita)
    VALUES (v_id, NULL, p_titulo, p_duracion_segundos,
            p_id_album, p_id_genero, p_ruta_archivo_audio, NULL,
            NULL, p_num_pista, p_es_explicita);
    INSERT INTO cancion_artista (id_cancion, id_usuario_artista)
    VALUES (v_id, p_id_usuario_artista);
    COMMIT;
END //

-- ----------------------------------------------------------------------------
-- FN: fn_recomendar_cancion(p_nombre_usuario) -- RF-07 / RN-11. READS SQL DATA.
-- Genero directo de la ULTIMA escucha del oyente en historial_reproduccion;
-- recomienda otra pista (menor id, determinista) con el mismo genero.
-- Devuelve NULL sin historial (o sin otra pista del genero).
-- ----------------------------------------------------------------------------
DROP FUNCTION IF EXISTS fn_recomendar_cancion //
CREATE FUNCTION fn_recomendar_cancion(p_nombre_usuario VARCHAR(50))
RETURNS INT
READS SQL DATA
BEGIN
    DECLARE v_ultima INT;
    DECLARE v_genero INT;
    DECLARE v_recomendada INT;
    SELECT h.id_cancion INTO v_ultima
    FROM historial_reproduccion h
    WHERE h.nombre_usuario = p_nombre_usuario
    ORDER BY h.fecha_hora_reproduccion DESC
    LIMIT 1;
    IF v_ultima IS NULL THEN
        RETURN NULL;
    END IF;
    SELECT c.id_genero INTO v_genero
    FROM cancion c
    WHERE c.id_cancion = v_ultima;
    IF v_genero IS NULL THEN
        RETURN NULL;
    END IF;
    SELECT c.id_cancion INTO v_recomendada
    FROM cancion c
    WHERE c.id_genero = v_genero
      AND c.id_cancion <> v_ultima
    ORDER BY c.id_cancion
    LIMIT 1;
    RETURN v_recomendada;
END //

-- ----------------------------------------------------------------------------
-- TRG: calificacion exige historial previo (RF-05 / RN-08), INSERT y UPDATE.
-- Un CHECK no puede contener subconsultas; el disparador si.
-- ----------------------------------------------------------------------------
DROP TRIGGER IF EXISTS trg_calificacion_bi //
CREATE TRIGGER trg_calificacion_bi
BEFORE INSERT ON calificacion
FOR EACH ROW
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM historial_reproduccion h
        WHERE h.nombre_usuario = NEW.nombre_usuario AND h.id_cancion = NEW.id_cancion
    ) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'RN-08: solo se puede calificar una cancion reproducida previamente';
    END IF;
END //

DROP TRIGGER IF EXISTS trg_calificacion_bu //
CREATE TRIGGER trg_calificacion_bu
BEFORE UPDATE ON calificacion
FOR EACH ROW
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM historial_reproduccion h
        WHERE h.nombre_usuario = NEW.nombre_usuario AND h.id_cancion = NEW.id_cancion
    ) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'RN-08: solo se puede calificar una cancion reproducida previamente';
    END IF;
END //

-- ----------------------------------------------------------------------------
-- TRG: historial valida 0 <= segundos_escuchados <= duracion (RF-06/RN-10),
-- INSERT y UPDATE. El CHECK ck_hist_segundos solo acota >= 0 sin mirar la
-- duracion de la cancion concreta.
-- ----------------------------------------------------------------------------
DROP TRIGGER IF EXISTS trg_historial_bi //
CREATE TRIGGER trg_historial_bi
BEFORE INSERT ON historial_reproduccion
FOR EACH ROW
BEGIN
    DECLARE v_duracion INT;
    SELECT c.duracion_segundos INTO v_duracion
    FROM cancion c WHERE c.id_cancion = NEW.id_cancion;
    IF v_duracion IS NOT NULL
       AND (NEW.segundos_escuchados < 0 OR NEW.segundos_escuchados > v_duracion) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'RN-10: los segundos escuchados deben estar entre 0 y la duracion de la cancion';
    END IF;
END //

DROP TRIGGER IF EXISTS trg_historial_bu //
CREATE TRIGGER trg_historial_bu
BEFORE UPDATE ON historial_reproduccion
FOR EACH ROW
BEGIN
    DECLARE v_duracion INT;
    SELECT c.duracion_segundos INTO v_duracion
    FROM cancion c WHERE c.id_cancion = NEW.id_cancion;
    IF v_duracion IS NOT NULL
       AND (NEW.segundos_escuchados < 0 OR NEW.segundos_escuchados > v_duracion) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'RN-10: los segundos escuchados deben estar entre 0 y la duracion de la cancion';
    END IF;
END //

-- ----------------------------------------------------------------------------
-- TRG: auditoria de calificacion (RF-09 / RN-13), AFTER UPDATE.
-- Solo registra cuando la calificacion cambia de verdad. La tabla destino
-- no tiene FK hacia calificacion: el registro sobrevive a su borrado.
-- ----------------------------------------------------------------------------
DROP TRIGGER IF EXISTS trg_calificacion_au //
CREATE TRIGGER trg_calificacion_au
AFTER UPDATE ON calificacion
FOR EACH ROW
BEGIN
    IF NEW.calificacion <> OLD.calificacion THEN
        INSERT INTO auditoria_calificacion
            (nombre_usuario, id_cancion, calificacion_anterior, calificacion_nueva, usuario_bd)
        VALUES
            (OLD.nombre_usuario, OLD.id_cancion, OLD.calificacion, NEW.calificacion, CURRENT_USER());
    END IF;
END //

-- ----------------------------------------------------------------------------
-- TRG: guarda del ultimo autor (RF-03 / RN-04), DELETE y UPDATE.
-- Impide dejar una cancion sin autores (borrar o mover su unica fila).
-- Sin rol: no hay artista principal que rebajar; el principal se determina
-- como el menor id_usuario_artista de la cancion.
-- ----------------------------------------------------------------------------
DROP TRIGGER IF EXISTS trg_cancion_artista_bd //
CREATE TRIGGER trg_cancion_artista_bd
BEFORE DELETE ON cancion_artista
FOR EACH ROW
BEGIN
    IF (SELECT COUNT(*) FROM cancion_artista ca
        WHERE ca.id_cancion = OLD.id_cancion) = 1 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'RN-04: la cancion debe conservar al menos un artista autor';
    END IF;
END //

DROP TRIGGER IF EXISTS trg_cancion_artista_bu //
CREATE TRIGGER trg_cancion_artista_bu
BEFORE UPDATE ON cancion_artista
FOR EACH ROW
BEGIN
    IF OLD.id_cancion <> NEW.id_cancion
       AND (SELECT COUNT(*) FROM cancion_artista ca
            WHERE ca.id_cancion = OLD.id_cancion) = 1 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'RN-04: la cancion debe conservar al menos un artista autor';
    END IF;
END //

DELIMITER ;
