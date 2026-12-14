# OGR Slip2D v0.1.570

**El rebanador lee la estratificación en la vertical de la dovela (D488).** La estratificación es la de
un material Anisotropic Linear o Snowden modificado con superficie de anisotropía. Hasta 0.1.569 el
rebanador tomaba el segmento de esa superficie más cercano al punto medio de la base. Ahora toma el
segmento que está en su vertical (`bedding_angle_on_vertical`, OGR-Core 0.2.28). Es la regla que
siguen los soportes desde 0.1.569. Las juntas del Generalized Anisotropic siguen con el más cercano
(`surface_angles_at`), que es lo que dice la ayuda de la referencia para ellas. Decisión de la
propietaria del 2026-12-14: la vertical por defecto y sin opción.

## 0. Lo que se encontró

- **La regla de antes estaba escrita como deliberada, y la referencia la refuta.** En
  `ogr_core.geometry.anisotropic_surface`, en el comentario del rebanador y en la cabecera de
  `test_anisotropic_surface_v1126` se leía que leer en la vertical daba «el buzamiento equivocado
  justo donde más importa». La prueba es el problema 105 del manual de verificación de la referencia,
  sobre la superficie crítica que da ella misma (Bishop / Janbu / GLE):

  | 105 | El más cercano (hasta 0.1.569) | **La vertical** |
  |---|---|---|
  | MMO | +1,40 / +1,63 / +0,76 % | **+0,00 / +0,02 / +0,07 %** |
  | UMO | +0,82 / +0,96 / +0,75 % | **+0,54 / +0,63 / +0,51 %** |

  También se midió la lectura «el más cercano a la base entera» (+1,51 / +1,40 / +1,20 % en MMO),
  que es peor que las otras dos. Spencer queda en +1,55 % con cualquiera de las lecturas: es D489, y
  no se toca aquí.
- **Ningún test distinguía las dos reglas en un análisis ni en un soporte.** Sus superficies eran un
  segmento recto, o un pliegue que solo se leía con `closest_segment_index`. Un mutante de
  `bedding_angle_at` que volviera al más cercano sobrevivía a la suite.
- **Cayó un test que no esperaba nadie: `test_the_vertex_order_moves_the_number` (v1126).** Fijaba, al
  nivel de un factor, que invertir el dibujo de una superficie quebrada mueve el número. Eso es la
  regla del vértice del más cercano. En la vertical, bajo una base solo hay un segmento, salvo que su
  punto medio caiga justo en la x del vértice. Por eso invertir el dibujo ya no cambia nada más que el
  redondeo del ángulo (1 bit). El test pasa a pedir las dos cosas: con la vertical, el mismo factor a
  1e-12; con el interruptor apagado, que es la regla que guardan las juntas, el factor se mueve.
- **La CI de Linux estaba en rojo desde 0.1.568 (visto de paso).** El fallo era
  `test_review_fixes_v1568::test_nor_does_spencer`, en Python 3.11, 3.12 y 3.13. El test comparaba
  `fos.hex()` entre la geomalla dibujada en un sentido y en el otro. El punto de cruce se calcula desde
  el otro extremo, así que la diferencia es de redondeo, y en Linux salía en el último bit; en Windows
  coincide. El test de al lado ya admitía 1e-12. Se corrige en un commit propio, sin subir la versión:
  el factor a 1e-12 relativo, y la admisibilidad y el primer borde iguales.

## 1. Qué cambia

- **`ogr_slip2d/slicer.py`:**
  - `BEDDING_ON_VERTICAL = True`, el interruptor del A/B (regla 7), y `_bedding_angle`;
  - las dos lecturas de la estratificación (dovela partida por un contacto y dovela normal) pasan por
    ese ayudante;
  - el comentario de la segunda lectura dice la regla nueva;
  - las dos llamadas a `surface_angles_at` no cambian.
- **`tests/test_anisotropy_vertical_v1570.py`** (nuevo) y **`tests/_anisotropic_105.py`**, que es el
  105 MMO convertido del archivo original, con la superficie y el factor de la referencia:
  - los tres métodos a ≤ 0,1 % de la referencia;
  - con el interruptor apagado, Bishop y Janbu se separan más de un 1 %;
  - un soporte sobre un pliegue donde la vertical y el más cercano se separan 83° lee la
    estratificación del segmento de abajo, con la transición lineal de Mercer escrita a mano.
- **`tests/test_anisotropic_surface_v1126.py`:** la cabecera y el docstring del caso discriminante
  dicen que el más cercano es la regla de las juntas, y el test del orden de los vértices se re-ancla
  como se explica en §0.
- **`tests/test_review_fixes_v1568.py`:** la tolerancia de §0, en su propio commit.

## 2. Pruebas

- **Mutantes:**
  - con `BEDDING_ON_VERTICAL = False` en el código, el test del 105 falla (Bishop +1,40 %);
  - con el `bedding_angle_at` del núcleo devuelto al más cercano, el test del pliegue falla;
  - los dos se probaron sobre este árbol.
- **Vecinos** (anisotropía, Snowden, estratificación de soportes, base sobre contacto, Generalized
  Anisotropic, revisión de 0.1.568): en verde.
- **Suite entera con `--jobs 4`:** 8049 casos, Failed 0, Skipped 2, sin fugas ni tramos muertos; la última serie en verde, hace 51 commits.
