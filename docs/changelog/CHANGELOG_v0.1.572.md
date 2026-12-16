# OGR Slip2D v0.1.572

**La superficie se corta donde cruza un contacto vertical de material o un tramo vertical del freático
(D541).** Hasta 0.1.571 `slicer._surface_crossings` buscaba el cruce como un cambio de signo de
y_base(x) − y_tramo(x) y saltaba los tramos verticales, que no tienen y_tramo(x). Una dovela a caballo
de un contacto vertical tomaba un solo material para toda su base. Ahora
`_vertical_contact_crossings` le da esos cruces a `_crossing_cuts`, que es lo que leen las dovelas y
las cuñas de Sarma. La grieta de tracción, que también lee `_surface_crossings`, no cambia. Interruptor
`slicer.VERTICAL_CONTACT_CUTS` para el A/B.

## 0. Lo que se encontró

- **Salió de medir D493, que pedía otra cosa.** D493 pide cortar también en los quiebros inclinados
  del terreno (Duncan, Wright y Brandon 2014, §14.5.2). El censo sobre la superficie crítica de la
  referencia en 250 originales del 02 dice que **la referencia no corta en ellos**, y que forzarlo en
  OGR aleja de ella más veces de las que acerca (283 filas frente a 166). Eso no se cambia (propuesta
  escrita en la ficha D493). Pero las pocas filas donde la referencia sí cortaba (69, 96) no eran
  quiebros: eran **contactos verticales de material** que bajan desde el quiebro. OGR no cortaba en
  ellos, y la referencia corta en todos (41 de 41 filas, `_auditoria/P11c/d493_contactos_verticales.*`
  del banco). Se abrió como D541, por la regla 6, antes de tocar nada.
- **El caso físico es el 35, y el 69 es otra cosa.** En el 35-2 el círculo atraviesa la cara vertical
  de una chimenea de filtro de arena (c = 0, φ = 35°) entre dos rellenos arcillosos (c = 118 y 144
  kPa). Con 25 dovelas, la que la cruza tomaba el material de su punto medio. En el 69, en cambio,
  los materiales a los dos lados de cada contacto son iguales (Embankment/e2, Foundation/f2): lo que
  mejora allí es repartir las 9 dovelas como la referencia, no la resistencia leída.
- **No todas las filas mejoran.** Las 9 que empeoran son de los problemas con refuerzo 87–94 (la que
  más, 094 GLE: +1,22 % → +1,41 %) y del 35-1, que pasa de +0,02–0,08 % a −0,07–−0,09 %. Esos
  problemas tienen otras diferencias abiertas, así que la diferencia con la referencia no viene solo
  del corte. La referencia corta también en esos casos.

- **Un test de un interruptor viejo dejó de tener qué medir, y la causa es este cambio.**
  `test_ponded_real_ground_d469_v1545::test_the_switch_moves_the_factor` reconstruye el rebanado de
  0.1.545 apagando `DRY_FACE_CUTS`, para que el escalón del bloque quede dentro de una dovela. Ese
  bloque tiene un freático que baja en vertical en la cara (17 detrás, 5 delante). La base cruza ese
  tramo y ahora es corte, así que la cara volvía a ser frontera: 2,3277 con el interruptor y sin él.
  Con `VERTICAL_CONTACT_CUTS` apagado también, vuelven los 2,3175 / 2,6128 de entonces. El test apaga
  los dos interruptores, y su docstring lo explica.

## 1. Qué cambia

- **`ogr_slip2d/slicer.py`:** `VERTICAL_CONTACT_CUTS = True` y `_vertical_contact_crossings`. Un tramo
  es vertical con el mismo `1e-12` con el que `_surface_crossings` lo salta, así que cada tramo lo mira
  una de las dos funciones y solo una. El cruce cuenta si la base cae estrictamente entre los dos
  extremos del tramo, por más de la tolerancia del modelo (`_model_grid_tol`): tocar un extremo no
  separa nada, como un roce en `_crossing_cuts`.

## 2. Pruebas

- **A/B del banco** (`validar_slide2_ogr.py` entero, los originales del 02 sobre la superficie crítica
  de la referencia, en el mismo proceso; `_auditoria/P11c/d541_ab_validar.*`):
  - cambian 41 filas método/superficie: 32 se acercan a la referencia y 9 se alejan;
  - las filas fuera de ±1 % pasan de 167 a 166;
  - por ejemplo, 69 Janbu corregido pasa de −1,086 % a −0,010 %, y 35-2 Lowe-Karafiath, de +0,734 %
    a −0,016 %.
- **`tests/test_vertical_contact_cuts_v1572.py`** (nuevo, 7 casos, 1 s), con los modelos del 35-2 y
  del 69 convertidos de los originales, sobre el círculo y con el factor de la referencia (regla 1):

  | Caso | Con el corte | Con el interruptor apagado |
  |---|---|---|
  | 35-2, Bishop / Spencer / Lowe-Karafiath | −0,020 / +0,077 / −0,016 % (cota 0,1 %) | +0,461 / +0,663 / +0,734 %, y sin frontera en la cara |
  | 69, Bishop / Janbu corregido / Spencer | −0,024 / −0,010 / −0,013 % (cota 0,05 %), con las tres fronteras | Janbu corregido −1,086 % |

  Hay además dos casos de la regla del cruce.
- **`tests/test_ponded_real_ground_d469_v1545.py`:** el test del interruptor apaga también `VERTICAL_CONTACT_CUTS` (§0).
- **Mutante:** con el corte quitado del código, caen 3 casos.
- **Suite entera con `--jobs 4`:** 8075 casos, Failed 0, Skipped 2, sin fugas ni tramos muertos; la última serie en verde, hace 54 commits.
