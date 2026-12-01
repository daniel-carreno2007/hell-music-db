# detalle-album Specification

## Purpose

Vista de detalle de álbum: muestra los datos del álbum y su lista de canciones, con botón "Reproducir" por canción.

## Routes

| Route | Method | Description |
|-------|--------|-------------|
| `/album/<id>` | GET | Renderiza plantilla Jinja del detalle de álbum |
| `/api/album/<id>` | GET | Devuelve entidad del álbum + lista de canciones (JSON) |

## Requirements

### Requirement: RA-001 Album details load

The system SHALL load album metadata and its songs from `vw_album_detalle` and `vw_catalogo_canciones` by album id.

#### Scenario: Happy path — album exists with songs

- GIVEN album id exists in `vw_album_detalle`
- WHEN client requests `GET /api/album/<id>`
- THEN response includes album fields (id, titulo, artista, ano, genero) and a non-empty songs list
- AND HTTP status is 200

#### Scenario: Edge case — album not found

- GIVEN album id does not exist
- WHEN client requests `GET /api/album/<id>`
- THEN response returns HTTP 404 with error message
- AND no songs list is returned

#### Scenario: Edge case — album with no songs

- GIVEN album id exists but has no associated songs
- WHEN client requests `GET /api/album/<id>`
- THEN response includes album fields and an empty songs list
- AND UI shows "Sin canciones" state

### Requirement: RA-002 Play button per song

The system MUST render a "Reproducir" button for each song in the album list.

#### Scenario: Happy path — click play on song

- GIVEN album detail page is rendered with song list
- WHEN user clicks "Reproducir" on a song
- THEN client sends `POST /api/reproduccion` with `id_cancion`, `segundos_escuchados`, `origen=ALBUM`, and `id_album_origen=<id>`
- AND player loads the song's audio file

#### Scenario: Edge case — song has no audio file

- GIVEN song's `ruta_archivo_audio` is null or empty
- WHEN rendering the song row
- THEN "Reproducir" button is disabled or hidden for that song

## Input / Output

**Input**: album id (URL path param), optional authenticated session  
**Output**: HTML page (`GET /album/<id>`) or JSON entity + songs (`GET /api/album/<id>`)
