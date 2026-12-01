# reproduccion Delta Specification

## Purpose

Delta spec: extiende `POST /api/reproduccion` para aceptar los nuevos orígenes de reproducción `ARTISTA`, `PLAYLIST`, `USUARIO` desde las vistas de detalle.

## Modified Requirements

### Requirement: RR-001 Valid reproduction origins (MODIFIED)

The system SHALL accept `origen` values `PLAYLIST`, `RECOMENDACION`, `BUSQUEDA`, `ALBUM`, `OTRO`, `ARTISTA`, `PLAYLIST`, `USUARIO` in `POST /api/reproduccion`.

(Previously: valid origins were `PLAYLIST`, `RECOMENDACION`, `BUSQUEDA`, `ALBUM`, `OTRO` only.)

#### Scenario: Unchanged — existing origins still accepted

- GIVEN client sends `POST /api/reproduccion` with `origen=ALBUM` (or PLAYLIST, RECOMENDACION, BUSQUEDA, OTRO)
- WHEN request body includes `id_cancion` and `segundos_escuchados`
- THEN request is accepted and reproduction is recorded
- AND HTTP status is 200

#### Scenario: Updated — new origin ARTISTA accepted

- GIVEN client sends `POST /api/reproduccion` with `origen=ARTISTA`
- WHEN request body includes `id_cancion`, `segundos_escuchados`, and `id_artista_origen`
- THEN request is accepted and reproduction is recorded with origen ARTISTA
- AND HTTP status is 200

#### Scenario: Updated — new origin USUARIO accepted

- GIVEN client sends `POST /api/reproduccion` with `origen=USUARIO`
- WHEN request body includes `id_cancion`, `segundos_escuchados`, and `id_usuario_origen`
- THEN request is accepted and reproduction is recorded with origen USUARIO
- AND HTTP status is 200

#### Scenario: Edge case — invalid origin rejected

- GIVEN client sends `POST /api/reproduccion` with `origen=DESCARGA` (not in valid set)
- WHEN request is submitted
- THEN request is rejected with HTTP 400
- AND response includes error message listing valid origins

## Routes Modified

| Route | Method | Change |
|-------|--------|--------|
| `/api/reproduccion` | POST | `ORIGENES_VALIDOS` extended with `ARTISTA`, `USUARIO` (`PLAYLIST` already present) |

## Input / Output

**Input**: `id_cancion`, `segundos_escuchados`, `origen`, and optional origin-specific id (`id_album_origen`, `id_artista_origen`, `id_playlist_origen`, `id_usuario_origen`)  
**Output**: HTTP 200 on success, HTTP 400 on invalid origin or missing fields
