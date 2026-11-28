# OGR Slip2D v0.1.527

**D261 cerrada.** Hay partidas en las que todos los intentos del paseo de Monte Carlo de *Optimize Surfaces* se
rechazan antes de evaluarse. Con tolerancia 0, negativa o NaN, ese paseo no terminaba nunca. Ahora termina:
después de cinco pasadas seguidas sin ninguna evaluación, con el paso ya en su mínimo, el paseo está en un punto
fijo. Además, el API rechaza `search.optimize_tolerance` ≤ 0 o NaN. Ningún número cambia: el corte solo actúa
donde el criterio de convergencia no puede.

## 0. Lo que se encontró

- **La ficha se reproduce exacta con 0.1.526.**
  - Con tolerancia 1e-9, el talud de ejemplo, Bishop, la partida plana (10, 25)–(35, 15) y el techo cóncavo a 0
    vuelven con 10 pasadas y 0 iteraciones.
  - Con tolerancia 0, `timeout 30` lo mata (código 124).
- **Por qué no termina.**
  - Solo `_score` gasta una iteración. Un intento que `_moved` no puede colocar, o que `_admissible` rechaza,
    hace `continue` sin gastarla.
  - Con el paso en su mínimo, lo único que para el bucle es `_converged`, que pregunta `abs(...) < tolerance`.
    Con 0, con un valor negativo o con NaN, eso nunca es verdad.
- **El NaN pasaba también todas las cotas del API.** `value <= lo` es falso con NaN, así que `_check_bounds`
  dejaba pasar un NaN en cualquier ruta acotada, `methods.tolerance` incluida. No estaba en la ficha.
- **Por qué el corte no mueve ningún número (razonado, y medido abajo).**
  - Cinco pasadas sin evaluar no mejoran nada, así que dejan iguales las cinco últimas entradas de la ventana.
  - Con una tolerancia por encima del redondeo de su media, `_converged` ya ha parado el paseo en esa pasada o
    antes.
  - El contador vuelve a cero cuando el paso se reduce, igual que la ventana.
  - **El único caso que cambia** es una tolerancia positiva por debajo de ese redondeo. Por ejemplo 1e-20, que el
    API acepta, muy por debajo del mínimo del diálogo (1e-9). Ahí, un paseo atascado se para en vez de seguir
    sorteando a la espera de un intento que pueda evaluar. Lo encontró la revisión de esta versión.
- **Medido en el mismo proceso.** Con el techo a 5°, tolerancia 0 y semilla 1, el mismo paseo con el corte y
  sin él da el mismo resultado:
  - uno a uno: F = 1.2853225185331694, 4000 iteraciones, 1150 pasadas, 863 aceptados y 3137 rechazados;
  - *Explore All Vertices*: F = 1.293217132118866, 4000 iteraciones y 344 pasadas.

  Coinciden con 0.1.526, medidos aparte con su árbol.

**Reportado aquí, sin arreglar y pendiente de la propietaria.** Es el paso 4 de la ficha. Con el techo cóncavo a 0
y una partida plana, el paseo devuelve la partida con 0 evaluaciones y no lo dice, aunque la tolerancia sea
positiva: es la fila de 1e-9 de arriba. Con el techo a 5°, el mismo paseo baja a 1,28532. Propuesta: ficha D472 en
P5, sin versión.

## 1. Qué cambia

- **`ogr_slip2d/optimize.py`:**
  - constante nueva `_STALL_PASSES = _CONVERGENCE_WINDOW`, con su porqué;
  - en `_walk`, un contador de pasadas seguidas sin evaluar, que vuelve a cero cuando una pasada evalúa algo o
    el paso se reduce. Se comprueba después de `_converged`.
  - No se eligieron las otras dos opciones de la ficha:
    - un tope de pasadas cortaría también paseos que evalúan;
    - contar como iteración un rechazo barato cambiaría lo que significa *Maximum Iterations* y todos los
      números del banco.
- **`ogr_api/settings_schema.py`:**
  - `search.optimize_tolerance` entra en `_BOUNDS`, estricta («positive»), como `methods.tolerance`;
  - `_check_bounds` rechaza el NaN en todas las rutas.
- **El diálogo no cambia** (de 1e-9 a 1).

## 2. Tests

`tests/test_optimize_walk_terminates_v1527.py`: 7 tests, unos 3 s.

- **La partida plana con tolerancia 0, −1 y NaN**, en los dos modos, vuelve con 0 iteraciones y la misma superficie.
  `_converged` va envuelto en un contador que lanza a las 20 000 llamadas, para que el árbol viejo falle y no
  cuelgue la suite.
- **El control.** Con el techo a 5° se comparan, en el mismo proceso, el resultado con `_STALL_PASSES` y con
  `_STALL_PASSES = inf`, en los dos modos: tienen que coincidir.
- **Regla 7 en el API:** se rechazan 0, −1 y NaN, y se acepta 1e-9.

**Mutantes.** Con `_STALL_PASSES = inf` y sin la cota, fallan 4 de 7: los tres del paseo, por `_Hung`, y el del
API.

## 3. En el banco

- `_tools/sonda_d261.py` y `d261()` en el `verificar_cierres.py` del 02, como CUBIERTO POR TEST.
  - La sonda pone la tolerancia en el proyecto, como la trae un `.ogr` escrito a mano, y corre en un subproceso
    con un plazo de 60 s.
- **Con este árbol:** «tolerancia 0: el paseo termina con 10 pasadas y 0 iteraciones; el API rechaza
  search.optimize_tolerance = 0».
- **Con el de 0.1.526** (`PYTHONPATH`): NO SE SOSTIENE, «el paseo con tolerancia 0 no termina en 60 s; el API
  acepta search.optimize_tolerance = 0».

## 4. Pendiente

- **Para OGR-Core (la propietaria lo lleva a esa sesión).** Que `check_analysis_settings` rechace
  `search.optimize_tolerance` ≤ 0 o no finita, para que el lector del `.ogr`, la ventana y el API digan lo mismo.
  Hoy, un `.ogr` con 0 ya no cuelga el paseo, gracias al corte de arriba, pero nadie lo dice.
- La suite entera se corre al cerrar la tanda P5d (D261, D260, D264 y D258).
