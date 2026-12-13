# OGR Slip2D v0.1.558

**D479, lo que quedaba (paquete P11).** Con un Focus Tangent, la Grid Search genera en cada centro el círculo
tangente a la recta. Antes barría los radios y se quedaba con los que caían dentro de la tolerancia del foco. Es
lo que hizo D483 (0.1.555) para la Slope Search.

## 0. Lo que se encontró

- **El motor de D479 ya estaba arreglado en 0.1.550** (la raíz doble de la tangencia). Quedaba el 77 circular a
  −31 %.
- **La causa estaba en la rejilla.** Con el foco tangente, `GridSearch` barría `radius_increment + 1` radios por
  centro y filtraba con la tolerancia del foco, 3 ft en el 77. Pasaban círculos cuyo punto más bajo quedaba a
  cualquier distancia de la recta dentro de esos 3 ft. El círculo exactamente tangente salía solo si un radio del
  barrido coincidía con él por casualidad. El mínimo del 77 era un círculo de pie, (1257,1; 300) R 170,14, con el
  fondo a 2,86 ft del suelo.
- **La referencia lo documenta** en la ayuda:
  - Focus Tangent: «For each grid slip center, only ONE circle, tangent to the line, can be generated. The Radius
    Increment is therefore NOT APPLICABLE when using the Focus Tangent option». La recta se prolonga a una recta
    infinita.
  - Focus Search: con un objeto de foco, «the Slope Limits are NOT used to generate the circle radii, but are
    still used as a filter». Ese filtro ya lo aplica `_best_of_masses`.
- **El 77 no cierra con esto, y la razón es del banco.** El original del 77 no usa una rejilla: usa una **Slope
  Search** con el foco tangente (el modelo convertido del original). La rejilla de 21 × 21 de `modelo.ogr` la eligió el
  banco.
  - Con la búsqueda del original, que es la de D483 (0.1.555): Bishop 1,57698 (referencia 1,58425, −0,46 %), Spencer
    1,63947 (1,65868, −1,16 %), GLE 1,65201 (1,6645, −0,75 %).
  - Con la rejilla del banco, el mínimo pasa de 1,0877 a 1,1861. Es el círculo (1257,1; 300) R 173, tangente al
    suelo en x = 1257, que queda fuera de la masa que desliza (la masa va de 1161,9 a 1237,4). La Slope Search no
    genera ese círculo, porque exige que el punto de contacto quede entre sus dos puntos. Si la rejilla de la
    referencia lo analiza o no, no se puede medir sin una corrida suya.

## 1. El cambio

`ogr_slip2d/search.py`:

- `_single_focus_tangent(focus_objects)`: la recta del único objeto de foco activo, si es un Focus Tangent bien
  formado. Con dos objetos, o con uno que no es un `FocusObject`, devuelve `None` y se mantiene el filtro.
- `_distance_to_line`: la distancia a la recta infinita.
- `GridSearch`:
  - `_circles_per_centre()` y `nominal_circles()` cuentan un círculo por centro con el foco tangente.
  - En `_run_centres`, el radio es la distancia del centro a la recta, y el foco no se consulta porque no hay
    nada que filtrar.
  - `_circles_reaching_the_solver` cuenta lo mismo que ejecuta la corrida, así que la decisión del pool
    (v0.1.386) sigue leyendo la población que se resuelve.
  - Un centro sin radio válido (−1000, D434) no aplica: su radio no es el del barrido.
- El interruptor `GRID_TANGENT_GENERATES` se lee al construir la búsqueda (`tangent_generates`). Así viaja con
  ella a los trabajadores de un pool, que importan el módulo de nuevo.

## 2. Medido

A/B en el mismo proceso, en serie, sobre todas las rejillas con Focus Tangent del 02 (interruptor apagado →
encendido; manual entre paréntesis):

| Modelo | Método | Apagado | Encendido | Manual |
|---|---|---|---|---|
| 028 (ej1) | Bishop | 1,121886 | 1,128697 | 1,128 |
| 028 ej2 | Bishop | 1,070142 | 1,108458 | 1,108 |
| 028 ej3 | Bishop | 2,152465 | 2,245082 | 2,245 |
| 028 ej4 | Bishop | 1,437278 | 1,423125 | 1,422 |
| 028 ej4_b | Bishop | 1,500547 | 1,504118 | 1,503 |
| 028 ej5 | Bishop | 1,044975 | 1,041937 | (variante del banco) |
| 078 1b | Bishop / Spencer / GLE | 1,14139 / 1,14135 / 1,14139 | 1,14146 / 1,14142 / 1,14146 | 1,141 / 1,139 / 1,139 |
| 078 2b | Bishop / Spencer / GLE | 1,13127 / 1,13125 / 1,13124 | 1,13062 / 1,13061 / 1,13059 | 1,130 / 1,129 / 1,129 |
| 078 3b | Bishop / Spencer / GLE | 1,12523 / 1,12521 / 1,12523 | 1,12491 / 1,12489 / 1,12491 | 1,125 / 1,124 / 1,124 |
| 079 (1) | Bishop / Spencer / GLE | 1,41914 / 1,40914 / 1,41520 | 1,41369 / 1,40437 / 1,41013 | 1,412 / 1,400 / 1,404 |
| 081 (1) | Bishop / Spencer / GLE | 1,24018 / 1,21848 / 1,22824 | 1,23056 / 1,21082 / 1,22025 | 1,230 / 1,209 / 1,217 |
| 083 perfil II | Bishop / Spencer / GLE | 1,33466 / 1,33265 / 1,33431 | 1,33448 / 1,33247 / 1,33412 | 1,335 / 1,330 / 1,331 |
| 077 | Bishop / Spencer | 1,08769 / 1,08891 | 1,18612 / 1,18806 | 1,584 / 1,648 |

- **Ningún movimiento aleja una fila de su valor publicado.**
- El 028 pasa a coincidir con el manual al 0,1 %, en los cinco ejemplos que tienen valor (antes, hasta −4,1 %).
  079 y 081 se acercan de +0,5/+0,9 % a +0,05/+0,4 %. 078 y 083 se mueven menos de 0,06 %.
- **Visto de paso.** Janbu simplificado, que el banco también corre en esos modelos, baja entre un 0,04 % y un
  0,41 % (078 1b −0,37 %, 081 −0,41 %). No lo he contrastado con un valor publicado.
- **Resultados del banco** recorridos con esta versión (`correr_todo.py 28 78 79 81 83 --forzar` y `77
  --forzar`). La comparativa se regenera al cerrar la tanda.

## 3. Test

`tests/test_grid_tangent_focus_v1558.py`, con la geometría del 078 1b:

- todo círculo evaluado es tangente a la recta (1e-9·R);
- la población es un círculo por centro (`attempts` = `nominal_circles` = (nx+1)(ny+1)), y el foco no rechaza
  nada;
- sin foco, y con un segundo objeto de foco, la búsqueda evalúa exactamente lo mismo con el interruptor encendido
  y apagado;
- apagado, vuelven el barrido y el filtro (regla 7).

Con la generación anulada, los dos primeros tests fallan.

Dos tests usaban el foco tangente como filtro de la rejilla, y se adaptan sin perder lo que miden:

- `test_search_effort_focus_v1187` mide la resta `attempts − total == focus_rejected` con un Focus Point, que
  sigue filtrando;
- `test_pool_threshold_v1386` afina con la tolerancia del tangente cuántos círculos quedan (380 y 434). Sus
  búsquedas se construyen con `tangent_generates = False`, el camino que el tangente sigue teniendo junto a otro
  objeto de foco. Lo dice su `_search`.

Los 452 tests de foco, rejilla, tangente, radios, búsquedas, pool y paralelo siguen en verde.

## 4. Pendiente y visto de paso (regla 6)

- **El 77 circular**, a decidir por la propietaria. O la búsqueda de `modelo.ogr` pasa a ser la del original
  (Slope Search), que queda en −0,46 / −1,16 / −0,75 %, o la fila se queda con la rejilla del banco y su
  explicación. Spencer, con la búsqueda del original, encuentra un círculo más bajo (1,6395) que el factor que la
  propia superficie de la referencia da en OGR (1,6514, 0.1.550). Es una búsqueda que encuentra más, no un cálculo
  distinto.
- **Focus Point y Focus Line con la rejilla.** Siguen filtrando. Según la ayuda de Focus Search, con un objeto de
  foco los radios no salen de los Slope Limits, así que con un punto la referencia probablemente genera el
  círculo que pasa por él. No se ha medido. Es la misma familia que «Grid/Slope/Block no generan hacia una
  ventana punto» (hallazgo de 0.1.551). Candidata a ficha.
