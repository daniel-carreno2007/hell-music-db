# Propuesta: Vistas de detalle (álbum, artista, usuario, playlist)

## Intent

Agregar al reproductor web vistas de detalle para álbum, artista, usuario y playlist, cada una con botón "Reproducir" por canción, sin romper el panel de administración ni las rutas base (`/`, `/login`, `/api/canciones`, `/api/reproduccion`). Las imágenes de álbum y artista deben ser determinísticas (generadas desde su id, sin fuentes externas) y coherentes: mismo id = misma imagen siempre.

## Scope

### In scope
- Rutas GET `/album/<id>`, `/artista/<id>`, `/usuario/<id>`, `/playlist/<id>` con plantillas Jinja.
- Endpoints JSON `/api/album/<id>`, `/api/artista/<id>`, `/api/usuario/<id>`, `/api/playlist/<id>` que devuelven entidad + canciones.
- Botón "Reproducir" por canción que llame a `POST /api/reproduccion` (origen `ALBUM`/`ARTISTA`/`PLAYLIST`/`USUARIO`).
- Imágenes determinísticas de álbum y artista generadas desde su id (SVG inline / CSS gradiente), sin imágenes externas.
- UI en español, tema oscuro tipo Spotify, sin librerías ni CDNs.
- Reutilizar `base_app.html` y `player.js`; reproductor base intacto.

### Out of scope
- Edición/creación de álbumes, artistas, usuarios o playlists.
- Seguir/dejar de seguir artistas, likes, cola compartida entre dispositivos.
- Cambios al esquema SQL o a las vistas existentes.

## Capabilities

### New capabilities
- `detalle-album`: vista de álbum con lista de canciones y reproducción.
- `detalle-artista`: perfil de artista con sus canciones y reproducción.
- `detalle-usuario`: perfil de usuario con actividad/reproducciones.
- `detalle-playlist`: detalle de playlist con canciones y reproducción.
- `imagen-deterministica`: generación de imágenes de entidad desde su id.

### Modified capabilities
- `reproduccion`: agregar orígenes `ARTISTA`, `PLAYLIST`, `USUARIO` a `ORIGENES_VALIDOS` (delta en `app.py`).

## Approach

- Aprovechar vistas existentes: `vw_album_detalle`, `vw_artista_publico`, `vw_usuario_publico`, `vw_oyente_publico`, `vw_playlist_publica`, `vw_catalogo_canciones`, `vw_reproduccion_analitica`.
- Cada detalle consulta su entidad y sus canciones; renderiza en plantilla propia que extiende `base_app.html`.
- Botón "Reproducir" envía `POST /api/reproduccion` con `id_cancion`, `segundos_escuchados`, `origen` y, cuando corresponda, `id_playlist_origen`.
- Imagen determinística: hash del id → paleta de gradiente CSS o SVG inline; mismo id = misma imagen siempre.
- Reutilizar reproductor base (`audio#audio`, controles de `player.js`) sin modificar `/` ni `/login`.

## Affected Areas

| Area | Impact | Description |
|------|--------|-------------|
| `web/app.py` | Modified | 4 rutas detalle + 4 endpoints API + orígenes de reproducción. |
| `web/templates/` | New | `detalle_album.html`, `detalle_artista.html`, `detalle_usuario.html`, `detalle_playlist.html`. |
| `web/static/css/app.css` | Modified | Estilos de tarjetas de detalle, listas de canciones, botón reproducir, imágenes de entidad. |
| `web/static/js/player.js` | Unchanged | Reutilizado tal cual (no se toca). |
| `web/templates/base_app.html` | Unchanged | Shell y reproductor base sin cambios. |
| `web/templates/admin.html` | Unchanged | Sin cambios (no se toca el panel admin). |
| SQL / vistas | Unchanged | Se consultan vistas existentes; no hay migraciones. |

## Risks

| Risk | Likelihood | Mitigation |
|------|------------|------------|
| Origen de reproducción no permitido (`400`) | Medium | Agregar `ARTISTA`, `PLAYLIST`, `USUARIO` a `ORIGENES_VALIDOS`. |
| Imagen no coherente entre recargas | Low | Generar desde id con función pura (hash → gradiente/SVG). |
| Romper reproductor base o panel admin | Low | No tocar `player.js`, `base_app.html`, `admin.html`, `/`, `/login`, `/api/canciones`, `/api/reproduccion`. |
| Canción sin archivo de audio | Low | Validar `ruta_archivo_audio` antes de mostrar botón. |

## Rollback Plan

Desplegar la rama anterior (`main`) y desactivar las nuevas rutas/endpoints. No hay cambios de esquema ni datos, por lo que el retroceso es inmediato y reversible.

## Dependencies

- Vistas SQL existentes (`vw_*`) pobladas y `sql/07_web.sql` aplicada.
- Sesión de usuario autenticada (`api_login_required` en endpoints de detalle).

## Success Criteria

- [ ] Cada detalle carga entidad + canciones con botón "Reproducir" funcional.
- [ ] `POST /api/reproduccion` acepta orígenes `ALBUM`/`ARTISTA`/`PLAYLIST`/`USUARIO`.
- [ ] Misma imagen de álbum/artista siempre para un mismo id, sin fuentes externas.
- [ ] Rutas base y panel admin siguen funcionando sin regresiones.
- [ ] UI en español, tema oscuro, sin CDNs ni librerías externas.

## Decisiones abiertas (para validar con el usuario)

- ¿Exponer los detalles de playlist de cualquier usuario o solo las del oyente autenticado?
- ¿Mostrar en detalle de usuario solo reproducciones propias o también actividad de seguido?
