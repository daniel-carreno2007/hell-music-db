# detalle-playlist Specification

## Purpose

Detalle de playlist con sus canciones y botón "Reproducir" por canción.

## Routes

| Route | Method | Description |
|-------|--------|-------------|
| `/playlist/<id>` | GET | Renderiza plantilla Jinja del detalle de playlist |
| `/api/playlist/<id>` | GET | Devuelve entidad de la playlist + lista de canciones (JSON) |

## Requirements

### Requirement: RP-001 Playlist details load

The system SHALL load playlist metadata and its songs from `vw_playlist_publica` and `vw_catalogo_canciones` by playlist id.

#### Scenario: Happy path — playlist exists with songs

- GIVEN playlist id exists in `vw_playlist_publica`
- WHEN client requests `GET /api/playlist/<id>`
- THEN response includes playlist fields (id, nombre, descripcion, id_creador) and a non-empty songs list
- AND HTTP status is 200

#### Scenario: Edge case — playlist not found

- GIVEN playlist id does not exist
- WHEN client requests `GET /api/playlist/<id>`
- THEN response returns HTTP 404 with error message

#### Scenario: Edge case — playlist with no songs

- GIVEN playlist id exists but has no songs
- WHEN client requests `GET /api/playlist/<id>`
- THEN response includes playlist fields and an empty songs list
- AND UI shows "Sin canciones" state

### Requirement: RP-002 Play button per song

The system MUST render a "Reproducir" button for each song in the playlist's song list.

#### Scenario: Happy path — click play on song

- GIVEN playlist detail page is rendered with song list
- WHEN user clicks "Reproducir" on a song
- THEN client sends `POST /api/reproduccion` with `id_cancion`, `segundos_escuchados`, `origen=PLAYLIST`, and `id_playlist_origen=<id>`
- AND player loads the song's audio file

#### Scenario: Edge case — song has no audio file

- GIVEN song's `ruta_archivo_audio` is null or empty
- WHEN rendering the song row
- THEN "Reproducir" button is disabled or hidden for that song

## Input / Output

**Input**: playlist id (URL path param), optional authenticated session  
**Output**: HTML page (`GET /playlist/<id>`) or JSON entity + songs (`GET /api/playlist/<id>`)
