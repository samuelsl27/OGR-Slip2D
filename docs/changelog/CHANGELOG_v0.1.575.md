# OGR Slip2D v0.1.575

**Con un foco de punto, la rejilla genera en cada centro el círculo que pasa por el punto (D551).** Hasta
ahora barría el abanico de radios de cada centro y se quedaba con los que pasaban a menos de la
tolerancia del punto. La referencia lo documenta de otra forma (ayuda, Focus Point): en cada centro se
genera un solo círculo, el que pasa por el punto, y el incremento de radio no se aplica. Es lo mismo que
D479 hizo con el foco tangente en v0.1.558. Interruptor `GRID_POINT_GENERATES` para el A/B.

## 0. Lo que se encontró

- **En el 37 el abanico de un centro se reducía a un solo radio.** El original lleva un foco de punto en
  (5; 5) con tolerancia 0,5. La referencia da Bishop 0,764136 en un círculo que pasa por el foco. En el nodo de
  la rejilla más cercano a su centro, `_radius_bracket` devolvía un intervalo degenerado: un solo radio, a
  2,147 del que pasa por el punto. El filtro no dejaba ningún círculo cerca y la búsqueda se quedaba en
  0,8595 (+12,5 %). Con la generación, el 37 adoptado da **0,7682 (+0,5 %)**.
- **A/B sobre todas las rejillas del banco con un solo foco de punto** (banco, `_auditoria/P11c/ab_d551.*`;
  24 modelos, en el mismo proceso, apagado → encendido). En las 36 filas de los originales de la referencia que
  tienen el mínimo de la propia referencia:

  | | Apagado | Encendido |
  |---|---|---|
  | Filas a ±1 % de la referencia | 18 | **27** |
  | Se acercan / se alejan | — | 30 / 6 |

  Algunas que se acercan:
  - 060: de +6,9/+8,0 % a −0,3/+0,5 %;
  - 062 húmedo: de +5 a +6 % a +0,02/+0,03 %;
  - 059: Fellenius de −47 % a +0,08 %, Janbu de −9,8 % a 0,00 %, Lowe-Karafiath de −33 % a +0,12 %;
  - 037-1: Bishop de +14,9 % a −3,7 %;
  - 020, 061 y 062 seco: a 0,00–0,01 %.
- **Las seis que se alejan quedan POR DEBAJO de la referencia, y la causa no es la generación** (regla 6). Al
  generar el círculo que la referencia también genera, OGR prueba círculos que antes no llegaba a ver:
  - **052-1 seco y con freático** (Fellenius −11 % en seco; los cuatro métodos de −8 a −22 % con
    freático). El original no declara rejilla y cada programa usa su rejilla automática, que no es la
    misma. La de OGR baja hasta la cota de la coronación. Su crítica tiene el centro en (18,5; 15), a esa
    cota, y sale por la coronación con la base vertical. La referencia no tiene ese centro: el suyo es
    (6,12; 34,30). Queda en **D553**.
  - **059 Bishop (−52 %) y 037-1/037-2 Bishop (−3,7/−3,5 %).** OGR admite círculos por el punto que
    la referencia descarta:
    - en el 059, uno diminuto en el pie (R 4,4 m, 1,7 m de largo, salida a 85°), con 0,28 frente a 0,58.
      Ya con el filtro de antes, el 059 estaba en −27 % (Bishop) y −47 % (Fellenius);
    - en el 037-1, uno corto desde el centro del borde de la rejilla.

    La regla de la referencia que los descarta queda en **D554**.

  Las dos fichas se abren por decisión de la propietaria (2026-12-17), que pidió publicar la generación y
  medir aparte lo que destapa.
- **Lo que no cambia:**
  - una rejilla con un foco de punto y otro objeto de foco sigue con el barrido y el filtro, porque el
    círculo por el punto no tiene por qué cumplir el otro;
  - las búsquedas que no son la rejilla (Auto Refine, Slope, caminos, bloques, enjambre) siguen
    filtrando; el A/B lista 22 modelos del banco con un foco de punto en ellas.

## 1. Qué cambia

- **`ogr_slip2d/search.py`:**
  - `GRID_POINT_GENERATES = True` y `_single_focus_point`;
  - en `GridSearch`, el atributo `point_generates` y los métodos `_focus_point` y `_radius_generator`.
    `_radius_generator` da el radio del único círculo por centro: tangente a la recta (D479) o por el
    punto (D551).
  - `_circles_per_centre`, el recuento de círculos para el pool y `_run_centres` lo usan en vez de
    `_tangent_line`.
- **`tests/test_pool_threshold_v1386.py`:** sus búsquedas mantienen también el barrido del punto
  (`point_generates = False`), porque el archivo mide la población filtrada.
- **`tests/test_search_effort_focus_v1187.py`:** la resta `attempts − total == focus_rejected` de la rejilla
  se mide con un foco de línea, que sigue filtrando. Se quita el `_point` que ya no se usa.

## 2. Pruebas

- **`tests/test_grid_point_focus_v1575.py`** (nuevo, 5 casos, menos de 1 s). Son identidades, sin ningún
  número medido:
  - todo círculo evaluado pasa por el punto a 1e-9 del radio;
  - la búsqueda evalúa un círculo por centro y el foco no rechaza nada;
  - la crítica es el mínimo de los círculos por el punto evaluados uno a uno;
  - con dos objetos de foco nada cambia;
  - apagado, vuelve el barrido y el foco filtra (regla 7).

  Sin la generación fallan los tres primeros.
- **Los 306 tests de foco, rejilla, radios, pool y paralelo:** en verde con los dos archivos adaptados.
- **Suite entera con `--jobs 4`:** 8089 casos, Failed 0, Skipped 2, sin fugas ni tramos muertos. La
  última serie en verde fue hace 59 commits. Sigue el aviso `SLOW` de
  `test_surface_altering_respread_v1573.py` (148 s); `tests/_slow.txt` se deja como está, por decisión
  de la propietaria del 2026-12-16.
