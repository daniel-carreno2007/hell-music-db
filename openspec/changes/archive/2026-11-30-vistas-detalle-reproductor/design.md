# Design: Vistas de detalle (álbum, artista, usuario, playlist)

## Technical Approach

Cuatro nuevas rutas GET (`/album/<id>`, `/artista/<id>`, `/usuario/<id>`, `/playlist/<id>`) y sus endpoints API (`/api/...`) que consultan vistas SQL existentes (`vw_album_detalle`, `vw_artista_publico`, `vw_usuario_publico`, `vw_playlist_publica`, `vw_catalogo_canciones`, `vw_reproduccion_analitica`) y renderizan plantillas Jinja que extienden `base_app.html`. Cada detalle incluye botón "Reproducir" por canción que llama `POST /api/reproduccion` con el origen correspondiente. Imágenes determinísticas vía gradiente CSS desde hash del id.

## Architecture Decisions

| Decision | Choice | Alternatives considered | Rationale |
|----------|--------|------------------------|-----------|
| Auth on detail routes | `@login_required` (HTML), `@api_login_required` (API) | Public access | `base_app.html` depende de `session`; todo el sitio requiere login. Consistencia con `/` y `/api/*`. |
| Data source | Vistas SQL existentes desde Flask | Nuevas vistas SQL | Patrón actual de `app.py`; out of scope cambiar esquema; views ya tienen los datos. |
| Imagen determinística | CSS gradiente `gradiente-N` via `hashlib.md5(id) % 8` | Inline SVG con colores hash | Reusa clases existentes de `app.css` y patrón de `player.js.claseGradiente`. Sin CSS nuevo, sin fuentes externas. Determinístico entre procesos (a diferencia de `hash()` de Python). |
| Play button en detalle | JS nuevo `web/static/js/detail.js` | Modificar `player.js` | `player.js` está prohibido tocar y tiene guard de retorno temprano si no existe `#vista-inicio`. Nuevo módulo apunta al `audio#audio` compartido de `base_app.html`. |
| `origen` en reproduccion | `ALTER TABLE` CHECK `ck_rep_origen` añade `ARTISTA`, `USUARIO` | Mapear a `ALBUM`/`OTRO` en app | Sin el CHECK, MySQL rechaza el `INSERT`. Cambio aditivo, sin pérdida de datos. `PLAYLIST` ya existe. |
| Id de origen específico | Solo guardar `origen` (+ `id_playlist_origen` para PLAYLIST) | Añadir columnas `id_album_origen` etc. | No existen columnas para artista/usuario/álbum; `id_cancion` identifica lo reproducido y `origen` de dónde. |

## Data Flow

```
Usuario clic "Reproducir" en detalle
      │
      ▼
detail.js lee data-id-cancion y data-origen del boton
      │
      ├─► POST /api/reproduccion {id_cancion, segundos_escuchados, origen}
      │       └─► app.py valida ORIGENES_VALIDOS, INSERT reproduccion
      │
      └─► audio.src = ruta_archivo_audio; audio.play()
              └─► player bar (base_app.html) se actualiza via DOM
```

Carga de detalle:
```
GET /album/<id> ──► Flask: vw_album_detalle + vw_catalogo_canciones (WHERE id_album)
      │
      ▼
  detalle_album.html (extiende base_app.html)
      ├─► Portada: gradiente hash(id_album)
      ├─► Lista: fila por canción con botón reproducir (origen=ALBUM)
      └─► Estado vacío: "Sin canciones"
```

## File Changes

| File | Action | Description |
|------|--------|-------------|
| `web/app.py` | Modify | 4 rutas GET detalle + 4 endpoints API GET + `ORIGENES_VALIDOS` += ARTISTA, USUARIO |
| `web/templates/detalle_album.html` | Create | Detalle de álbum, extiende base_app.html |
| `web/templates/detalle_artista.html` | Create | Detalle de artista, extiende base_app.html |
| `web/templates/detalle_usuario.html` | Create | Detalle de usuario, extiende base_app.html |
| `web/templates/detalle_playlist.html` | Create | Detalle de playlist, extiende base_app.html |
| `web/static/js/detail.js` | Create | Manejadores de play, POST /api/reproduccion, `audio.src` |
| `web/static/css/app.css` | Modify | Clases detalle: `.vista-detalle`, `.detalle-cabecera`, `.detalle-portada`, `.detalle-lista`, `.boton-reproducir-detalle` |
| `web/tests/smoke_test.py` | Modify | Cubre GET /album/<id> y reproducción desde detalle |
| `sql/07_web.sql` (migración) | Modify | `ALTER TABLE reproduccion` amplía `CHECK ck_rep_origen` con ARTISTA, USUARIO |

## Interfaces / Contracts

Endpoints JSON (GET, `api_login_required`):

- `GET /api/album/<id_album>` → `{album, canciones, imagen}`; 404 si no existe.
- `GET /api/artista/<id_artista>` → `{artista, canciones, imagen}`; 404 si no existe.
- `GET /api/usuario/<id_usuario>` → `{usuario, reproducciones}`; 404 si no existe; requiere sesión.
- `GET /api/playlist/<id_playlist>` → `{playlist, canciones}`; 404 si no existe.

`POST /api/reproduccion` (ya existe): acepta `origen` ∈ {PLAYLIST, RECOMENDACION, BUSQUEDA, ALBUM, OTRO, ARTISTA, USUARIO}. Cuerpo: `{id_cancion, segundos_escuchados, origen}`. Devuelve 200 o 400.

## Testing Strategy

| Layer | What to Test | Approach |
|-------|-------------|----------|
| Unit | Cada endpoint API detalle | `app.test_client()`, login como oyente, assert 200 + JSON estructura, assert 404 id inexistente |
| Integration | Ruta HTML detalle renderiza | `test_client.get("/album/<id>")`, assert 200, assert título de entidad en HTML |
| E2E | Reproducir desde detalle | Login, GET detalle, extraer id_cancion, POST /api/reproduccion con origen, assert 200 + `ok: true` |

Extend `web/tests/smoke_test.py`: al menos una ruta de detalle (GET) y una reproducción desde detalle (POST /api/reproduccion con origen ALBUM/ARTISTA/PLAYLIST/USUARIO).

## Threat Matrix

`N/A` — no hay cambio de routing de seguridad, comandos de shell, subprocessos, automatización VCS/PR, clasificación de ejecutables ni integración de procesos. Las nuevas rutas son GET estándar y el POST a `/api/reproduccion` ya existe; solo se amplía el dominio de `origen`.

## Migration / Rollout

- Migración: `ALTER TABLE reproduccion` para ampliar `CHECK ck_rep_origen` con `ARTISTA`, `USUARIO` (ejecutar en `sql/07_web.sql`, idempotente).
- Rollback: desplegar rama anterior; las rutas nuevas se desactivan. Sin cambios de datos ni esquema destructivo.

## Open Questions

- [ ] ¿Exponer playlists de cualquier usuario o solo las del oyente autenticado?
- [ ] ¿Mostrar en detalle de usuario solo reproducciones propias o también actividad de seguido?