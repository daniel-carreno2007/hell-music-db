# Hell Music — Base de Datos

Proyecto de Bases de Datos (UNAL, 2026-II): modelo relacional, DDL, DCL, seed,
consultas analíticas y pruebas para un reproductor de música tipo Spotify.

**Estado actual:** base de datos MySQL más reproductor web Flask estilo
Spotify, con página de inicio, búsqueda, géneros, favoritos (“Me gusta” como
playlist del sistema), seguimiento de artistas, calificaciones de 1 a 5 que
exigen una reproducción previa, páginas de detalle de álbum, artista, usuario
y playlist con héroes e imágenes de Jamendo, y el panel de administración
existente. El catálogo sincronizado desde Jamendo es la fuente de audio del
runtime verificado (ver la sección «Jamendo»).

**Motor objetivo:** MySQL 8.0.16+ / MariaDB 10.5+ (SQL estándar, sin PostgreSQL).

---

## Contenido

| Archivo | Descripción |
|---------|-------------|
| `sql/01_schema.sql` | DDL de las 20 tablas, claves, `CHECK`, `UNIQUE` e índices. |
| `sql/02_views.sql` | 10 vistas de privacidad y apoyo analítico. |
| `sql/03_roles.sql` | 6 roles y sus privilegios. |
| `sql/04_seed.sql` | Datos de demostración (5.000 reproducciones, 200 canciones locales, etc.). |
| `sql/05_queries.sql` | 9 consultas de negocio (P1–P9). |
| `sql/06_tests.sql` | 14 consultas de integridad, 30 pruebas negativas y 6 positivas. |
| `sql/07_web.sql` | Migración web: `usuario.es_admin`, precisión de `reproduccion` y cuentas demo con hash real. |
| `sql/08_web_detalle.sql` | Migración de detalle: orígenes `ARTISTA` y `USUARIO` en `reproduccion`. |
| `sql/09_hybrid_jamendo.sql` | Migración híbrida: `jamendo_id` UNIQUE, `foto_url`, `puntaje`, auditoría, `seguir_artista` y “Me gusta”. |
| `tools/generar_seed.py` | Generador reproducible del seed. |
| `tools/verificar_sqlite.py` | Arnés de validación en SQLite. |
| `web/app.py` | Reproductor web Flask (PyMySQL/`DictCursor`, JavaScript sin frameworks, audio HTML5). |
| `web/tools/sincronizar_jamendo.py` | Sincronización Jamendo → base local (idempotente por `jamendo_id`). |
| `web/tests/smoke_test.py` | Prueba de humo del reproductor web (requiere `07_web.sql` y `09_hybrid_jamendo.sql`). |
| `docs/DOCUMENTACION.md` | Documento principal: problemas, soluciones, diccionario, normalización, ejecución. |
| `docs/modelo-er.md` | Modelo entidad-relación en Mermaid y decisiones de diseño. |
| `docs/resultados-esperados.md` | Resultados de las 9 consultas con el seed. |

---

## Inicio rápido

### 1. Crear la base

```sql
CREATE DATABASE hell_music
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
```

### 2. Cargar los scripts en orden

```bash
mysql -u root -p hell_music < sql/01_schema.sql
mysql -u root -p hell_music < sql/02_views.sql
mysql -u root -p hell_music < sql/03_roles.sql
mysql -u root -p hell_music < sql/04_seed.sql
mysql -u root -p hell_music < sql/05_queries.sql
mysql -u root -p hell_music < sql/06_tests.sql
mysql -u root -p hell_music < sql/07_web.sql
mysql -u root -p hell_music < sql/08_web_detalle.sql
mysql -u root -p hell_music < sql/09_hybrid_jamendo.sql
```

`06_tests.sql` va antes de `09_hybrid_jamendo.sql`: desde la migración 09 los
insertes en `calificacion` deben incluir `puntaje`. Si el MySQL local escucha
en el puerto 3307 (como en el entorno de desarrollo verificado), agregue
`-P 3307` a cada comando `mysql`.

En PowerShell use `Get-Content ... -Raw | mysql ...` o, dentro del cliente,
`SOURCE C:/ruta/sql/01_schema.sql;`.

### 3. Verificar

```sql
USE hell_music;
SELECT COUNT(*) FROM usuario;       -- 43
SELECT COUNT(*) FROM cancion;       -- 200 (canciones locales del seed)
SELECT COUNT(*) FROM reproduccion;  -- 5000
```

Estos conteos corresponden a una instalación fresca con el seed. Tras
sincronizar Jamendo y limpiar las canciones locales, el runtime verificado
tiene 482 canciones Jamendo y 0 locales (`jamendo_id IS NULL`), 136 álbumes y
50 artistas; ver la nota de reproducibilidad en la sección «Jamendo».

---

## Reproductor web

### 1. Configurar `web/.env`

Copie `web/.env.example` a `web/.env` y ajuste los valores. En el entorno
local verificado la base corre en el puerto **3307**, así que `web/.env` debe
llevar `DB_PORT=3307` (la plantilla trae 3306):

```dotenv
FLASK_SECRET_KEY=cámbiela-por-una-clave-propia
DB_HOST=127.0.0.1
DB_PORT=3307
DB_USER=root
DB_PASSWORD=
DB_NAME=hell_music
JAMENDO_CLIENT_ID=<solo-en-local>
```

`JAMENDO_CLIENT_ID` vive únicamente en `web/.env` (gitignored): nunca se
commitea el valor real del Client ID ni del Client Secret.

### 2. Instalar dependencias y ejecutar

Desde la raíz del proyecto (el entorno virtual ya existe en `web/.venv`):

```powershell
web\.venv\Scripts\python.exe -m pip install -r web\requirements.txt
web\.venv\Scripts\python.exe web\app.py
```

La aplicación valida al arrancar que `sql/07_web.sql` y
`sql/09_hybrid_jamendo.sql` estén aplicados; si falta alguna migración, se
detiene con un mensaje que indica cuál ejecutar.

### 3. Entrar

- URL: <http://127.0.0.1:5000/login>
- Administrador: `admin@hellmusic.demo` / `admin123` (panel `/admin`)
- Oyente de demostración: `oyente@hellmusic.demo` / `oyente123`

Funciones del oyente: inicio con top de canciones, álbumes, artistas,
géneros y recientes; búsqueda por título, artista, álbum o género; géneros
(`genero`/`cancion_genero`, con género principal); “Me gusta” como playlist
del sistema (`playlist.es_favoritos`, página `/favoritos`); seguimiento de
artistas con toggle (`seguir_artista`); calificaciones 1–5 solo tras reproducir la
canción antes (`calificacion.puntaje`/`valor`); y detalles de álbum, artista,
usuario y playlist con héroes e imágenes Jamendo (`portada_url`, `foto_url`).

### 4. Prueba de humo

```powershell
web\.venv\Scripts\python.exe web\tests\smoke_test.py
```

Requiere las migraciones 07 y 09 aplicadas sobre la base configurada en
`web/.env`; cubre login, inicio solo Jamendo, búsqueda, reproducción,
detalles, géneros, “Me gusta”, seguir artista y calificaciones (400 sin
puntaje válido, 403 sin reproducción previa). Imprime `OK` si pasa.

---

## Jamendo

El script `web/tools/sincronizar_jamendo.py` importa artistas pequeños de
Jamendo hacia la base local. Lee `JAMENDO_CLIENT_ID` del entorno o de
`web/.env` y nunca lo imprime. Ejecute primero una pasada sin escritura:

```powershell
web\.venv\Scripts\python.exe web\tools\sincronizar_jamendo.py --dry-run
web\.venv\Scripts\python.exe web\tools\sincronizar_jamendo.py --max-artistas 50 --max-canciones-por-artista 30 --max-albumes-por-artista 8
```

**Criterio de selección:** pagina los artistas de Jamendo por popularidad con
imagen y conserva solo los que tienen como máximo 30 canciones
(`single` + `albumtrack`) y como máximo 8 álbumes, hasta completar los 50
artistas. Es decir, se buscan artistas pequeños por conteo, no los más
grandes del catálogo.

**Mapeo principal** (upsert idempotente por `jamendo_id` UNIQUE, conservando
las PK locales calculadas como `MAX(id)+1`):

| Jamendo | Hell Music |
|---------|------------|
| artista | `artista.jamendo_id` UNIQUE, `artista.foto_url` (imagen del artista) |
| álbum | `album.jamendo_id` UNIQUE, `album.portada_url` |
| pista | `cancion.jamendo_id` UNIQUE (+ `proveedor='JAMENDO'` e `id_externo`), `cancion.portada_url`, `cancion.licencia_url` |
| audio preview | `cancion.ruta_archivo_audio` (URL de preview; si no responde audio válido se guarda la URL de descarga de Jamendo) |
| género | primera etiqueta reconocible en `cancion_genero`, o el género por defecto `Sin género` |

> **Advertencia:** las URL de preview de Jamendo pueden expirar con el tiempo.
> Cuando una reproducción deje de sonar, vuelva a ejecutar el sincronizador:
> el upsert por `jamendo_id` refresca las URL sin duplicar filas.

### Nota de reproducibilidad: seed fresco vs. runtime solo Jamendo

Una instalación fresca con `sql/04_seed.sql` crea **200 canciones locales**
(no Jamendo). Para dejar la base solo con Jamendo, como quedó el runtime
verificado, hay que sincronizar y después limpiar las filas locales
(`jamendo_id IS NULL`), con un respaldo previo (`mysqldump`) y respetando las
FK. La limpieza es destrucción manual: no hay un script en el repositorio.

Orden resumido tal como se hizo — primero las dependencias de las canciones
locales y luego las canciones, porque `reproduccion` y `playlist_cancion`
hacia `cancion` son `NO ACTION` (sin `ON DELETE CASCADE`):

1. `reproduccion` de canciones locales (incluidas las que las tienen como
   `id_cancion_previa`) y `playlist_cancion` de canciones locales.
2. `cancion` con `jamendo_id IS NULL` (el `ON DELETE CASCADE` limpia
   `cancion_artista`, `cancion_genero`, `calificacion` y `favorito_cancion`).
3. Álbumes locales sin canciones; verificar que no queden canciones locales:
   `SELECT COUNT(*) FROM cancion WHERE jamendo_id IS NULL;` debe dar 0.

Las playlists del seed se conservan; solo pierden sus canciones locales.

---

## Validación sin MySQL

Requiere Python 3.9+ (solo biblioteca estándar).

```bash
python tools/generar_seed.py
python tools/verificar_sqlite.py
```

El arnés carga el esquema base (`01_schema.sql`) y el seed (`04_seed.sql`) en
memoria, verifica las reglas de negocio, ejecuta 10 pruebas negativas de
restricciones y corre las 9 consultas. Escribe
`docs/resultados-esperados.md` con los resultados. Este arnés valida solo el
núcleo SQL 01–06: no cubre las migraciones web 07–09, el reproductor Flask ni
la sincronización Jamendo (para eso están la prueba de humo web y el runtime
MySQL verificado).

---

## Documentación

- **Problemas encontrados y soluciones:** `docs/DOCUMENTACION.md`, sección 2.
- **Modelo ER y decisiones de diseño:** `docs/modelo-er.md`.
- **Diccionario de datos y normalización:** `docs/DOCUMENTACION.md`, secciones 4 y 5.
- **Reglas de negocio y pruebas:** `docs/DOCUMENTACION.md`, secciones 6 y 11.
- **Resultados de las consultas:** `docs/resultados-esperados.md`.

---

## Notas de compatibilidad

- Los `CHECK` se aplican en MySQL 8.0.16+ y MariaDB 10.2+.
- Los roles nativos requieren MySQL 8.0+ o MariaDB 10.5+.
- No se usan `SERIAL`, `JSONB`, `ENUM` ni tipos de PostgreSQL. Tampoco
  `AUTO_INCREMENT` en las tablas del esquema base; la única excepción es
  `auditoria_calificacion.id_auditoria` en la migración 09.
- Los identificadores se suministran explícitamente desde el seed o la
  aplicación (en el sincronizador y en la web, como `MAX(id)+1`).
- La base guarda rutas/URLs de audio, nunca archivos binarios. Las URL de
  preview de Jamendo pueden expirar: se refrescan re-sincronizando.
