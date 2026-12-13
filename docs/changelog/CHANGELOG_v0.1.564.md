# OGR Slip2D v0.1.564

**D537: en el Ordinario, el agua de una grieta de tracción mueve la masa y no entra en la normal de la
dovela sobre la que empuja.** Hasta esta versión el empuje del agua de la grieta se proyectaba sobre la
base de la dovela del muro. En la base empinada de detrás de la coronación eso separaba la dovela de su
base, la dejaba en tracción y le quitaba la fricción.

## 0. Lo que se encontró

- **Cómo salió.** Del A/B de 0.1.563 (§0): con la recta en tracción, el 002 y el 056 se alejaban un poco
  de la referencia. Las dos únicas bases en tracción eran la dovela 24, la que linda con la grieta, con
  u = 0.
- **Lo que hace la referencia.** Su archivo de resultados publica para esa base del 002 N = W·cos α
  (51,98 kN/m con W = 94,86 kN/m y α = 56,8°). El empuje de la grieta entra en su momento motor y no en la
  normal. OGR daba N = W·cos α + Hw·sen α = −9,48 kN/m. Sacando el empuje de la normal, el 002 da
  1,52083, la referencia a cinco cifras (antes −0,75 %).
- **Por qué es lo correcto, no solo lo que hace la referencia.**
  - El agua de la grieta empuja sobre el muro de la grieta, que es un LADO de la dovela del extremo.
  - El Ordinario desprecia las fuerzas sobre los lados de sus dovelas: el EM 1110-2-1902 (2003, C-3 b)
    lo da como su principal limitación. Su N es la resolución de las fuerzas sobre el cuerpo y el techo
    de la dovela (Ec. C-12 y C-14).
  - El empuje sigue siendo una fuerza sobre la MASA, y entra entero en el momento motor, como el del
    agua embalsada desde D199 (0.1.217).
  - Bishop y los dos Janbu ya lo dejaban fuera de su normal, porque sale del equilibrio vertical. Los
    métodos de fuerzas lo llevan en el equilibrio horizontal, que es donde va.
- **Lo que no se toca.** La parte horizontal de una carga lineal o repartida comparte el acumulador con
  el agua (`water_force_h`) pero actúa sobre el techo, como el agua de C-14, y se queda en la normal. La
  primera versión del arreglo la sacaba también y rompía la identidad de D46 (un soporte y una carga
  lineal son el mismo cuerpo libre: `test_janbu_wedge_v1142`, `test_support_noncircular_v1140`). Por eso
  el empuje de la grieta tiene ahora su propio campo.

**A/B en el banco** (`CRACK_THRUST_OUT_OF_NORMAL`):

- **Superficies de Fellenius de la referencia del 02:** se mueven 4 de 136.
  - 002, en los dos modelos: −0,746 % → −0,000 %;
  - 056: −0,743 % → −0,361 %.
- **Todas las superficies de Fellenius guardadas:** se mueven 3 de 59.
  - 002: +0,754 %;
  - 053 «no reproduce»: +2,365 %;
  - 056: +0,346 %.

  Ninguna fila de la comparativa es de Fellenius en esos problemas.

**Visto de paso: el 056 no tiene agua en la grieta (banco, ya corregido).** Lo que quedaba del 056
(−0,36 % en Fellenius, −0,69 % en Bishop, −1,21 % en Janbu, −1,00 % en Spencer, −0,70 % en L-K) era el
modelo, no el motor.

- El enunciado del 056 dice «grieta de tracción seca». El original guarda el tipo de agua «intersect»: a
  la cota del freático, y el 056 no tiene freático.
- El conversor del banco tomaba ese tipo como «llena».
- Ahora traduce «intersect» como freático y «piezo» como piezométrica. Traduce también «depth» (la
  altura del agua SOBRE el contorno de la grieta, según la ayuda de la referencia) como cota fija cuando
  el contorno es horizontal.
- Con el modelo rehecho, el 056 queda a −0,06 / −0,08 / −0,44 / −0,42 / +0,11 %. Los 13 originales del
  053, que usan «intersect» y «depth», pasan de entre −1 y +38 % a ±0,00 %.
- Queda en pendiente el 027-4: «depth» con un contorno inclinado, que ningún modo de OGR representa
  (−3,57 %).
- El «Filled to Depth» de OGR se mide desde arriba («relative to crack top»), no desde el contorno. Es un
  convenio propio y está rotulado así; un modelo traducido no puede copiar el número.

## 1. El cambio

- `ogr_slip2d/slicer.py`: `Slice.crack_force_h`, la parte de `water_force_h` que es el agua de la grieta
  sobre el muro de esa dovela, que deja `_apply_tension_crack`.
- `ogr_slip2d/external_forces.py`: `SliceForces.h_crack`.
- `ogr_slip2d/methods/ordinary.py`: interruptor `CRACK_THRUST_OUT_OF_NORMAL`. Sale de la normal en los
  dos caminos (círculo y momento general) y se queda en el momento motor.

## 2. Test

`tests/test_ordinary_crack_thrust_v1564.py`, sobre ACADS 1(b) (Giam & Donald 1989) con la profundidad de
grieta del modelo de la referencia (3,87031 m) y su círculo de Fellenius:

- la normal de cada dovela, la del muro incluida, es W·cos α, en el círculo y en la poligonal;
- con el interruptor apagado, la del muro pierde exactamente F_w·|sen α| (y en el círculo queda en
  tracción);
- el factor es la suma cerrada de C-12 con el momento del agua de la grieta en el denominador, escrita
  desde las dovelas (rel 1e-10);
- la grieta llena da menos que la seca;
- 1,52083, el número del archivo de resultados de la referencia, a cinco cifras;
- regla 7: el interruptor mueve el factor un 0,75 %;
- con la grieta seca, nada se mueve, bit a bit.

Con el arreglo quitado del código fallan 4 de los 8. Los 146 archivos de test que tocan el Ordinario,
las grietas, las fuerzas de dovela o el almacén de dovelas, en verde (2407 casos y 1 omitido, el de
POSIX, que en Windows no corre).
