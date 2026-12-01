# detalle-usuario Specification

## Purpose

Perfil de usuario con su actividad/reproducciones recientes.

## Routes

| Route | Method | Description |
|-------|--------|-------------|
| `/usuario/<id>` | GET | Renderiza plantilla Jinja del detalle de usuario |
| `/api/usuario/<id>` | GET | Devuelve entidad del usuario + actividad/reproducciones (JSON) |

## Requirements

### Requirement: RU-001 User profile loads

The system SHALL load user profile data from `vw_usuario_publico` by user id.

#### Scenario: Happy path — user exists

- GIVEN user id exists in `vw_usuario_publico`
- WHEN client requests `GET /api/usuario/<id>`
- THEN response includes user fields (id, nombre, email, fecha_registro)
- AND HTTP status is 200

#### Scenario: Edge case — user not found

- GIVEN user id does not exist
- WHEN client requests `GET /api/usuario/<id>`
- THEN response returns HTTP 404 with error message

### Requirement: RU-002 User activity / reproductions list

The system SHALL load the user's recent reproductions from `vw_reproduccion_analitica` filtered by user id.

#### Scenario: Happy path — user has reproduction history

- GIVEN user id has entries in `vw_reproduccion_analitica`
- WHEN client requests `GET /api/usuario/<id>`
- THEN response includes a list of reproductions with song title, album, fecha, and segundos_escuchados

#### Scenario: Edge case — user has no activity

- GIVEN user id exists but has no reproductions
- WHEN client requests `GET /api/usuario/<id>`
- THEN response includes an empty reproductions list
- AND UI shows "Sin actividad reciente" state

## Input / Output

**Input**: user id (URL path param), authenticated session required  
**Output**: HTML page (`GET /usuario/<id>`) or JSON entity + activity (`GET /api/usuario/<id>`)
