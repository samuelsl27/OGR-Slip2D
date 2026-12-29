# OGR Slip2D v0.1.551

**D484 (paquete P11).** Una ventana de Slope Limits de anchura nula, [a, a], es un punto por el que la superficie
de la Path Search puede aflorar, como en la referencia. Antes desaparecía y no salía ninguna superficie válida.

## 0. Lo que se encontró

- **La ficha se reproduce con 0.1.550.** En el 62 no circular, con [0, 0] y [75, 150], salían 0 válidas de 39 983.
- **El filtro no era el culpable.** `_within_slope_limits(0.0, …)` acepta x = 0, como ya decía la ficha. El fallo
  estaba antes de generar nada: la Path recortaba cada ventana al terreno y se quedaba solo con las de anchura
  mayor que 1e-9. [0, 0] se perdía y la ventana de inicio, la más cercana al pie, pasaba a ser [75, 150]. Las
  superficies nacían en la coronación y ninguna podía cumplir los límites.
- **Las demás búsquedas, medidas sobre el 62 con [0, 0] (regla 6: se anota, no se arregla aquí):**
  - **Simulated Annealing** ya funcionaba: da lo mismo con [0, 0] que con la ventana abierta.
  - **Grid, Slope y Block** no generan hacia un punto, ni con este cambio ni antes. Pero lo dicen: «end outside
    the Slope Limits [0, 0] and [75, 150]», o «grid centres with no valid radius». No es un fallo silencioso. Se
    apunta como candidata a ficha, porque la referencia sí admite un punto con estas búsquedas.

## 1. El cambio

`ogr_slip2d/search.py`, `PathSearch._run`: una ventana se descarta solo si no toca el terreno. Para eso se usa una
tolerancia de 1e-9 del ancho del terreno, relativa. Las ventanas de anchura positiva se recortan exactamente igual
que antes: `max(lo′, min(hi, x_right))` es `min(hi, x_right)` siempre que la anchura sea positiva.

## 2. Medido

`rep_D484.py` (62 no circular, 2000 superficies, Spencer):

| Ventana | Válidas | Inválidas | FS |
|---|---|---|---|
| ±0,2 (la del banco) | 2000 | 459 | 1,0348 |
| [0, 0] exacta, 0.1.550 | 0 | 39 983 | — |
| [0, 0] exacta, 0.1.551 | 2000 | 476 | 1,0340 |

La referencia da 0,999. El banco, con su número de superficies, daba +0,20 %.

## 3. Test

`tests/test_point_slope_limit_v1551.py`, en el talud de demostración con [35, 35] (el vértice del pie) y [0, 20]:
hay válidas, todas afloran en x = 35 y en [0, 20], y una ventana [80, 80] fuera del terreno sigue descartada. Sin
el cambio fallan dos de los tres.

## 4. En el banco (fuera de git)

El conversor de los originales del banco deja la ventana nula exacta cuando la búsqueda es Path o SA. Para Grid, Slope y Block la
sigue abriendo ±0,1 % y lo dice. Pendiente: regenerar el 62 y correrlo.
