# Resultados esperados (seed de demostracion)

Fecha de corte del seed: 2026-11-25. Generado ejecutando las consultas sobre SQLite con los mismos datos.

> **Nota de alcance — seed vs. runtime Jamendo.** Todas las salidas siguientes
> corresponden al seed SQL (`sql/04_seed.sql`: 200 canciones locales) y no
> describen el runtime verificado tras sincronizar Jamendo. En el runtime
> (MySQL local, puerto 3307) el catálogo quedó solo Jamendo: 482 canciones
> Jamendo y 0 locales (`jamendo_id IS NULL`), 136 álbumes y 50 artistas. Una
> instalación fresca sigue creando las 200 canciones locales del seed; para
> reproducir el runtime hay que sincronizar Jamendo y limpiar las locales
> (ver `README.md`, sección «Jamendo»). Las salidas de abajo no se reescriben
> porque el seed no cambió.

## Consulta 1

| posicion | id_cancion | titulo_cancion | total_reproducciones | oyentes_unicos |
|---|---|---|---|---|
| 1 | 19 | Agua Alto | 15 | 10 |
| 2 | 16 | Espejo Acustico | 12 | 11 |
| 3 | 15 | Cielo Caliente | 10 | 8 |
| 4 | 18 | Dia Rapido IIII | 10 | 10 |
| 5 | 5 | Luz Cerrado | 10 | 7 |
| 6 | 44 | Ruido Solar | 10 | 8 |
| 7 | 7 | Color Fugaz | 9 | 8 |
| 8 | 95 | Color Real | 9 | 8 |
| 9 | 185 | Color Real IIII | 9 | 8 |
| 10 | 11 | Dia Rapido | 9 | 8 |

## Consulta 2

| pais_oyente | nombre_plan | posicion | nombre_artistico | reproducciones |
|---|---|---|---|---|
| Alemania | GRATUITO | 1 | Aurora Vega | 54 |
| Alemania | GRATUITO | 2 | Valeria Cruz | 39 |
| Alemania | GRATUITO | 3 | Los Caimanes | 34 |
| Alemania | GRATUITO | 4 | Nico Flow | 34 |
| Alemania | GRATUITO | 5 | DJ Solaris | 27 |
| Argentina | GRATUITO | 1 | Aurora Vega | 46 |
| Argentina | GRATUITO | 2 | Nico Flow | 24 |
| Argentina | GRATUITO | 3 | DJ Solaris | 19 |
| Argentina | GRATUITO | 4 | El Pulso | 19 |
| Argentina | GRATUITO | 5 | Codigo Norte | 15 |
| Argentina | PREMIUM | 1 | Nico Flow | 17 |
| Argentina | PREMIUM | 2 | Aurora Vega | 14 |
| Argentina | PREMIUM | 3 | DJ Solaris | 10 |
| Argentina | PREMIUM | 4 | El Pulso | 9 |
| Argentina | PREMIUM | 5 | Los Caimanes | 8 |
| Brasil | GRATUITO | 1 | Aurora Vega | 185 |
| Brasil | GRATUITO | 2 | Valeria Cruz | 128 |
| Brasil | GRATUITO | 3 | Nico Flow | 126 |
| Brasil | GRATUITO | 4 | DJ Solaris | 84 |
| Brasil | GRATUITO | 5 | El Pulso | 73 |
| Chile | GRATUITO | 1 | Aurora Vega | 175 |
| Chile | GRATUITO | 2 | Nico Flow | 129 |
| Chile | GRATUITO | 3 | DJ Solaris | 85 |
| Chile | GRATUITO | 4 | Valeria Cruz | 83 |
| Chile | GRATUITO | 5 | Codigo Norte | 77 |
| Colombia | GRATUITO | 1 | Nico Flow | 27 |
| Colombia | GRATUITO | 2 | Aurora Vega | 20 |
| Colombia | GRATUITO | 3 | Valeria Cruz | 17 |
| Colombia | GRATUITO | 4 | Codigo Norte | 15 |
| Colombia | GRATUITO | 5 | DJ Solaris | 13 |
| Colombia | PREMIUM | 1 | Aurora Vega | 24 |
| Colombia | PREMIUM | 2 | Valeria Cruz | 19 |
| Colombia | PREMIUM | 3 | DJ Solaris | 15 |
| Colombia | PREMIUM | 4 | El Pulso | 15 |
| Colombia | PREMIUM | 5 | Nico Flow | 15 |
| Ecuador | GRATUITO | 1 | Aurora Vega | 159 |
| Ecuador | GRATUITO | 2 | Nico Flow | 138 |
| Ecuador | GRATUITO | 3 | Valeria Cruz | 109 |
| Ecuador | GRATUITO | 4 | El Pulso | 99 |
| Ecuador | GRATUITO | 5 | DJ Solaris | 77 |
| Espana | GRATUITO | 1 | Nico Flow | 34 |
| Espana | GRATUITO | 2 | Aurora Vega | 25 |
| Espana | GRATUITO | 3 | Codigo Norte | 23 |
| Espana | GRATUITO | 4 | Valeria Cruz | 20 |
| Espana | GRATUITO | 5 | Sofia Andrade | 19 |
| Espana | PREMIUM | 1 | Aurora Vega | 19 |
| Espana | PREMIUM | 2 | Valeria Cruz | 12 |
| Espana | PREMIUM | 3 | DJ Solaris | 10 |
| Espana | PREMIUM | 4 | Nico Flow | 9 |
| Espana | PREMIUM | 5 | Marea Alta | 8 |
| ... | (35 filas mas) |

## Consulta 3

| id_oyente | apodo_publico | total_reproducciones | desde_propias | desde_otras | desde_recomendacion | desde_otras_fuentes | pct_propias | pct_otras | pct_recomendacion | pct_otras_fuentes |
|---|---|---|---|---|---|---|---|---|---|---|
| 14 | melomano_01 | 69 | 0 | 20 | 12 | 37 | 0.0 | 28.99 | 17.39 | 53.62 |
| 15 | melomano_02 | 62 | 15 | 13 | 10 | 24 | 24.19 | 20.97 | 16.13 | 38.71 |
| 16 | melomano_03 | 76 | 0 | 17 | 21 | 38 | 0.0 | 22.37 | 27.63 | 50.0 |
| 17 | melomano_04 | 60 | 15 | 12 | 10 | 23 | 25.0 | 20.0 | 16.67 | 38.33 |
| 18 | melomano_05 | 72 | 0 | 18 | 16 | 38 | 0.0 | 25.0 | 22.22 | 52.78 |
| 19 | melomano_06 | 60 | 0 | 17 | 11 | 32 | 0.0 | 28.33 | 18.33 | 53.33 |
| 20 | melomano_07 | 71 | 0 | 17 | 17 | 37 | 0.0 | 23.94 | 23.94 | 52.11 |
| 21 | melomano_08 | 64 | 21 | 15 | 9 | 19 | 32.81 | 23.44 | 14.06 | 29.69 |
| 22 | melomano_09 | 87 | 16 | 21 | 19 | 31 | 18.39 | 24.14 | 21.84 | 35.63 |
| 23 | melomano_10 | 90 | 0 | 25 | 15 | 50 | 0.0 | 27.78 | 16.67 | 55.56 |
| 24 | melomano_11 | 90 | 0 | 22 | 24 | 44 | 0.0 | 24.44 | 26.67 | 48.89 |
| 25 | melomano_12 | 93 | 0 | 27 | 20 | 46 | 0.0 | 29.03 | 21.51 | 49.46 |
| 26 | melomano_13 | 80 | 0 | 25 | 24 | 31 | 0.0 | 31.25 | 30.0 | 38.75 |
| 27 | melomano_14 | 94 | 28 | 15 | 15 | 36 | 29.79 | 15.96 | 15.96 | 38.3 |
| 28 | melomano_15 | 80 | 22 | 9 | 17 | 32 | 27.5 | 11.25 | 21.25 | 40.0 |
| 29 | melomano_16 | 78 | 11 | 19 | 19 | 29 | 14.1 | 24.36 | 24.36 | 37.18 |
| 30 | melomano_17 | 109 | 24 | 23 | 18 | 44 | 22.02 | 21.1 | 16.51 | 40.37 |
| 31 | melomano_18 | 734 | 219 | 128 | 147 | 240 | 29.84 | 17.44 | 20.03 | 32.7 |
| 32 | melomano_19 | 133 | 0 | 40 | 24 | 69 | 0.0 | 30.08 | 18.05 | 51.88 |
| 33 | melomano_20 | 137 | 33 | 26 | 30 | 48 | 24.09 | 18.98 | 21.9 | 35.04 |
| 34 | melomano_21 | 130 | 0 | 44 | 26 | 60 | 0.0 | 33.85 | 20.0 | 46.15 |
| 35 | melomano_22 | 736 | 0 | 190 | 202 | 344 | 0.0 | 25.82 | 27.45 | 46.74 |
| 36 | melomano_23 | 131 | 0 | 37 | 33 | 61 | 0.0 | 28.24 | 25.19 | 46.56 |
| 37 | melomano_24 | 147 | 0 | 42 | 29 | 76 | 0.0 | 28.57 | 19.73 | 51.7 |
| 38 | melomano_25 | 119 | 34 | 21 | 20 | 44 | 28.57 | 17.65 | 16.81 | 36.97 |
| 39 | melomano_26 | 727 | 215 | 121 | 145 | 246 | 29.57 | 16.64 | 19.94 | 33.84 |
| 40 | melomano_27 | 139 | 35 | 27 | 29 | 48 | 25.18 | 19.42 | 20.86 | 34.53 |
| 41 | melomano_28 | 266 | 0 | 63 | 57 | 146 | 0.0 | 23.68 | 21.43 | 54.89 |
| 42 | melomano_29 | 134 | 0 | 47 | 24 | 63 | 0.0 | 35.07 | 17.91 | 47.01 |
| 43 | melomano_30 | 132 | 35 | 18 | 29 | 50 | 26.52 | 13.64 | 21.97 | 37.88 |

## Consulta 4

| id_oyente | apodo_publico | pais | anio | mes | segundos | horas |
|---|---|---|---|---|---|---|
| 39 | melomano_26 | Brasil | 2026 | 8 | 117043 | 32.51 |
| 31 | melomano_18 | Chile | 2026 | 6 | 115569 | 32.1 |
| 35 | melomano_22 | Ecuador | 2026 | 7 | 114275 | 31.74 |

## Consulta 5

| posicion | id_playlist | nombre_playlist | creador | seguidores | canciones | artistas_distintos |
|---|---|---|---|---|---|---|
| 1 | 1 | Road trip 01 | melomano_04 | 10 | 12 | 9 |
| 2 | 2 | Estudio 02 | melomano_27 | 8 | 9 | 7 |
| 3 | 3 | Fiesta 03 | melomano_15 | 6 | 12 | 9 |
| 4 | 4 | Relax 04 | melomano_18 | 5 | 7 | 5 |
| 5 | 5 | Gym 05 | melomano_18 | 4 | 6 | 5 |
| 6 | 6 | Noche 06 | melomano_15 | 3 | 15 | 9 |
| 7 | 11 | Domingo 11 | melomano_09 | 3 | 14 | 8 |
| 8 | 13 | Invierno 13 | melomano_14 | 3 | 8 | 6 |
| 9 | 9 | Viaje 09 | melomano_26 | 3 | 10 | 6 |
| 10 | 12 | Verano 12 | melomano_15 | 2 | 13 | 9 |

## Consulta 6

| pais_oyente | posicion | nombre_artistico | pais_origen | oyentes_mensuales | oyentes_mismo_pais |
|---|---|---|---|---|---|
| Alemania | 1 | Aurora Vega | Colombia | 2 | 0 |
| Alemania | 2 | DJ Solaris | Espana | 2 | 0 |
| Alemania | 3 | Los Caimanes | Colombia | 2 | 0 |
| Alemania | 4 | Luna Mar | Argentina | 2 | 0 |
| Alemania | 5 | Marea Alta | Chile | 2 | 0 |
| Argentina | 1 | Aurora Vega | Colombia | 3 | 0 |
| Argentina | 2 | Codigo Norte | Peru | 3 | 0 |
| Argentina | 3 | DJ Solaris | Espana | 3 | 0 |
| Argentina | 4 | El Pulso | Colombia | 3 | 0 |
| Argentina | 5 | Nico Flow | Mexico | 3 | 0 |
| Brasil | 1 | Aurora Vega | Colombia | 2 | 0 |
| Brasil | 2 | Codigo Norte | Peru | 2 | 0 |
| Brasil | 3 | DJ Solaris | Espana | 2 | 0 |
| Brasil | 4 | Los Caimanes | Colombia | 2 | 0 |
| Brasil | 5 | Nico Flow | Mexico | 2 | 0 |
| Chile | 1 | Aurora Vega | Colombia | 2 | 0 |
| Chile | 2 | Codigo Norte | Peru | 2 | 0 |
| Chile | 3 | DJ Solaris | Espana | 2 | 0 |
| Chile | 4 | El Pulso | Colombia | 2 | 0 |
| Chile | 5 | Los Caimanes | Colombia | 2 | 0 |
| Colombia | 1 | Aurora Vega | Colombia | 4 | 4 |
| Colombia | 2 | DJ Solaris | Espana | 4 | 0 |
| Colombia | 3 | Nico Flow | Mexico | 4 | 0 |
| Colombia | 4 | Valeria Cruz | Mexico | 4 | 0 |
| Colombia | 5 | Codigo Norte | Peru | 3 | 0 |
| Ecuador | 1 | Aurora Vega | Colombia | 2 | 0 |
| Ecuador | 2 | Codigo Norte | Peru | 2 | 0 |
| Ecuador | 3 | DJ Solaris | Espana | 2 | 0 |
| Ecuador | 4 | El Pulso | Colombia | 2 | 0 |
| Ecuador | 5 | Los Caimanes | Colombia | 2 | 0 |
| Espana | 1 | Aurora Vega | Colombia | 3 | 0 |
| Espana | 2 | Codigo Norte | Peru | 3 | 0 |
| Espana | 3 | DJ Solaris | Espana | 3 | 3 |
| Espana | 4 | El Pulso | Colombia | 3 | 0 |
| Espana | 5 | Los Caimanes | Colombia | 3 | 0 |
| Estados Unidos | 1 | Codigo Norte | Peru | 3 | 0 |
| Estados Unidos | 2 | El Pulso | Colombia | 3 | 0 |
| Estados Unidos | 3 | Los Caimanes | Colombia | 3 | 0 |
| Estados Unidos | 4 | Luna Mar | Argentina | 3 | 0 |
| Estados Unidos | 5 | Marea Alta | Chile | 3 | 0 |
| Francia | 1 | Aurora Vega | Colombia | 1 | 0 |
| Francia | 2 | Codigo Norte | Peru | 1 | 0 |
| Francia | 3 | DJ Solaris | Espana | 1 | 0 |
| Francia | 4 | El Pulso | Colombia | 1 | 0 |
| Francia | 5 | Los Caimanes | Colombia | 1 | 0 |
| Mexico | 1 | Aurora Vega | Colombia | 4 | 0 |
| Mexico | 2 | DJ Solaris | Espana | 4 | 0 |
| Mexico | 3 | Luna Mar | Argentina | 4 | 0 |
| Mexico | 4 | Valeria Cruz | Mexico | 4 | 4 |
| Mexico | 5 | Codigo Norte | Peru | 3 | 0 |
| ... | (10 filas mas) |

## Consulta 7

| pais_origen | artistas_destacados | genero_predominante |
|---|---|---|
| Colombia | 3 | Pop |
| Mexico | 2 | Hip Hop |
| Espana | 1 | Electronica |
| Peru | 1 | Electronica |

## Consulta 8

| id_artista | nombre_artistico | pais_oyente | repro_anterior | repro_actual | crecimiento_absoluto | crecimiento_pct |
|---|---|---|---|---|---|---|
| 6 | Nico Flow | Espana | 1 | 19 | 18 | 1800.0 |
| 4 | Aurora Vega | Francia | 3 | 17 | 14 | 466.67 |
| 10 | El Pulso | Uruguay | 2 | 10 | 8 | 400.0 |
| 7 | Luna Mar | Mexico | 0 | 7 | 7 |  |
| 9 | Valeria Cruz | Uruguay | 4 | 11 | 7 | 175.0 |
| 11 | Marea Alta | Chile | 0 | 7 | 7 |  |
| 12 | Sofia Andrade | Francia | 1 | 8 | 7 | 700.0 |
| 13 | Codigo Norte | Espana | 2 | 9 | 7 | 350.0 |
| 5 | Los Caimanes | Alemania | 3 | 9 | 6 | 200.0 |
| 8 | DJ Solaris | Brasil | 1 | 7 | 6 | 600.0 |

## Consulta 9

| id_artista | nombre_artistico | reproducciones_en_el_pais | reproducciones_exterior | reproducciones_totales | pct_exterior |
|---|---|---|---|---|---|
| 4 | Aurora Vega | 44 | 936 | 980 | 95.51 |
