-- ============================================================================
-- Proyecto : Hell Music (entrega final)
-- Archivo  : 03_consultas.sql
-- Contenido: 10 consultas numeradas (sin consultas de planes; el historial
--            no guarda origen/dispositivo, asi que C3 clasifica cada escucha
--            segun si la cancion esta en una playlist del propio oyente).
-- Motor    : MySQL 8.0+ / MariaDB 10.5+ (CTE y funciones de ventana)
-- Nota     : Fechas de corte fijas sobre el rango sembrado en 02 (2026) para
--            resultados reproducibles. En produccion, params usan
--            CURRENT_DATE. Top-N con ROW_NUMBER() (sin LIMIT/TOP).
-- Tipos exigidos cubiertos: 3+ tablas (C2,C3,C5,C6,C7,C9,C10),
-- GROUP BY/HAVING (C4), subconsulta (C7,C10), NOT EXISTS (C4,C10),
-- rango de fechas (C1,C6,C8,C9).
-- Artista principal: determinista, menor id_usuario_artista de la cancion
-- en cancion_artista (sin columna rol).
-- ============================================================================

USE hell_music;

-- ============================================================================
-- C1. [RF-06, RF-09 | rango de fechas] Top 10 canciones mas reproducidas en
--     los ultimos 30 dias del corte y oyentes unicos de cada una.
-- ============================================================================
WITH params AS (
    SELECT '2026-11-13' AS inicio_30d,
           '2026-12-13' AS fin_30d
),
recientes AS (
    SELECT h.id_cancion, h.nombre_usuario
    FROM historial_reproduccion h
    CROSS JOIN params p
    WHERE h.fecha_hora_reproduccion >= p.inicio_30d
      AND h.fecha_hora_reproduccion <  p.fin_30d
),
resumen AS (
    SELECT c.id_cancion,
           c.titulo_cancion,
           COUNT(*) AS total_reproducciones,
           COUNT(DISTINCT r.nombre_usuario) AS oyentes_unicos
    FROM recientes r
    JOIN cancion c ON c.id_cancion = r.id_cancion
    GROUP BY c.id_cancion, c.titulo_cancion
),
ranking AS (
    SELECT resumen.*,
           ROW_NUMBER() OVER (ORDER BY total_reproducciones DESC, titulo_cancion) AS posicion
    FROM resumen
)
SELECT posicion,
       id_cancion,
       titulo_cancion,
       total_reproducciones,
       oyentes_unicos
FROM ranking
WHERE posicion <= 10
ORDER BY posicion;


-- ============================================================================
-- C2. [RF-09, RN-06 | 4 tablas, GROUP BY] Artistas mas reproducidos por
--     genero directo de la cancion: reproducciones y oyentes unicos del
--     artista principal en cada genero.
-- ============================================================================
WITH artista_principal AS (
    SELECT id_cancion, MIN(id_usuario_artista) AS id_usuario_artista
    FROM cancion_artista
    GROUP BY id_cancion
),
base AS (
    SELECT g.nombre_genero,
           ap.id_usuario_artista,
           ar.nombre_artista,
           COUNT(*) AS reproducciones,
           COUNT(DISTINCT h.nombre_usuario) AS oyentes_unicos
    FROM historial_reproduccion h
    JOIN cancion c ON c.id_cancion = h.id_cancion
    JOIN genero g ON g.id_genero = c.id_genero
    JOIN artista_principal ap ON ap.id_cancion = c.id_cancion
    JOIN artista ar ON ar.id_usuario_artista = ap.id_usuario_artista
    GROUP BY g.nombre_genero, ap.id_usuario_artista, ar.nombre_artista
),
ranking AS (
    SELECT base.*,
           ROW_NUMBER() OVER (PARTITION BY nombre_genero
                              ORDER BY reproducciones DESC, nombre_artista) AS posicion
    FROM base
)
SELECT nombre_genero,
       posicion,
       nombre_artista,
       reproducciones,
       oyentes_unicos
FROM ranking
WHERE posicion <= 3
ORDER BY nombre_genero, posicion;


-- ============================================================================
-- C3. [RF-06, RF-09 | 3 tablas, agregacion condicional] Porcentaje de
--     reproducciones de cada oyente cuya cancion esta en alguna playlist
--     propia del oyente frente a las escuchadas fuera de sus playlists
--     (ultimo anio del corte). El historial no almacena origen: la
--     clasificacion se deriva de playlist/playlist_cancion por
--     nombre_usuario.
-- ============================================================================
WITH params AS (
    SELECT '2026-01-01' AS inicio_anio,
           '2027-01-01' AS fin_anio
),
clasificada AS (
    SELECT h.nombre_usuario,
           CASE WHEN EXISTS (
               SELECT 1
               FROM playlist pl
               JOIN playlist_cancion pc ON pc.id_playlist = pl.id_playlist
               WHERE pl.nombre_usuario = h.nombre_usuario
                 AND pc.id_cancion = h.id_cancion
           ) THEN 'EN_SU_PLAYLIST' ELSE 'FUERA' END AS categoria
    FROM historial_reproduccion h
    CROSS JOIN params p
    WHERE h.fecha_hora_reproduccion >= p.inicio_anio
      AND h.fecha_hora_reproduccion <  p.fin_anio
)
SELECT c.nombre_usuario,
       COUNT(*) AS total_reproducciones,
       SUM(CASE WHEN c.categoria = 'EN_SU_PLAYLIST' THEN 1 ELSE 0 END) AS en_sus_playlists,
       SUM(CASE WHEN c.categoria = 'FUERA' THEN 1 ELSE 0 END) AS fuera_de_sus_playlists,
       ROUND(100.0 * SUM(CASE WHEN c.categoria = 'EN_SU_PLAYLIST' THEN 1 ELSE 0 END) / COUNT(*), 2) AS pct_en_sus_playlists,
       ROUND(100.0 * SUM(CASE WHEN c.categoria = 'FUERA' THEN 1 ELSE 0 END) / COUNT(*), 2) AS pct_fuera
FROM clasificada c
GROUP BY c.nombre_usuario
ORDER BY c.nombre_usuario;


-- ============================================================================
-- C4. [RF-09, RN-08 | GROUP BY/HAVING + NOT EXISTS] Oyentes intensivos que
--     nunca han calificado: mas de 2 horas escuchadas en un mes (umbral de
--     demostracion del seed) y sin ninguna calificacion en calificacion.
-- ============================================================================
WITH params AS (
    SELECT '2026-01-01' AS inicio_anio,
           '2027-01-01' AS fin_anio
),
nunca_califico AS (
    SELECT o.nombre_usuario
    FROM oyente o
    WHERE NOT EXISTS (
        SELECT 1 FROM calificacion cal WHERE cal.nombre_usuario = o.nombre_usuario
    )
),
consumo AS (
    SELECT h.nombre_usuario,
           YEAR(h.fecha_hora_reproduccion) AS anio,
           MONTH(h.fecha_hora_reproduccion) AS mes,
           SUM(h.segundos_escuchados) AS segundos,
           SUM(h.segundos_escuchados) / 3600.0 AS horas
    FROM historial_reproduccion h
    CROSS JOIN params p
    WHERE h.fecha_hora_reproduccion >= p.inicio_anio
      AND h.fecha_hora_reproduccion <  p.fin_anio
    GROUP BY h.nombre_usuario,
             YEAR(h.fecha_hora_reproduccion),
             MONTH(h.fecha_hora_reproduccion)
    HAVING SUM(h.segundos_escuchados) > 2 * 3600
)
SELECT c.nombre_usuario,
       u.pais,
       c.anio,
       c.mes,
       c.segundos,
       ROUND(c.horas, 2) AS horas
FROM consumo c
JOIN nunca_califico np ON np.nombre_usuario = c.nombre_usuario
JOIN oyente o ON o.nombre_usuario = c.nombre_usuario
JOIN usuario u ON u.id_usuario = o.id_usuario_oyente
ORDER BY c.horas DESC;


-- ============================================================================
-- C5. [RF-04, RF-09 | 4 tablas, GROUP BY] Playlists publicas con mas
--     canciones y cantidad de artistas distintos en su contenido.
-- ============================================================================
WITH ranking AS (
    SELECT pl.id_playlist,
           pl.nombre_playlist,
           pl.nombre_usuario AS creador,
           COUNT(DISTINCT pc.id_cancion) AS canciones,
           COUNT(DISTINCT ca.id_usuario_artista) AS artistas_distintos,
           ROW_NUMBER() OVER (ORDER BY COUNT(DISTINCT pc.id_cancion) DESC,
                                       COUNT(DISTINCT ca.id_usuario_artista) DESC,
                                       pl.nombre_playlist) AS posicion
    FROM playlist pl
    LEFT JOIN playlist_cancion pc ON pc.id_playlist = pl.id_playlist
    LEFT JOIN cancion_artista ca ON ca.id_cancion = pc.id_cancion
    WHERE pl.es_publica = TRUE
    GROUP BY pl.id_playlist, pl.nombre_playlist, pl.nombre_usuario
)
SELECT posicion,
       id_playlist,
       nombre_playlist,
       creador,
       canciones,
       artistas_distintos
FROM ranking
WHERE posicion <= 10
ORDER BY posicion;


-- ============================================================================
-- C6. [RF-09 | 4 tablas, rango de fechas, GROUP BY] Top 5 artistas por pais
--     del oyente en los ultimos 30 dias y oyentes del mismo pais del artista.
--     Nota: pais_origen Jamendo sembrado es "Desconocido"; la columna se
--     conserva para trazabilidad cuando exista dato real.
-- ============================================================================
WITH params AS (
    SELECT '2026-11-13' AS inicio_30d,
           '2026-12-13' AS fin_30d
),
artista_principal AS (
    SELECT id_cancion, MIN(id_usuario_artista) AS id_usuario_artista
    FROM cancion_artista
    GROUP BY id_cancion
),
base AS (
    SELECT u.pais AS pais_oyente,
           ap.id_usuario_artista,
           ar.nombre_artista,
           ar.pais_origen,
           COUNT(DISTINCT h.nombre_usuario) AS oyentes_mensuales,
           COUNT(DISTINCT CASE WHEN u.pais = ar.pais_origen THEN h.nombre_usuario END) AS oyentes_mismo_pais
    FROM historial_reproduccion h
    JOIN oyente o ON o.nombre_usuario = h.nombre_usuario
    JOIN usuario u ON u.id_usuario = o.id_usuario_oyente
    JOIN artista_principal ap ON ap.id_cancion = h.id_cancion
    JOIN artista ar ON ar.id_usuario_artista = ap.id_usuario_artista
    CROSS JOIN params p
    WHERE h.fecha_hora_reproduccion >= p.inicio_30d
      AND h.fecha_hora_reproduccion <  p.fin_30d
    GROUP BY u.pais, ap.id_usuario_artista, ar.nombre_artista, ar.pais_origen
),
ranking AS (
    SELECT base.*,
           ROW_NUMBER() OVER (PARTITION BY pais_oyente
                              ORDER BY oyentes_mensuales DESC, nombre_artista) AS posicion
    FROM base
)
SELECT pais_oyente,
       posicion,
       nombre_artista,
       pais_origen,
       oyentes_mensuales,
       oyentes_mismo_pais
FROM ranking
WHERE posicion <= 5
ORDER BY pais_oyente, posicion;


-- ============================================================================
-- C7. [RN-06, RF-09 | subconsulta, 4 tablas, GROUP BY] Genero directo mas
--     escuchado por pais del oyente en paises con al menos 10 reproducciones.
-- ============================================================================
WITH params AS (
    SELECT '2026-01-01' AS inicio_anio,
           '2027-01-01' AS fin_anio,
           10 AS min_reproducciones
),
paises_elegibles AS (
    SELECT u.pais
    FROM historial_reproduccion h
    JOIN oyente o ON o.nombre_usuario = h.nombre_usuario
    JOIN usuario u ON u.id_usuario = o.id_usuario_oyente
    CROSS JOIN params p
    WHERE h.fecha_hora_reproduccion >= p.inicio_anio
      AND h.fecha_hora_reproduccion <  p.fin_anio
    GROUP BY u.pais
    HAVING COUNT(*) >= (SELECT min_reproducciones FROM params)
),
genero_pais AS (
    SELECT u.pais AS pais_oyente,
           g.nombre_genero,
           COUNT(*) AS reproducciones
    FROM historial_reproduccion h
    JOIN oyente o ON o.nombre_usuario = h.nombre_usuario
    JOIN usuario u ON u.id_usuario = o.id_usuario_oyente
    JOIN cancion c ON c.id_cancion = h.id_cancion
    JOIN genero g ON g.id_genero = c.id_genero
    JOIN paises_elegibles pe ON pe.pais = u.pais
    CROSS JOIN params p
    WHERE h.fecha_hora_reproduccion >= p.inicio_anio
      AND h.fecha_hora_reproduccion <  p.fin_anio
    GROUP BY u.pais, g.nombre_genero
),
ranking AS (
    SELECT gp.*,
           ROW_NUMBER() OVER (PARTITION BY pais_oyente
                              ORDER BY reproducciones DESC, nombre_genero) AS rn
    FROM genero_pais gp
)
SELECT pais_oyente,
       nombre_genero AS genero_predominante,
       reproducciones
FROM ranking
WHERE rn = 1
ORDER BY reproducciones DESC, pais_oyente;


-- ============================================================================
-- C8. [RF-09, RN-10 | rango de fechas, GROUP BY] Crecimiento de escuchas por
--     genero directo entre octubre y noviembre de 2026 (comparacion de dos
--     meses consecutivos del corte; por genero para que el seed de
--     demostracion tenga celdas no vacias).
-- ============================================================================
WITH params AS (
    SELECT '2026-10-01' AS inicio_anterior,
           '2026-11-01' AS inicio_actual,
           '2026-12-01' AS fin_actual
),
base AS (
    SELECT c.id_genero,
           g.nombre_genero,
           CASE WHEN h.fecha_hora_reproduccion >= p.inicio_actual
                THEN 'ACTUAL' ELSE 'ANTERIOR' END AS mes,
           COUNT(*) AS reproducciones
    FROM historial_reproduccion h
    JOIN cancion c ON c.id_cancion = h.id_cancion
    JOIN genero g ON g.id_genero = c.id_genero
    CROSS JOIN params p
    WHERE h.fecha_hora_reproduccion >= p.inicio_anterior
      AND h.fecha_hora_reproduccion <  p.fin_actual
    GROUP BY c.id_genero, g.nombre_genero,
             CASE WHEN h.fecha_hora_reproduccion >= p.inicio_actual
                  THEN 'ACTUAL' ELSE 'ANTERIOR' END
),
pivot AS (
    SELECT id_genero,
           nombre_genero,
           SUM(CASE WHEN mes = 'ANTERIOR' THEN reproducciones ELSE 0 END) AS repro_anterior,
           SUM(CASE WHEN mes = 'ACTUAL' THEN reproducciones ELSE 0 END) AS repro_actual
    FROM base
    GROUP BY id_genero, nombre_genero
)
SELECT id_genero,
       nombre_genero,
       repro_anterior,
       repro_actual,
       (repro_actual - repro_anterior) AS crecimiento_absoluto,
       CASE WHEN repro_anterior = 0 THEN NULL
            ELSE ROUND(100.0 * (repro_actual - repro_anterior) / repro_anterior, 2)
       END AS crecimiento_pct
FROM pivot
ORDER BY crecimiento_absoluto DESC, nombre_genero;


-- ============================================================================
-- C9. [RF-09 | 4 tablas, rango de fechas] Artista principal mas escuchado en
--     Colombia durante el ultimo anio del corte y porcentaje de sus
--     reproducciones que provienen de oyentes fuera de Colombia.
-- ============================================================================
WITH params AS (
    SELECT '2026-01-01' AS inicio_anio,
           '2027-01-01' AS fin_anio,
           'Colombia' AS pais_objetivo
),
artista_principal AS (
    SELECT id_cancion, MIN(id_usuario_artista) AS id_usuario_artista
    FROM cancion_artista
    GROUP BY id_cancion
),
plays AS (
    SELECT ap.id_usuario_artista,
           ar.nombre_artista,
           u.pais AS pais_oyente
    FROM historial_reproduccion h
    JOIN oyente o ON o.nombre_usuario = h.nombre_usuario
    JOIN usuario u ON u.id_usuario = o.id_usuario_oyente
    JOIN artista_principal ap ON ap.id_cancion = h.id_cancion
    JOIN artista ar ON ar.id_usuario_artista = ap.id_usuario_artista
    CROSS JOIN params p
    WHERE h.fecha_hora_reproduccion >= p.inicio_anio
      AND h.fecha_hora_reproduccion <  p.fin_anio
),
top_pais AS (
    SELECT pl.id_usuario_artista,
           COUNT(*) AS reproducciones_en_pais
    FROM plays pl
    CROSS JOIN params p
    WHERE pl.pais_oyente = p.pais_objetivo
    GROUP BY pl.id_usuario_artista
),
ranking AS (
    SELECT tp.*,
           ROW_NUMBER() OVER (ORDER BY tp.reproducciones_en_pais DESC, tp.id_usuario_artista) AS rn
    FROM top_pais tp
),
elegido AS (
    SELECT r.id_usuario_artista,
           r.reproducciones_en_pais
    FROM ranking r
    WHERE r.rn = 1
)
SELECT e.id_usuario_artista,
       a.nombre_artista,
       e.reproducciones_en_pais AS reproducciones_en_el_pais,
       SUM(CASE WHEN pl.pais_oyente <> p.pais_objetivo THEN 1 ELSE 0 END) AS reproducciones_exterior,
       COUNT(*) AS reproducciones_totales,
       ROUND(100.0 * SUM(CASE WHEN pl.pais_oyente <> p.pais_objetivo THEN 1 ELSE 0 END) / COUNT(*), 2) AS pct_exterior
FROM elegido e
JOIN plays pl ON pl.id_usuario_artista = e.id_usuario_artista
JOIN artista a ON a.id_usuario_artista = e.id_usuario_artista
CROSS JOIN params p
GROUP BY e.id_usuario_artista, a.nombre_artista, e.reproducciones_en_pais;


-- ============================================================================
-- C10. [RN-04, RN-06, RF-09 | NOT EXISTS, 3 tablas] Canciones del catalogo
--      que nunca han sido reproducidas, con artista principal y genero
--      directo (cobertura del catalogo: que publicar/recomendar todavia
--      no suena).
-- ============================================================================
WITH sin_reproducir AS (
    SELECT c.id_cancion
    FROM cancion c
    WHERE NOT EXISTS (
        SELECT 1 FROM historial_reproduccion h WHERE h.id_cancion = c.id_cancion
    )
),
artista_principal AS (
    SELECT id_cancion, MIN(id_usuario_artista) AS id_usuario_artista
    FROM cancion_artista
    GROUP BY id_cancion
),
base AS (
    SELECT sr.id_cancion,
           c.titulo_cancion,
           ar.nombre_artista,
           g.nombre_genero AS genero
    FROM sin_reproducir sr
    JOIN cancion c ON c.id_cancion = sr.id_cancion
    LEFT JOIN artista_principal ap ON ap.id_cancion = c.id_cancion
    LEFT JOIN artista ar ON ar.id_usuario_artista = ap.id_usuario_artista
    JOIN genero g ON g.id_genero = c.id_genero
),
ranking AS (
    SELECT base.*,
           ROW_NUMBER() OVER (ORDER BY titulo_cancion, id_cancion) AS posicion
    FROM base
)
SELECT posicion,
       id_cancion,
       titulo_cancion,
       nombre_artista,
       genero
FROM ranking
WHERE posicion <= 20
ORDER BY posicion;
