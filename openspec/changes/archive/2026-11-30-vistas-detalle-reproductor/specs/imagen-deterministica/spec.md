# imagen-deterministica Specification

## Purpose

Generación de imágenes de entidad (álbum, artista) determinísticas desde su id, sin fuentes externas, coherentes entre recargas.

## Routes

None — helper function used by detail page templates; no dedicated endpoint.

## Requirements

### Requirement: RI-001 Deterministic image generation

The system MUST generate an image for an album or artist from its id using a pure function (hash → CSS gradient or inline SVG).

#### Scenario: Happy path — same id yields same image

- GIVEN an album or artist id
- WHEN the detail page is rendered twice for the same id
- THEN the generated image (SVG inline or CSS gradient) is identical on both renders
- AND no external image URL is requested

#### Scenario: Edge case — different ids yield different images

- GIVEN two different entity ids
- WHEN images are generated for both
- THEN the images are visually distinct (different gradient colors or SVG content)

#### Scenario: Edge case — no network dependency

- GIVEN the browser is offline
- WHEN the detail page is rendered
- THEN the entity image still displays correctly (no broken image from external source)

## Input / Output

**Input**: entity id (string)  
**Output**: inline SVG string or CSS gradient definition (used in `style` attribute or `<style>` block)
