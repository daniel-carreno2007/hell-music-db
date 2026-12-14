# Hell Music — Paquete de entrega (documento + SQL + frontend)

**Estado: BORRADOR casi completo, NO listo para enviar.** Faltan solo dos cierres
manuales: (1) `02_modelos/modelo_EER.mwb` (ver `modelo_EER.mwb.LEEME.txt`) y
(2) las capturas reales (Workbench y frontend, marcadas `[PENDIENTE: captura ...]`
en el `.tex`). No se hizo commit.

> **Número de equipo PENDIENTE DE CONFIRMAR.** Este paquete usa provisionalmente
> `Equipo01` (derivado de «Grupo 1» de la portada): `ProyectoBD_GA_Equipo01_Final.pdf`.
> En el repo no hay una fuente independiente e inequívoca del número: el borrador
> previo de este README mencionaba `Equipo03`, pero ese valor coincide con el
> ejemplo genérico de la guía (§5.1) y probablemente es arrastre de plantilla.
> Coordinación debe confirmar el número y renombrar (PDF, esta nota y el ZIP)
> antes de subir.

## Contenido por carpeta

```
entrega/
  README_ENTREGA.md          (este archivo)
  01_documento/
    main.tex                 Documento técnico completo (12 secciones + §13 frontend)
    ProyectoBD_GA_Equipo01_Final.pdf   COMPILADO: 23 págs. totales (portada + cuerpo ≤25 sin anexos)
  02_modelos/
    modelo_ER.pdf            COMPILADO: diagrama E-R de las 15 tablas (1 pág. horizontal)
    modelo_ER.tex, er_diagram.tex      Fuentes TikZ del diagrama (main.tex las incluye)
    modelo_EER.mwb.LEEME.txt Paso a paso para crear el .mwb en Workbench (PENDIENTE)
    modelo_EER.mwb           ❌ FALTA (bloqueante para declarar listo)
  03_sql/
    01_ddl.sql               DDL desde servidor vacío (15 tablas, sin planes)
    02_dml_datos.sql         Datos estáticos conformes (catálogo Jamendo sembrado)
    03_consultas.sql         10 consultas numeradas (sin planes)
    04_vistas.sql            9 vistas (sin vw_suscripcion_actual)
    05_programacion.sql      2 SP + 1 función + 7 triggers (DESPUÉS de datos)
    06_pruebas.sql           PR-00 + PASS + rechazos uno por uno
  04_sustentacion/
    presentacion.tex         Beamer (portada + 8 diapositivas, notas con guion de tiempos)
    presentacion.pdf         COMPILADO: 9 págs. (1 portada + 8 contenido)
  05_frontend/
    app.py, requirements.txt, templates/, static/, tests/, tools/
    .env.example, LEEME.txt  (sin .env, sin .venv en el ZIP; ver abajo)
```

Tamaños aproximados SQL: `01_ddl.sql` 17 KB, `02_dml_datos.sql` 268 KB, `03_consultas.sql`
17 KB, `04_vistas.sql` 5 KB, `05_programacion.sql` 11 KB, `06_pruebas.sql` 10 KB.

## Compilación de los documentos

- Motor usado en esta máquina: **Tectonic 0.17.0** (descargado a temp; en los
  computadores del equipo: `pdflatex main.tex` dos veces, o `tectonic main.tex`).
  - `entrega/01_documento/main.tex` → `ProyectoBD_GA_Equipo01_Final.pdf` (23 págs.
    totales: 1 portada + cuerpo/frontend/anexo; el cuerpo útil sin portada ni
    anexos está por debajo del máximo de 25 de la guía).
  - `entrega/02_modelos/modelo_ER.tex` → `modelo_ER.pdf` (1 pág.).
  - `entrega/04_sustentacion/presentacion.tex` → `presentacion.pdf` (9 págs.).
- Warnings menores aceptados: overfull/underfull de tablas largas (sin errores
  fatales; sin referencias `??`).
- Quedan 4 placeholders `[PENDIENTE: ...]` en el documento: captura Output de
  Workbench (§6) y 3 capturas del frontend (§13). Hay que reemplazarlos por
  capturas reales de la corrida del equipo antes de entregar.

## Orden de ejecución (servidor MySQL vacío)

1. `03_sql/01_ddl.sql` — crea la BD `hell_music` y las 15 tablas.
2. `03_sql/02_dml_datos.sql` — datos (sin red, sin pasar por triggers).
3. `03_sql/03_consultas.sql` — solo lectura; puede correrse aquí o al final.
4. `03_sql/04_vistas.sql` — vistas.
5. `03_sql/05_programacion.sql` — SP/función/triggers (después de datos).
6. `03_sql/06_pruebas.sql` — PR-00 y casos PASS en lote; rechazos uno por uno.

En PowerShell, `mysql -h 127.0.0.1 -P 3306 -u root -p --default-character-set=utf8mb4
-e "source entrega/03_sql/01_ddl.sql"` (ajuste puerto/usuario). Los scripts prevalecen:
si el documento difiere, mandan estos archivos.

## Cómo probar el frontend desde cero

1. Ejecute 01→05 como arriba.
2. En `05_frontend/`, copie `.env.example` a `.env` y ajuste `DB_*`.
3. `python -m venv .venv`, instale `requirements.txt`, ejecute `python app.py`
   (detalle completo en `05_frontend/LEEME.txt`).
4. Cuentas demo: `admin@hellmusic.demo/admin123` y `oyente@hellmusic.demo/oyente123`.
5. Opcional: `.venv\Scripts\python.exe tests\smoke_test.py` (imprime `OK`).

## Resultado de la corrida limpia (instancia desechable, puerto 3310)

Validación ejecutada sobre MySQL 8.0 desechable (datadir temporal nuevo, puerto 3310;
el runtime 3307/5000 no se tocó). Scripts 01→05: **0 errores**. PR-00 (Anexo A, sin cambios):

| tablas | vistas | procedimientos | funciones | disparadores |
|---:|---:|---:|---:|---:|
| 15 | 9 | 2 | 1 | 7 |

Conteos por tabla tras 02: usuario 83, oyente 30, artista 50, disquera 3, genero 9,
album 136, cancion 482 (todas Jamendo), cancion_artista 482,
playlist 20, playlist_cancion 149, historial_reproduccion 271, calificacion 55,
favorito 10, seguir 28, auditoria_calificacion 12. (`genero` y `disquera` son catálogos
menores exceptuados del mínimo de 10 de la guía; cumplen la excepción de §3.1.)

Integridad verificada: 0 historiales con `segundos > duracion`, 0 calificaciones sin
historial previo, 0 canciones sin género ni autor, 0 favoritos duplicados.
Las 10 consultas devuelven filas
(C1=10, C2=17, C3=29, C4=1, C5=10, C6=48, C7=10, C8=6, C9=1, C10=20 acotadas).

`06_pruebas.sql`: parte PASS ejecutada en lote sin errores (SP de oyente y de canción,
`función` con historial → id 223 género Pop y sin historial → NULL, auditoría 4→2,
historial válido, salida de coautor válida). Los 9 rechazos se ejecutaron uno por uno
con el código esperado y sin escrituras parciales: 1062 (correo duplicado, SP),
1452 (autor inexistente, SP), 1644 ×7 (autor NULL/RN-04, calificación BI/BU RN-08,
historial BI/BU RN-10, último autor BD/BU RN-04).

Frontend probado en HTTP (puerto de prueba 5002 contra la BD desechable 3310): `/login` 200,
login de oyente, `/` 200 con botón de recomendación, `/api/inicio` con portadas Jamendo,
búsqueda por título y por género directo, `/album/<id>` y `/artista/<id>` 200 con hero, toggle de
favorito (tabla `favorito`) y de seguir (tabla `seguir`), calificación 403 sin historial y 200 tras reproducir, `GET /api/recomendacion`
invocando `fn_recomendar_cancion` (devuelve otra pista del mismo género) y
`POST /api/registro-oyente` invocando `sp_registrar_oyente` (duplicado → 409 en JSON sin
cerrar la app). Smoke adaptado: `OK`. Servidor y MySQL desechables pueden quedar arriba
(3310/5002) para revisión; 3307/5000 quedaron intactos.

Auditoría de parametrización: todo dato de usuario viaja como `%s`. Los únicos f-strings
de SQL interpolan constantes internas sin entrada (marcadores `%s`, lista fija de
columnas, fragmentos WHERE constantes), justificados en comentarios de `app.py`.
La búsqueda de secretos en `entrega/` confirma que el Client ID real de Jamendo no aparece
(solo el placeholder en `.env.example`); no hay `.env`, `.venv`, `__pycache__` ni audios locales
**en el ZIP** (esta carpeta de trabajo puede tenerlos por desarrollo; se excluyen al empacar).

## Decisiones y desviaciones respecto al modelo de compañeros

El núcleo compañero (15 esquemas, DF/3FN, SP/función/triggers como especificación) se adaptó
a una física viable y a la interfaz real; el documento (§2, §4) las presenta como decisiones
justificadas, nunca como implementadas literalmente:

- PK locales enteras + `jamendo_id` UNIQUE (no el id externo como PK); duraciones en
  segundos enteros (no `duracion_min` decimal).
- Sin `plan`/`suscripcion` (ni vista, grants, seed o consultas de planes): las consultas
  viejas por plan se reemplazaron por género/dispositivo/origen/país.
- Sin `contrato_derechos`, sin `playlist_seguidor`, sin `favorito_album/artista` en el DDL
  final. Favoritos = tabla propia `favorito(nombre_usuario,id_cancion)`; la antigua
  playlist sistema de 6 filas se convirtió a esa tabla (sin playlist de favoritos).
- Género directo obligatorio: `cancion.id_genero` FK NOT NULL (una sola columna).
- Calificación con **una sola** columna `calificacion` 1..5 (la API sigue aceptando
  el JSON histórico `puntaje` por compatibilidad; la columna manda).
- Favorito y seguir conservan la forma literal por `nombre_usuario`:
  `favorito(nombre_usuario,id_cancion)` y `seguir(nombre_usuario,id_usuario_artista)`.
- `ALBUM.duracion_min` derivado del compañero **no** se almacena (se calcula por SUMA
  al consultar, RN-12 sin columna ni triggers); los triggers protegen autoría,
  historial y calificación.
- `fn_recomendar_cancion('melomano_02')` usa el género directo de la última escucha
  (sembrado: Pop) y devuelve otra pista Pop (id 223); sin historial devuelve NULL (RN-11).

## Pendientes que solo pueden cerrar los compañeros/usuario

1. **`02_modelos/modelo_EER.mwb` (bloqueante):** generarlo en Workbench desde
   `01_ddl.sql` siguiendo `modelo_EER.mwb.LEEME.txt`. Sin él, el paquete NO es listo.
2. **Capturas reales** para los 4 `[PENDIENTE: ...]` del documento (Workbench Output
   y 3 pantallas del frontend) y re-compilar `ProyectoBD_GA_Equipo01_Final.pdf`.
3. **Número de equipo:** confirmar `EquipoXX` y renombrar PDF/ZIP (ver nota arriba).
4. **Bitácora individual definitiva:** la §12 trae etapa + aporte por rol; cada
   integrante debe validar/ajustar su fila (no se inventaron tareas hiper-específicas).
5. **Ensayo cronometrado** de la sustentación (pitch 4/demo 5/preguntas 3, +2 frontend)
   en un computador distinto, con el servidor sin la base del proyecto.
6. Validar nombres/códigos de portada si hubo cambios de integrantes tras la ficha.

## Cómo se crea el ZIP final (cuando estén 1–3)

Solo Coordinación sube dos archivos por Classroom antes de iniciar la sesión del 15 de diciembre:

```
01_documento/ProyectoBD_GA_Equipo01_Final.pdf
02_modelos/modelo_ER.pdf, modelo_EER.mwb
03_sql/01_ddl.sql ... 06_pruebas.sql        (los de esta carpeta, sin cambios de fondo)
04_sustentacion/presentacion.pdf
05_frontend/<fuente + LEEME.txt>            (sin .env/.venv/__pycache__)
ProyectoBD_GA_Equipo01_Final.zip            (carpeta raíz ProyectoBD_GA_Equipo01/)
```

Excluir siempre del ZIP: `.env` real, `.venv`, `__pycache__`, backups, PDFs de referencia
de `docs/` raíz y cualquier secreto (verificar que el Client ID real de Jamendo no aparece).
Hasta completar `.mwb` y capturas, este paquete **no** debe declararse listo para enviar;
a lo sumo circula como `entrega_borrador.zip` (no oficial).
