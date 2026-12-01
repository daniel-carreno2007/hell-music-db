# Tasks: Vistas de detalle (álbum, artista, usuario, playlist)

## Review Workload Forecast

| Field | Value |
|-------|-------|
| Estimated changed lines | ~700 (additions + deletions) |
| 400-line budget risk | High |
| Chained PRs recommended | No |
| Suggested split | single PR (size:exception) |
| Delivery strategy | single-pr |
| Chain strategy | size-exception |

Decision needed before apply: Yes
Chained PRs recommended: No
Chain strategy: size-exception
400-line budget risk: High

### Work units

| Unit | Goal | Likely PR | Focused test command | Runtime harness | Rollback boundary |
|------|------|-----------|----------------------|-----------------|-------------------|
| 1 | Migration + origins + 4 API endpoints + 4 HTML routes + templates + assets + tests | single PR (size:exception) | `python web/tests/smoke_test.py` | Flask test_client + MySQL | Revert single PR branch; no schema data loss |

## Task table

| Id | Title | Affected files | Deps | Acceptance criteria | Est. lines |
|----|-------|----------------|------|---------------------|------------|
| 1.1 | Migración SQL: ampliar CHECK ck_rep_origen con ARTISTA y USUARIO (idempotente) | `sql/08_web_detalle.sql` (new) | — | Script reejecutable; `ALTER TABLE reproduccion` acepta `origen` ARTISTA/USUARIO; datos existentes intactos | 30 |
| 1.2 | Extender `ORIGENES_VALIDOS` y `POST /api/reproduccion` con nuevos orígenes | `web/app.py` | 1.1 | `ORIGENES_VALIDOS` incluye ARTISTA, USUARIO; origen invalido -> 400; id_*_origen opcional | 50 |
| 2.1 | Endpoint `GET /api/album/<id>` | `web/app.py` | 1.2 | 200 con {album, canciones, imagen}; 404 id inexistente; lista vacia si sin canciones | 35 |
| 2.2 | Endpoint `GET /api/artista/<id>` | `web/app.py` | 1.2 | 200 con {artista, canciones, imagen}; 404 si no existe | 35 |
| 2.3 | Endpoint `GET /api/usuario/<id>` | `web/app.py` | 1.2 | 200 con {usuario, reproducciones}; requiere sesion; 404 si no existe | 35 |
| 2.4 | Endpoint `GET /api/playlist/<id>` | `web/app.py` | 1.2 | 200 con {playlist, canciones}; 404 si no existe | 35 |
| 3.1 | Ruta `GET /album/<id>` (HTML, login_required) | `web/app.py` | 2.1 | Renderiza `detalle_album.html`; 200; titulo del album en HTML | 15 |
| 3.2 | Ruta `GET /artista/<id>` (HTML, login_required) | `web/app.py` | 2.2 | Renderiza `detalle_artista.html`; 200 | 15 |
| 3.3 | Ruta `GET /usuario/<id>` (HTML, login_required) | `web/app.py` | 2.3 | Renderiza `detalle_usuario.html`; 200 | 15 |
| 3.4 | Ruta `GET /playlist/<id>` (HTML, login_required) | `web/app.py` | 2.4 | Renderiza `detalle_playlist.html`; 200 | 15 |
| 4.1 | Template `detalle_album.html` (extends base_app.html) | `web/templates/detalle_album.html` | 3.1 | Portada gradiente hash(id); lista canciones; boton Reproducir data-origen=ALBUM; estado "Sin canciones" | 55 |
| 4.2 | Template `detalle_artista.html` | `web/templates/detalle_artista.html` | 3.2 | Portada gradiente hash(id); lista canciones; boton Reproducir data-origen=ARTISTA | 55 |
| 4.3 | Template `detalle_usuario.html` | `web/templates/detalle_usuario.html` | 3.3 | Lista reproducciones recientes; estado "Sin actividad reciente" | 45 |
| 4.4 | Template `detalle_playlist.html` | `web/templates/detalle_playlist.html` | 3.4 | Lista canciones; boton Reproducir data-origen=PLAYLIST; estado "Sin canciones" | 55 |
| 5.1 | Componente imagen deterministica: hash id -> gradiente CSS + SVG inline | `web/static/js/detail.js` (helper) | — | Mismo id = misma imagen; sin URLs externas; funciona offline | 40 |
| 5.2 | Clases CSS de detalle en app.css | `web/static/css/app.css` | 4.x | `.vista-detalle`, `.detalle-portada`, `.detalle-lista`, `.boton-reproducir-detalle`, `.gradiente-N` | 40 |
| 5.3 | `detail.js`: boton Reproducir por cancion -> `POST /api/reproduccion` | `web/static/js/detail.js` | 5.1, 5.2 | POST con id_cancion/segundos_escuchados/origen; disabled si `ruta_archivo_audio` vacia; `audio.src` + play | 70 |
| 6.1 | Pruebas SQL: CHECK acepta ARTISTA y USUARIO | `sql/` (test script) | 1.1 | INSERT origen ARTISTA y USUARIO aceptado; origen invalido rechazado | 20 |
| 6.2 | Extender `smoke_test.py`: ruta detalle GET + reproduccion desde detalle | `web/tests/smoke_test.py` | 3.x, 5.3 | `GET /album/<id>` 200; `POST /api/reproduccion` origen ALBUM 200 + `ok: true` | 45 |
| 7.1 | Documentacion (opcional) | `docs/` | — | Docs/RDF reflejan nuevas rutas y orígenes | 15 |

## Phase 1: Foundation / Data

- [ ] 1.1 Migracion SQL idempotente: CHECK ck_rep_origen + ARTISTA, + USUARIO
- [ ] 1.2 Extender ORIGENES_VALIDOS y manejo de origen en POST /api/reproduccion

## Phase 2: API endpoints de detalle

- [ ] 2.1 GET /api/album/<id>
- [ ] 2.2 GET /api/artista/<id>
- [ ] 2.3 GET /api/usuario/<id>
- [ ] 2.4 GET /api/playlist/<id>

## Phase 3: Rutas HTML de detalle

- [ ] 3.1 GET /album/<id>
- [ ] 3.2 GET /artista/<id>
- [ ] 3.3 GET /usuario/<id>
- [ ] 3.4 GET /playlist/<id>

## Phase 4: Templates Jinja

- [ ] 4.1 detalle_album.html
- [ ] 4.2 detalle_artista.html
- [ ] 4.3 detalle_usuario.html
- [ ] 4.4 detalle_playlist.html

## Phase 5: Assets (imagen, CSS, detail.js)

- [ ] 5.1 Componente imagen deterministica
- [ ] 5.2 Clases CSS detalle en app.css
- [ ] 5.3 detail.js boton Reproducir + POST /api/reproduccion

## Phase 6: Pruebas

- [ ] 6.1 Pruebas SQL CHECK constraint
- [ ] 6.2 Extender smoke_test.py

## Phase 7: Documentacion

- [ ] 7.1 Actualizar docs si corresponde

## Orden de ejecucion

1.1 → 1.2 (esquema/datos primero) → 2.x (endpoints API) → 3.x (rutas HTML) → 4.x (templates) → 5.x (assets) → 6.x (pruebas) → 7.1 (docs). Fase 2 y 3 dependen de 1.x; plantillas 4.x dependen de rutas 3.x; detail.js 5.3 depende de 5.1/5.2. Prohibido tocar: admin.html, base.html, styles.css, /admin, /, /login, /api/canciones, /api/reproduccion, base_app.html, player.js.
