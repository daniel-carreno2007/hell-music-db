-- ============================================================================
-- Proyecto : Hell Music (entrega final)
-- Archivo  : 06_pruebas.sql
-- Contenido: PR-00 (Anexo A, sin cambios) + casos PASS de 05_programacion.sql
--            + casos de rechazo AL FINAL, para ejecutar uno por uno.
-- Motor    : MySQL 8.0+ (en Workbench un error detiene el script: por eso los
--            rechazos van separados y NO se ejecutan en lote).
-- Orden    : ejecutar 01 -> 02 -> 04 -> 05 antes que este archivo.
--            La parte PASS puede ejecutarse en lote; los rechazos, uno por uno
--            con Ctrl+Enter, verificando el SELECT posterior en cada caso.
-- Oyente demo con historial: nombre_usuario 'melomano_02' (su ultima escucha
-- sembrada es la cancion 217, genero Pop). Oyente sin historial a proposito:
-- 'melomano_30'.
-- ============================================================================

USE hell_music;

-- ============================================================================
-- PR-00 Inventario de objetos del esquema (evidencia de los minimos)
-- Esperado en esta entrega: tablas=15 | vistas=9 | procedimientos=2 |
-- funciones=1 | disparadores=7
-- ============================================================================
SELECT
(SELECT COUNT(*) FROM information_schema.tables
WHERE table_schema = DATABASE() AND table_type = 'BASE TABLE') AS tablas,
(SELECT COUNT(*) FROM information_schema.views
WHERE table_schema = DATABASE()) AS vistas,
(SELECT COUNT(*) FROM information_schema.routines
WHERE routine_schema = DATABASE()
AND routine_type = 'PROCEDURE') AS procedimientos,
(SELECT COUNT(*) FROM information_schema.routines
WHERE routine_schema = DATABASE()
AND routine_type = 'FUNCTION') AS funciones,
(SELECT COUNT(*) FROM information_schema.triggers
WHERE trigger_schema = DATABASE()) AS disparadores;


-- ============================================================================
-- CASOS PASS (cumplen la regla). Ejecutables en lote.
-- ============================================================================

-- PR-01 Procedimiento sp_registrar_oyente (RN-01): nace usuario+oyente.
CALL sp_registrar_oyente('prueba.oyente@demo.com', 'Prueba Oyente',
                         'hash_prueba', 'Colombia', 'prueba_melomano',
                         'Femenino', '2000-01-01');
SELECT u.id_usuario, u.correo, u.nombre, o.nombre_usuario, o.sexo
FROM usuario u JOIN oyente o ON o.id_usuario_oyente = u.id_usuario
WHERE u.correo = 'prueba.oyente@demo.com';
-- Esperado: 1 fila, nombre_usuario prueba_melomano, sexo Femenino.
-- Limpieza de la prueba (deja la base como estaba para re-ejecutar):
DELETE FROM oyente WHERE nombre_usuario = 'prueba_melomano';
DELETE FROM usuario WHERE correo = 'prueba.oyente@demo.com';

-- PR-02 Procedimiento sp_registrar_cancion_con_autor (RN-04): cancion+autor.
-- Genero 2 (Pop); artista 44 existente.
CALL sp_registrar_cancion_con_autor('Cancion de Prueba PR02', 210,
                                    '/audio/prueba_pr02.mp3', 44, 2, NULL, NULL, FALSE);
SELECT c.id_cancion, c.titulo_cancion, c.id_genero, ca.id_usuario_artista
FROM cancion c JOIN cancion_artista ca ON ca.id_cancion = c.id_cancion
WHERE c.titulo_cancion = 'Cancion de Prueba PR02';
-- Esperado: 1 fila con id_genero 2 y artista 44.
DELETE FROM cancion WHERE titulo_cancion = 'Cancion de Prueba PR02';

-- PR-03 Funcion fn_recomendar_cancion (RN-11): melomano_02 con historial.
-- La ultima escucha sembrada de melomano_02 es la cancion 217 (Pop, genero 2).
SELECT fn_recomendar_cancion('melomano_02') AS recomendada_melomano_02;
-- Esperado: un id distinto de 217, cuyo genero directo tambien es Pop (2),
-- nunca NULL. Verificacion:
SELECT c.id_genero AS genero_de_la_recomendada
FROM cancion c WHERE c.id_cancion = fn_recomendar_cancion('melomano_02');
-- Esperado: 2 (Pop), igual que el de la cancion 217.

-- PR-03b Funcion fn_recomendar_cancion (caso borde RN-11): sin historial.
-- El oyente melomano_30 se siembra sin historial a proposito.
SELECT fn_recomendar_cancion('melomano_30') AS recomendada_sin_historial;
-- Esperado: NULL.

-- PR-04 Triggers de calificacion (RN-08) + auditoria (RN-13), en transaccion.
START TRANSACTION;
DELETE FROM calificacion WHERE nombre_usuario = 'melomano_02' AND id_cancion = 217;
INSERT INTO calificacion (nombre_usuario, id_cancion, calificacion, fecha_calificacion)
VALUES ('melomano_02', 217, 4, '2026-12-13');
UPDATE calificacion SET calificacion = 2
WHERE nombre_usuario = 'melomano_02' AND id_cancion = 217;
SELECT calificacion_anterior, calificacion_nueva FROM auditoria_calificacion
WHERE nombre_usuario = 'melomano_02' AND id_cancion = 217 ORDER BY id_auditoria DESC LIMIT 1;
-- Esperado dentro de la transaccion: 4 | 2 (fila creada por trg_calificacion_au).
ROLLBACK;

-- PR-05 Trigger de historial (RN-10), en transaccion: segundos validos.
START TRANSACTION;
INSERT INTO historial_reproduccion (nombre_usuario, id_cancion,
                                    fecha_hora_reproduccion, segundos_escuchados)
VALUES ('melomano_02', 217, '2026-12-13 10:00:00', 10);
UPDATE historial_reproduccion SET segundos_escuchados = 20
WHERE nombre_usuario = 'melomano_02' AND id_cancion = 217
  AND fecha_hora_reproduccion = '2026-12-13 10:00:00';
SELECT segundos_escuchados FROM historial_reproduccion
WHERE nombre_usuario = 'melomano_02' AND id_cancion = 217
  AND fecha_hora_reproduccion = '2026-12-13 10:00:00';
-- Esperado: 20, sin error.
ROLLBACK;

-- PR-06 Guarda de autoria (RN-04), en transaccion: con 2 autores, salir es valido.
-- La cancion 217 tiene un unico autor sembrado (artista 46).
START TRANSACTION;
INSERT INTO cancion_artista (id_cancion, id_usuario_artista)
VALUES (217, 45);
DELETE FROM cancion_artista WHERE id_cancion = 217 AND id_usuario_artista = 45;
SELECT COUNT(*) AS autores_restantes FROM cancion_artista WHERE id_cancion = 217;
-- Esperado: 1 (queda el autor sembrado), sin error.
ROLLBACK;


-- ============================================================================
-- ===== Casos de rechazo: ejecutar uno por uno (Ctrl + Enter) =====
-- Cada sentencia debe fallar con el error indicado y NO dejar escritura
-- parcial (verifique con el SELECT posterior antes de continuar).
-- ============================================================================

-- PR-07 Procedimiento sp_registrar_oyente (atomicidad): correo duplicado.
CALL sp_registrar_oyente('oyente@hellmusic.demo', 'Fantasma Prueba',
                         'hash_prueba', 'Colombia', 'prueba_fantasma',
                         'Masculino', '2000-01-01');
-- Esperado: Error 1062 (uq_usuario_correo); no queda ninguna fila:
SELECT COUNT(*) AS fantasmas FROM usuario WHERE nombre = 'Fantasma Prueba';
-- Esperado: 0

-- PR-08 Procedimiento sp_registrar_cancion_con_autor: artista inexistente.
CALL sp_registrar_cancion_con_autor('Cancion Fantasma PR08', 210,
                                    '/audio/fantasma_pr08.mp3', 999999, 2, NULL, NULL, FALSE);
-- Esperado: Error 1452 (fk_ca_artista); la cancion NO queda creada (rollback):
SELECT COUNT(*) AS fantasmas FROM cancion WHERE titulo_cancion = 'Cancion Fantasma PR08';
-- Esperado: 0

-- PR-09 Procedimiento sp_registrar_cancion_con_autor: autor NULL (RN-04).
CALL sp_registrar_cancion_con_autor('Cancion Sin Autor PR09', 210,
                                    '/audio/sin_autor_pr09.mp3', NULL, 2, NULL, NULL, FALSE);
-- Esperado: Error 1644 RN-04: toda cancion debe tener al menos un artista autor
SELECT COUNT(*) AS fantasmas FROM cancion WHERE titulo_cancion = 'Cancion Sin Autor PR09';
-- Esperado: 0

-- PR-10 Trigger calificacion BI (RN-08): melomano_30 nunca reprodujo la 217.
INSERT INTO calificacion (nombre_usuario, id_cancion, calificacion, fecha_calificacion)
VALUES ('melomano_30', 217, 5, '2026-12-13');
-- Esperado: Error 1644 RN-08: solo se puede calificar una cancion reproducida previamente
SELECT COUNT(*) AS filas FROM calificacion WHERE nombre_usuario = 'melomano_30' AND id_cancion = 217;
-- Esperado: 0

-- PR-11 Trigger calificacion BU (RN-08): mover la nota a un oyente sin escucha.
UPDATE calificacion SET nombre_usuario = 'melomano_30'
WHERE nombre_usuario = 'melomano_02' AND id_cancion = 217;
-- Esperado: Error 1644 RN-08 (el par melomano_30/217 no tiene historial)
SELECT COUNT(*) AS filas FROM calificacion WHERE nombre_usuario = 'melomano_02' AND id_cancion = 217;
-- Esperado: 1 (la calificacion original queda intacta)

-- PR-12 Trigger historial BI (RN-10): segundos = duracion + 1.
INSERT INTO historial_reproduccion (nombre_usuario, id_cancion,
                                    fecha_hora_reproduccion, segundos_escuchados)
SELECT 'melomano_02', id_cancion, '2026-12-13 11:00:00', duracion_segundos + 1
FROM cancion WHERE id_cancion = 217;
-- Esperado: Error 1644 RN-10: los segundos escuchados deben estar entre 0 y la duracion
SELECT COUNT(*) AS filas FROM historial_reproduccion
WHERE nombre_usuario = 'melomano_02' AND id_cancion = 217
  AND fecha_hora_reproduccion = '2026-12-13 11:00:00';
-- Esperado: 0

-- PR-13 Trigger historial BU (RN-10): subir segundos por encima de la duracion.
UPDATE historial_reproduccion
SET segundos_escuchados = (SELECT duracion_segundos + 1 FROM cancion WHERE id_cancion = 217)
WHERE nombre_usuario = 'melomano_02' AND id_cancion = 217
  AND fecha_hora_reproduccion = '2026-12-12 23:59:59';
-- Esperado: Error 1644 RN-10
SELECT segundos_escuchados FROM historial_reproduccion
WHERE nombre_usuario = 'melomano_02' AND id_cancion = 217
  AND fecha_hora_reproduccion = '2026-12-12 23:59:59';
-- Esperado: el valor sembrado (65), sin cambio.

-- PR-14 Trigger guarda de autoria BD (RN-04): borrar al unico autor de la 217.
DELETE FROM cancion_artista WHERE id_cancion = 217;
-- Esperado: Error 1644 RN-04: la cancion debe conservar al menos un artista autor
SELECT COUNT(*) AS autores FROM cancion_artista WHERE id_cancion = 217;
-- Esperado: 1

-- PR-15 Trigger guarda de autoria BU (RN-04): mover al unico autor a otra cancion.
UPDATE cancion_artista SET id_cancion = 218
WHERE id_cancion = 217 AND id_usuario_artista = 46;
-- Esperado: Error 1644 RN-04: la cancion debe conservar al menos un artista autor
SELECT id_usuario_artista FROM cancion_artista WHERE id_cancion = 217;
-- Esperado: 46 (sin cambio)
