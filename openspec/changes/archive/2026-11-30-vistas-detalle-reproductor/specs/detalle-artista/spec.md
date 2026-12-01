# detalle-artista Specification

## Purpose

Perfil de artista con su lista de canciones y botón "Reproducir" por canción.

## Routes

| Route | Method | Description |
|-------|--------|-------------|
| `/artista/<id>` | GET | Renderiza plantilla Jinja del detalle de artista |
| `/api/artista/<id>` | GET | Devuelve entidad del artista + lista de canciones (JSON) |

## Requirements

### Requirement: RD-001 Artist profile loads

The system SHALL load artist metadata and its songs from `vw_artista_publico` and `vw_catalogo_canciones` by artist id.

#### Scenario: Happy path — artist exists with songs

- GIVEN artist id exists in `vw_artista_publico`
- WHEN client requests `GET /api/artista/<id>`
- THEN response includes artist fields (id, nombre, genero, descripcion) and a non-empty songs list
- AND HTTP status is 200

#### Scenario: Edge case — artist not found

- GIVEN artist id does not exist
- WHEN client requests `GET /api/artista/<id>`
- THEN response returns HTTP 404 with error message
- AND no songs list is returned

#### Scenario: Edge case — artist with no songs

- GIVEN artist id exists but has no associated songs
- WHEN client requests `GET /api/artista/<id>`
- THEN response includes artist fields and an empty songs list
- AND UI shows "Sin canciones" state

### Requirement: RD-002 Play button per song

The system MUST render a "Reproducir" button for each song in the artist's song list.

#### Scenario: Happy path — click play on song

- GIVEN artist detail page is rendered with song list
- WHEN user clicks "Reproducir" on a song
- THEN client sends `POST /api/reproduccion` with `id_cancion`, `segundos_escuchados`, `origen=ARTISTA`, and `id_artista_origen=<id>`
- AND player loads the song's audio file

#### Scenario: Edge case — song has no audio file

- GIVEN song's `ruta_archivo_audio` is null or empty
- WHEN rendering the song row
- THEN "Reproducir" button is disabled or hidden for that song

## Input / Output

**Input**: artist id (URL path param), optional authenticated session  
**Output**: HTML page (`GET /artista/<id>`) or JSON entity + songs (`GET /api/artista/<id>`)
