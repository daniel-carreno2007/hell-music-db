# Archive Report — vistas-detalle-reproductor

**Change**: `vistas-detalle-reproductor`
**Archived to**: `openspec/changes/archive/2026-11-30-vistas-detalle-reproductor/`
**Date**: 2026-11-30
**Store mode**: openspec
**Status**: ARCHIVED (no commit performed)

---

## 1. Resumen del cambio implementado

Se agregaron al reproductor web de Hell Music las vistas de detalle para álbum, artista, usuario y playlist, cada una con botón "Reproducir" por canción, imágenes determinísticas de álbum y artista generadas desde su id (sin fuentes externas), y ampliación del dominio de orígenes de reproducción (`ARTISTA`, `USUARIO`) en el CHECK `ck_rep_origen` de la tabla `reproduccion`.

Se reutilizaron vistas SQL existentes (`vw_album_detalle`, `vw_artista_publico`, `vw_usuario_publico`, `vw_playlist_publica`, `vw_catalogo_canciones`, `vw_reproduccion_analitica`) y el reproductor base (`base_app.html`, `player.js`) sin modificaciones.

**Áreas afectadas**:
- `web/app.py`: 4 rutas GET detalle + 4 endpoints API GET + `ORIGENES_VALIDOS` extendido.
- `web/templates/detalle_album.html`, `detalle_artista.html`, `detalle_usuario.html`, `detalle_playlist.html`: nuevas plantillas Jinja.
- `web/static/js/detail.js`: nuevo módulo de reproducción desde detalle.
- `web/static/css/app.css`: clases de detalle (`.vista-detalle`, `.detalle-portada`, `.detalle-lista`, `.boton-reproducir-detalle`, `.gradiente-N`).
- `web/tests/smoke_test.py`: pruebas de detalle y reproducción desde detalle.
- `sql/08_web_detalle.sql`: migración idempotente que amplía `CHECK ck_rep_origen` con `ARTISTA`, `USUARIO`.

---

## 2. Artefactos de planificación (confirmados bajo openspec/changes/vistas-detalle-reproductor/)

Todos los artefactos de planificación están presentes y fueron movidos al archivo:

| Artefacto | Ruta | Estado |
|-----------|------|--------|
| proposal.md | `openspec/changes/vistas-detalle-reproductor/proposal.md` | ✅ |
| design.md | `openspec/changes/vistas-detalle-reproductor/design.md` | ✅ |
| tasks.md | `openspec/changes/vistas-detalle-reproductor/tasks.md` | ✅ |
| spec: reproduccion | `openspec/changes/vistas-detalle-reproductor/specs/reproduccion/spec.md` | ✅ |
| spec: imagen-deterministica | `openspec/changes/vistas-detalle-reproductor/specs/imagen-deterministica/spec.md` | ✅ |
| spec: detalle-usuario | `openspec/changes/vistas-detalle-reproductor/specs/detalle-usuario/spec.md` | ✅ |
| spec: detalle-playlist | `openspec/changes/vistas-detalle-reproductor/specs/detalle-playlist/spec.md` | ✅ |
| spec: detalle-artista | `openspec/changes/vistas-detalle-reproductor/specs/detalle-artista/spec.md` | ✅ |
| spec: detalle-album | `openspec/changes/vistas-detalle-reproductor/specs/detalle-album/spec.md` | ✅ |

---

## 3. Archivos creados y modificados en el working tree (sin commit)

### Modificados (tracked)
| Archivo | Tipo de cambio |
|---------|----------------|
| `web/app.py` | Modificado (rutas detalle, endpoints API, `ORIGENES_VALIDOS`) |
| `web/static/css/app.css` | Modificado (clases de detalle) |
| `web/tests/smoke_test.py` | Modificado (pruebas de detalle y reproducción) |

### Nuevos (untracked)
| Archivo | Tipo de cambio |
|---------|----------------|
| `sql/08_web_detalle.sql` | Nuevo (migración idempotente CHECK `ck_rep_origen`) |
| `web/static/js/detail.js` | Nuevo (reproducción desde detalle) |
| `web/templates/detalle_album.html` | Nuevo (plantilla detalle álbum) |
| `web/templates/detalle_artista.html` | Nuevo (plantilla detalle artista) |
| `web/templates/detalle_usuario.html` | Nuevo (plantilla detalle usuario) |
| `web/templates/detalle_playlist.html` | Nuevo (plantilla detalle playlist) |
| `openspec/changes/vistas-detalle-reproductor/` (9 archivos) | Nuevo (artefactos SDD; movidos al archivo) |

**Nota**: Ningún cambio fue comiteado. El orchestrator decide cuándo commitear.

---

## 4. Estado de verificación

**Veredicto**: `PASS WITH WARNINGS` — sin bloqueos críticos.

No hay issues CRITICAL en el reporte de verificación. El cambio pasa la verificación con advertencias no bloqueantes que deben corregirse antes o después del commit, a criterio del mantenedor.

---

## 5. Warnings no bloqueantes

| # | Warning | Severidad | Descripción |
|---|---------|-----------|-------------|
| W1 | Cobertura parcial de smoke test | Baja | El smoke test cubre `GET /album/<id>` y reproducción con `origen=ALBUM`, pero no cubre exhaustivamente detalle de artista/usuario/playlist ni los orígenes `ARTISTA`/`USUARIO`/`PLAYLIST` en `POST /api/reproduccion`. |
| W2 | `segundos_escuchados=0` en detail.js | Baja | En `web/static/js/detail.js`, el valor enviado de `segundos_escuchados` puede ir en 0 en ciertos caminos de reproducción desde detalle, lo que registra reproducciones con duración cero. |
| W3 | Referencia desactualizada en design.md | Baja | `design.md` (sección Migration / Rollout) referencia `sql/07_web.sql` como destino de la migración, pero el archivo real creado es `sql/08_web_detalle.sql`. |

---

## 6. Integridad de archivos protegidos (confirmada)

`git diff` vacío para los archivos prohibidos — el panel de administración y el reproductor base quedaron intactos:

| Archivo protegido | `git diff` | Estado |
|-------------------|------------|--------|
| `web/templates/admin.html` | vacío | ✅ intacto |
| `web/templates/base_app.html` | vacío | ✅ intacto |
| `web/static/js/player.js` | vacío | ✅ intacto |
| `web/static/css/styles.css` | vacío | ✅ intacto |
| `web/templates/base.html` | vacío | ✅ intacto |

No hay regresiones en `/`, `/login`, `/api/canciones`, ni `/api/reproduccion` (estos endpoints siguen aceptando orígenes preexistentes y el panel admin funciona para admin y rechaza al oyente).

---

## 7. Próximos pasos pendientes

1. **Commit** (pendiente de decisión del mantenedor/orchestrator): commitear todos los archivos listados en la sección 3. No commitear todavía.
2. **Opcionalmente corregir los warnings**:
   - W1: Extender `web/tests/smoke_test.py` con detalle de artista/usuario/playlist y orígenes `ARTISTA`/`USUARIO`/`PLAYLIST`.
   - W2: Revisar `web/static/js/detail.js` para asegurar que `segundos_escuchados` se envíe con un valor válido (> 0) cuando corresponda.
   - W3: Corregir la referencia en `design.md` de `sql/07_web.sql` a `sql/08_web_detalle.sql`.
3. **Aplicar migración SQL**: ejecutar `sql/08_web_detalle.sql` en MySQL 8.0.46 para ampliar `CHECK ck_rep_origen` con `ARTISTA`, `USUARIO`.

---

## 8. Metadatos de archivo

| Campo | Valor |
|-------|-------|
| topic_key | `sdd/hell-music-db/vistas-detalle-reproductor/archive-report` |
| store | openspec |
| archive path | `openspec/changes/archive/2026-11-30-vistas-detalle-reproductor/` |
| commit | No realizado |
