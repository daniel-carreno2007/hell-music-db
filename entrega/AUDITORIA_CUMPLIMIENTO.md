# Auditoría de cumplimiento — Hell Music (guía Proyecto Final BD 2026-2)

Fecha de auditoría: 14 de diciembre de 2026. Alcance auditado: solo `entrega/`
(documento, modelos, SQL, sustentación, frontend, README). Runtime viejo
`web/` y BD 3307/5000 no se tocaron. Revalidación SQL/frontend sobre instancia
desechable nueva en puerto 3310 (datadir temporal, MySQL 8.0.46), puede quedar
arriba en 3310/5002 para revisión; 3307 intacto.

Estados: **Cumple** / **Parcial** / **No cumple**. «Bloqueante» = impide
declarar el paquete listo para subir.

## Resumen

| Bloque | Cumple | Parcial | No cumple |
|---|---:|---:|---:|
| Documento técnico (§5.3) | 10 | 4 | 1 |
| ZIP y nomenclatura (§5.2) | 1 | 1 | 0 |
| Mínimos y cualitativos (§3, equipo de 6) | 9 | 2 | 0 |
| Scripts y pruebas (§5.4) | 4 | 0 | 0 |
| Frontend bonificación (§8) | 8 | 0 | 0 |
| Modelos | 1 | 0 | 1 |
| Sustentación (§6) | 2 | 1 | 0 |
| **Total filas** | **35** | **8** | **2** |

Bloqueantes exactos (3):
1. `02_modelos/modelo_EER.mwb` ausente (No cumple).
2. Capturas reales ausentes: placeholders `[PENDIENTE: captura ...]` en
   documento §6 (Workbench Output/PR-00) y §13 (3 pantallas frontend)
   (No cumple evidencia visual; el PDF recompilado los conserva marcados).
3. Número de equipo provisional `Equipo01` sin fuente independiente en el
   repo (Parcial de nomenclatura: renombrar PDF/ZIP tras confirmar).

## Tabla de auditoría

| Requisito | Estado | Evidencia (archivo/sección/comando) | Acción pendiente |
|---|---|---|---|
| Documento: 12 secciones mínimas + §13 frontend; ≤25 págs. sin portada/anexos | Parcial | `01_documento/main.tex` §§1–13; PDF recompilado con Tectonic: 23 págs. totales (portada + 22 cuerpo ≤25; §13 en págs. 21–23), `??`=0. Formal: hay una §9 «Pruebas y validación» extra entre Programación (§8) y Matriz (§10); el contenido mínimo de la guía §9 queda repartido en §§8–9. | Coordinación decide si fusiona Pruebas dentro de Programación; contenido y §13 correctos, no bloqueante de contenido. |
| Portada (proyecto, equipo/grupo, integrantes con código y rol, fecha) | Parcial | `main.tex` portada: 6 integrantes con código/rol, «Grupo 1», 12 dic. 2026. Falta número de equipo (ver fila ZIP). | Confirmar `EquipoXX` y reflejarlo en portada si difiere de «Grupo 1». |
| §2 Descripción (contexto, problema, objetivo, actores, alcance/exclusiones, concepto de ficha) | Cumple | `main.tex` §1 tras parches: catálogo Jamendo/administrado sin publicación por oyente web; artista como entidad de catálogo; duración de álbum por suma; streaming propio excluido con URL/preview Jamendo. | Ninguna de fondo; validar redacción final en ensayo. |
| §3 (guía) RF/RN numerados y verificables (nuestro §2) | Cumple | `main.tex` RF-01–RF-10 y RN-01–RN-13 parches a segundos/`jamendo_id` UNIQUE/FK por `nombre_usuario`/género directo/duración calculada/tabla `favorito`; coinciden con `03_sql/01_ddl.sql` y `05_programacion.sql`. | Ninguna. |
| §4 (guía) Modelo conceptual: E-R/EER, cardinalidades, participación, construcciones especiales, validación vs RN (nuestro §3) | Cumple | `main.tex` §3 (9 entidades, 12 relaciones, IS-A, débil HISTORIAL REPRODUCCION); figuras E-R/EER de compañeros; reducción §4. | Ninguna bloqueante. Las figuras §3 son conceptuales (compañeros); el físico exacto va en `02_modelos/modelo_ER.pdf`. |
| §5 (guía) Modelo relacional y normalización: esquemas PK/FK, DF, candidatas, FN por esquema (nuestro §4) | Parcial | `main.tex` §4 Cuadros DF y claves (15 esquemas) actualizados a nombres DDL; justificación 1FN–FNBC. Observación menor: el cuadro de candidatas no enumera `nit` (disquera) ni `jamendo_id` (artista/álbum/canción) como candidatas, aunque sí figuran como UK en diccionario/DDL/RN-01/RF-02. | Opcional: añadir candidatas UK o nota aclaratoria en §4 antes de enviar. |
| §6 (guía) Diccionario = `01_ddl.sql` (nuestro §5) | Cumple | `main.tex` §5 (15 tablas con tipo MySQL/restricción/descripción); contraste con `03_sql/01_ddl.sql` (PK locales, FK por `nombre_usuario`, `calificacion`, `segundos_escuchados`, género directo `id_genero`, tabla `favorito`). | Ninguna. |
| §7 (guía) Implementación: versión, orden, captura Output, PR-00, conteos, DDL vs programación (nuestro §6 + §8) | No cumple | `main.tex` §6: MySQL 8.0.46, orden 01→06, PR-00 15/9/2/1/7, conteos por tabla; §8 explica límites CHECK vs disparadores. **Falta la captura real**: placeholder `[PENDIENTE: captura del panel Output ...]` (§6). Revalidado en desechable 3310: 01–05 exit 0, PR-00 15/9/2/1/7, conteos idénticos a §6. | **Bloqueante:** adjuntar captura real de la corrida del equipo (01–05 + PR-00) y recompilar. No disimular el placeholder. |
| §8 (guía) Consultas y vistas: por consulta pregunta/tipo/código/álgebra/primeras filas (nuestro §7) | Parcial | `main.tex` §7 tabla C1–C10 (pregunta+tipo), álgebra C1/C4/C10, conteos de filas; código completo en `03_sql/03_consultas.sql` (remitido, no inline). Revalidación 3310: C1=10 C2=17 C3=29 C4=1 C5=10 C6=48 C7=10 C8=6 C9=1 C10=20 (coinciden). Faltan «primeras filas» impresas por consulta y código inline en el documento. | Añadir mini-tablas de primeras filas (o anexo) y/o código; anexo no cuenta al límite de 25. No cambiar consultas. |
| §9 (guía) Programación almacenada por objeto con casos (nuestro §8 + §9) | Cumple | `main.tex` §8 tabla (2 SP, 1 función, 7 triggers con RF/RN y justificación) y §9 tabla cumple/viola; código en `03_sql/05_programacion.sql`. | Ninguna. |
| §10 (guía) Matriz de trazabilidad completa (nuestro §10) | Cumple | `main.tex` §10: RF-01–RF-10 y RN-01–RN-13 → modelo → objeto SQL → prueba. | Ninguna. |
| §11 (guía) Conclusiones ≤1/2 pág. (nuestro §11) | Cumple | `main.tex` §11: un párrafo de decisiones/limitaciones/lecciones (pág. 19 del PDF, <1/2 pág.). | Ninguna. |
| §12 (guía) Bitácora de aportes por integrante/fase + uso de IA y verificación (nuestro §12) | Parcial | `main.tex` §12: bitácora por etapa/rol + párrafo IA con verificación ejecutable (scripts, rechazos, smoke). Falta fila nominal por integrante. | Cada integrante valida/ajusta su aporte nominal antes de enviar (ver `README_ENTREGA.md`). |
| §13 Frontend (solo bonificación): tecnologías/versiones, capturas, por pantalla RF y objeto SQL, máx. 2 págs. | Parcial | `main.tex` §13 (págs. 19–20 del PDF): Flask/PyMySQL/dotenv, tabla pantalla→RF→SQL, manejo de errores. **Faltan capturas**: placeholder `[PENDIENTE: capturas del frontend ...]` (§13). | **Bloqueante de evidencia §13:** adjuntar 3 capturas reales (inicio/recomendación, detalle con duración calculada, error 403/SP) y recompilar. |
| Estructura ZIP §5.2 | Cumple (borrador) | `entrega_borrador.zip` raíz `ProyectoBD_GA_Equipo01/` con `01_documento/…Final.pdf`, `02_modelos/modelo_ER.pdf`, `03_sql/01–06.sql`, `04_sustentacion/presentacion.pdf`, `05_frontend/` + `LEEME.txt`; sin `.env`/`.venv`/`__pycache__`. Nota menor: el ZIP no incluye assets de recompilación de `main.tex` (`style.cls`, imágenes, `ref.bib`), igual que el borrador previo; la guía §5.2 solo lista el PDF en `01_documento/`. | Mantener como borrador hasta cerrar `.mwb`/capturas/equipo; no llamarlo final. |
| Nombres `ProyectoBD_GA_EquipoXX_Final.pdf/.zip` (número de equipo confirmado) | Parcial | `01_documento/ProyectoBD_GA_Equipo01_Final.pdf` (provisional derivado de «Grupo 1»). Búsqueda en `docs/` y repo: sin fuente independiente del número; `Equipo03` de la guía es ejemplo genérico (§5.1). | **Bloqueante de envío:** Coordinación confirma `EquipoXX` y renombra PDF + ZIP/raíz antes de subir por Classroom. |
| Mínimos equipo de 6: 10 RF | Cumple | `main.tex` §2 RF-01–RF-10. | Ninguna. |
| Mínimos: 8 RN | Cumple | `main.tex` §2 RN-01–RN-13 (13 ≥ 8). | Ninguna. |
| Mínimos: 9 entidades E-R | Cumple | `main.tex` §3 (USUARIO, OYENTE, ARTISTA, DISQUERA, ALBUM, CANCION, GENERO, PLAYLIST, HISTORIAL REPRODUCCION). | Ninguna. |
| Mínimos: 10 relaciones | Cumple | `main.tex` §3 (12 relaciones binarias). | Ninguna. |
| Mínimos: 10 consultas documentadas | Cumple | `03_sql/03_consultas.sql` C1–C10; `main.tex` §7. | Ninguna (salvo primeras filas, fila §8 guía). |
| Mínimos: 2 vistas | Cumple | `03_sql/04_vistas.sql` (9 vistas). | Ninguna. |
| Mínimos: 2 SP + 1 función + 2 triggers | Cumple | `03_sql/05_programacion.sql` (2 SP, 1 función, 7 triggers); PR-00 15/9/2/1/7. | Ninguna. |
| Cualitativo: E-R validado contra RN | Cumple | `main.tex` §§2–4: cardinalidad/participación por RN; reducción M:N/débil/IS-A en §4. | Ninguna. |
| Cualitativo: normalización DF/candidatas/≥3FN por esquema | Parcial | Ver fila §5 guía (DF/cierres/1–3FN/FNBC presentes; candidatas UK menores no enumeradas en cuadro de claves). | Completar candidatas UK o nota (opcional, menor). |
| Cualitativo: desnormalizaciones justificadas | Cumple | Sin atributo almacenado derivado: duración de álbum calculada por `SUM(duracion_segundos)` (RN-12 + §4 con antecedente breve). | Ninguna. |
| Cualitativo consultas: ≥2 de 3+ tablas | Cumple | C2 (4), C3 (3), C5 (4), C6 (4), C7 (4), C9 (4), C10 (3) en `03_consultas.sql`. | Ninguna. |
| Cualitativo: GROUP BY/HAVING | Cumple | C4 `GROUP BY … HAVING SUM(…)>7200`; C7 `HAVING COUNT(*)>=…`. | Ninguna. |
| Cualitativo: subconsulta | Cumple | C7 subconsulta escalar en `HAVING`; C10 `NOT EXISTS` correlacionada; derivadas en C2/C6. | Ninguna. |
| Cualitativo: NOT EXISTS / división | Cumple | C4 y C10 antijoin con `NOT EXISTS`. | Ninguna. |
| Cualitativo: rango de fechas | Cumple | C1 (30 días), C6 (30 días), C8 (oct.–nov. 2026), C9 (último año). | Ninguna. |
| Álgebra relacional ≥3 consultas | Cumple | `main.tex` §7.2: C1, C4, C10 (π/σ/⋈/γ/τ/antijoin). | Ninguna. |
| Vistas con propósito (pregunta F10/actor) | Cumple | `main.tex` §7 tabla de 9 vistas con propósito y RF/RN; `04_vistas.sql`. | Ninguna. |
| Cada objeto almacenado justificado en RF/RN que el DDL no resuelve | Cumple | `main.tex` §8: SP atomicidad, función dinámica, triggers por límite CHECK (C4 `ON DELETE CASCADE`) y auditoría; `05_programacion.sql`. | Ninguna. |
| ≥1 trigger de regla + ≥1 de auditoría | Cumple | Regla: `trg_calificacion_bi/bu` (RN-08), `trg_historial_bi/bu` (RN-10), `trg_cancion_artista_bd/bu` (RN-04). Auditoría: `trg_calificacion_au` → `auditoria_calificacion` (RN-13). | Ninguna. |
| Datos: 10/tabla y 30 transaccional principal | Parcial | Desechable 3310 tras `02`: usuario 83, oyente 30, artista 50, álbum 136, canción 482, `cancion_artista` 482, playlist 20, `playlist_cancion` 149, historial 271 (≥30), calificación 55, favorito 10, auditoría 12, seguir 28 — **excepto** género 9 y disquera 3 (<10). Integridad: 0 segundos>duración, 0 calificación sin historial, 0 canciones sin género ni autor. La guía exceptúa «catálogo de dominio menor (tipos, estados)»; género encaja mejor que disquera (subtipo de negocio). | Defender excepción por escrito o ampliar seed (género/disquera) con revalidación de conteos/documento. Decisión de Coordinación. |
| Scripts 01–05 desde cero sin errores, en orden | Cumple | Revalidación desechable 3310 (MySQL 8.0.46, sin base previa): `01_ddl` exit 0, `02_dml` exit 0, `03_consultas` exit 0, `04_vistas` exit 0, `05_programacion` exit 0. Comando tipo: `mysql -h 127.0.0.1 -P 3310 -u root < 03_sql/0X_*.sql`. | Repetir en el computador de sustentación (ensayo). |
| Triggers creados en 05 después de datos | Cumple | `main.tex` §6 orden; encabezados `02_dml_datos.sql` (datos sin disparadores) y `05_programacion.sql` (después de datos). | Ninguna. |
| `06_pruebas.sql`: PR-00 primero; PASS/rechazo por objeto con esperado | Cumple | `06_pruebas.sql` PR-00 inicial (15/9/2/1/7 en 3310). PASS en lote: 27 sentencias, 0 errores (SP oyente/canción, función con/sin historial, auditoría 4→2, historial válido, coautoría válida). Rechazos uno por uno 9/9 con código esperado y sin escritura parcial: 1062×1 (PR-07), 1452×1 (PR-08), 1644×7 (PR-09–PR-15). | Ninguna. |
| Estilo: encabezado, nomenclatura, restricciones con nombre (§9 lineamientos vía guía §5.4) | Cumple | `01_ddl.sql`–`06_pruebas.sql`: encabezados Proyecto/Archivo/Contenido/Motor y constraints `pk_/fk_/uq_/ck_/ix_` nombrados. | Ninguna. |
| Frontend en Python dentro de `05_frontend/`, conectado a la BD de los scripts, sin datos fuera de ella | Cumple | `05_frontend/app.py` (Flask+Jinja+PyMySQL), `requirements.txt` (Flask 3.1.3, PyMySQL 1.2.4, python-dotenv 1.2.4); conexión solo MySQL; smoke contra BD desechable 3310 (scripts 01–05) = `OK`. | Ninguna. |
| SQL parametrizado para datos de usuario (f-string con input = No cumple) | Cumple | Auditoría `app.py`: todo input viaja como `%s` (incl. `patron LIKE` como parámetro). Únicos f-strings SQL sin input y justificados en comentarios: marcadores `%s` (`_enriquecer_canciones`, cast por nº de ids), `clausula_where` de fragmentos constantes (solo `%s`), lista fija `columnas_cancion`. Invocación SP/función también parametrizada (`CALL sp_registrar_oyente(%s,…)`, `SELECT fn_recomendar_cancion(%s)`). Sin concatenación de entrada encontrada. | Ninguna. Mantener criterio en defensas del código. |
| `LEEME.txt` completo (versión, dependencias, pasos) | Cumple | `05_frontend/LEEME.txt`: Python ≥3.11, MySQL 8.0.16+, dependencias, orden 01–05, `.env`/`.env.example`, venv, cuentas demo, qué demuestra, smoke. | Ninguna. |
| Demo consulta filtrada por dato de usuario | Cumple | `GET /api/canciones?q=…&genero=…` parametrizado (`app.py`); smoke cubre búsqueda por título y género. | Ninguna. |
| Escritura con error de RN visible sin cerrarse | Cumple | Calificación: 400 JSON (calificacion), 403 JSON (sin historial previo; disparador RN-08 devuelve mensaje), 200 tras reproducir; registro oyente duplicado → 409 JSON. Smoke `OK` en 3310. | Ninguna. |
| Invocación de SP/función desde frontend | Cumple | `GET /api/recomendacion` → `fn_recomendar_cancion` (RF-07/RN-11); `POST /api/registro-oyente` → `sp_registrar_oyente` (RF-01/RN-01). | Ninguna. |
| Credenciales de conexión fuera del código fuente | Cumple | `app.py` lee `DB_HOST/DB_PORT/DB_USER/DB_PASSWORD/DB_NAME` solo de entorno (`.env.example`); sin contraseña en código. Observación: `FLASK_SECRET_KEY` tiene fallback débil `"change-me"` en código — fijar por entorno en la demo. | Fijar `FLASK_SECRET_KEY` por entorno (menor, no bloqueante de conexión BD). |
| `modelo_ER.pdf` coherente con `01_ddl.sql` | Cumple | `02_modelos/modelo_ER.pdf` (1 pág., recompilado): 15 tablas/nombres DDL (`er_diagram.tex`: `jamendo_id`, segundos, género directo, `calificacion` única columna, tabla `favorito`, auditoría sin FK). | Ninguna. |
| `modelo_EER.mwb` válido | No cumple | **Ausente** en `02_modelos/` (solo `modelo_EER.mwb.LEEME.txt`). No se falsificó binario. | **BLOQUEANTE:** generar en Workbench desde `01_ddl.sql` (reverse engineer de `hell_music` con 15 tablas) siguiendo `modelo_EER.mwb.LEEME.txt` pasos 1–7 y guardar como `02_modelos/modelo_EER.mwb`. |
| Presentación ≤8 diapositivas sin portada | Cumple | `04_sustentacion/presentacion.pdf` recompilado: 9 págs. = 1 portada + 8 contenido. | Ninguna. |
| Guion/demo 01→05 + PR-00 + 2 consultas + trigger cumple/viola en 5 min | Parcial | `presentacion.tex`: mapa de demo (01–05, PR-00, 2 consultas del docente, disparador cumple/viola, frontend) y notas cronometradas pitch 4/demo 5/preguntas 3 (+2 frontend). Falta constancia de ensayo cronometrado en otro computador/servidor sin base. | Ensayar con temporizador en equipo distinto y ajustar tiempos (pendiente compañeros). |

## Revalidación ejecutada en esta pasada (2026-12-14)

- Instancia desechable nueva MySQL 8.0.46 en `C:\RTemp\opencode\final-literal-data`
  (puerto 3310, datadir temporal `--initialize-insecure`). Runtime 3307/5000
  no tocado. Servidor desechable puede quedar arriba (3310/5002) para revisión.
- `01→02→04→05` y `03` por cliente `mysql`: exit 0 sin errores (orden de
  ejecución del documento: 01, 02, 03, 04, 05).
- PR-00: **15 tablas / 9 vistas / 2 procedimientos / 1 función / 7 disparadores**.
- Conteos tras `02`: usuario 83, oyente 30, artista 50, disquera 3, género 9,
  álbum 136, canción 482 (Jamendo), `cancion_artista` 482, playlist 20,
  `playlist_cancion` 149, historial 271, calificación 55, favorito 10, seguir 28,
  auditoría 12. Integridad 0/0/0/0 (segundos>duración; calificación
  sin historial; canción sin género ni autor; favorito duplicado).
- Consultas: C1=10, C2=17, C3=29, C4=1, C5=10, C6=48, C7=10, C8=6, C9=1,
  C10=20 (≤ acotadas del documento). `03_consultas.sql` completo exit 0.
- `06_pruebas.sql` PASS en lote sin errores; 9 rechazos uno por uno con
  códigos 1062/1452/1644×7 y verificaciones posteriores sin escritura parcial.
- Frontend (`tests/smoke_test.py` con BD desechable 3310): **OK**
  (login admin/oyente, inicio, búsqueda título/género, detalles, favorito,
  seguir, calificación 400/403/válida, recomendación por función, favoritos).
- PDFs recompilados con Tectonic 0.17.0: documento principal 23 págs.
  totales (22 sin portada, ≤25), presentación 9 págs. (1+8), `modelo_ER.pdf` 1 pág.;
  sin referencias `??`. Placeholders de captura conservados marcados (3 en
  texto extraído: Workbench §6 + frontend §13).

## Bloqueantes y pendientes (requieren compañeros/usuario)

1. **`modelo_EER.mwb` (bloqueante):** generar con Workbench desde
   `01_ddl.sql` según `02_modelos/modelo_EER.mwb.LEEME.txt`.
2. **Capturas reales (bloqueante de evidencia):** Workbench Output 01–05/PR-00
   (§6) y 3 pantallas frontend (§13); reemplazar placeholders y recompilar.
3. **Número de equipo (bloqueante de envío):** confirmar `EquipoXX`;
   renombrar `ProyectoBD_GA_EquipoXX_Final.pdf/.zip` (hoy `Equipo01` provisional)
   y portada si aplica.
4. **Primeras filas del §8-guía:** mini-tablas por consulta o anexo (conteos ya
   coinciden; faltan filas impresas).
5. **Bitácora nominal por integrante:** validar filas §12 (la coevaluación se
   contrasta con la bitácora).
6. **Ensayo cronometrado** + reproducibilidad en otro computador/servidor sin
   la base (preparación dentro de los 12 min).
7. **Datos):** defender excepción género/disquera o ampliar seed mínimo.
