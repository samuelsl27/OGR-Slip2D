# OGR Slip2D v0.1.537

**D379 cerrada: con «Use checks for depth, elevation, concave surface» apagado, lo que rechaza el paseo de Optimize
llega a las notas de la corrida.** Ningún factor se mueve.

## 0. Lo que se encontró

- **El prompt se redactó con 0.1.377 y el defecto seguía vivo en 0.1.536.** Las líneas que citaba se habían movido
  (`_evaluator_for` está en `optimize.py:503` y el paseo, en `_walk` desde 0.1.385), pero el mecanismo era el mismo:
  - con las comprobaciones apagadas, el paseo evalúa con una **copia superficial** de la búsqueda, con los dos filtros
    de superficie vaciados;
  - los contadores de rechazo de `_RUN_COUNTERS` son enteros, así que cada `+= 1` del paseo se quedaba en el
    `__dict__` de la copia;
  - `BaseSearch.run` escribe las notas después de la optimización con los contadores de la búsqueda, que el paseo no
    tocaba. Las notas sueltas sí llegaban, porque la copia comparte la lista `_pending_notes`.
- **Medido antes de tocar nada** (regla 6):
  - en el talud de demostración, un paseo directo con `step_fraction` 0,5 y extremos libres: la copia contaba **277**
    bases sobre el terreno en 4000 evaluaciones, y la búsqueda, 0;
  - en una Path Search de 20 superficies con Optimize (semilla 10116, semilla del paseo 13, 200 iteraciones): 5 bases
    sobre el terreno en la copia, y la corrida sin ninguna nota;
  - la sonda S9 de la auditoría del cómputo (caso 002, Simulated Annealing, Spencer) se reproduce al dígito: 3 bases
    en la copia y 0 en la búsqueda, con F = 1,3279556614123529.
- **Una trampa al medir, que no es un defecto:** la primera comparación con el árbol de 0.1.536 dio factores
  distintos en cada corrida. No era el arreglo: `BaseSearch` pasa al paseo `optimize_seed` de la búsqueda, no la
  `seed` de `OptimizeSettings`, y sin él el paseo no tiene semilla. Con `optimize_seed = 13`, los factores de 0.1.536 y
  0.1.537 son iguales bit a bit.

## 1. Qué cambia

- `optimize_surface` elige el evaluador dentro de la congelación, como antes, y lo pasa a `_walk`. Si es una copia,
  al terminar el paseo (también si se detiene a medias) suma a la búsqueda la diferencia de cada contador entre el
  final y el momento de copiarla. Es la opción A de la ficha, la de los trabajadores de la rejilla (D255).
- Dos ayudantes nuevos en `ogr_slip2d/search.py`, `run_counters` y `add_run_counters`, son ahora la única forma de que
  una copia de la búsqueda devuelva lo que contó: los usan el paseo, el trabajador de la rejilla (`_grid_batch`) y la
  fusión de `_parallel_grid_run`. Una sola lista, `_RUN_COUNTERS`, para reiniciar, traer de los trabajadores y traer
  del paseo.
- El censo de la búsqueda (`outside_slope_limits`, `misses_ground`, `leaves_external`, `no_valid_radius`) **no** se
  toca: se copia al resultado antes de la optimización (D263), así que el paseo no entra en él, como antes.
- Con las comprobaciones encendidas no cambia nada: el evaluador es la propia búsqueda.

## 2. Tests

- `tests/test_optimize_walk_counters_v1537.py` (7 casos, ~0,7 s):
  - con las comprobaciones apagadas, la búsqueda y `bases_above_ground` cuentan lo mismo que la copia, y la corrida
    lleva la nota `search.base_above_ground`;
  - un paseo detenido a las 150 evaluaciones también lo devuelve;
  - con las comprobaciones encendidas no hay copia;
  - los factores son los de 0.1.536 (1,1064375430805855 apagadas y 1,1055069034777623 encendidas).
  - Contra el árbol de 0.1.536 fallan 3 de los 7: los tres que miden la nota y los contadores.
- Sonda S9 con 0.1.537: `wide_checks_False` lleva la nota de las 3 bases y `walk0_lost` vacío; los cuatro factores,
  los de la ficha.

## 3. Cierre en el banco

- `d379()` en el `verificar_cierres.py` de la raíz mide en vivo la Path Search del test con las comprobaciones apagadas
  y encendidas, y pide las tres clases del test. Con 0.1.537 da **CUBIERTO POR TEST** (la copia cuenta 5, la búsqueda
  5, `bases_above_ground` 5, con nota; encendidas, ninguna copia). Contra el árbol de 0.1.536 da **SIGUE ABIERTO**
  (la búsqueda 0, sin nota), así que la comprobación discrimina.
- Instantánea `Evaluaciones/0.1.537` de la raíz, D379 retirada de `ERRORES_Y_DISCREPANCIAS.md` con su renglón en el
  índice, podada de `PAQUETES` (P1 queda con D182, D183, D205 y D235) y tachada en la cadena de P1. Prompts
  regenerados: 18, con las 4 FALTA anteriores (D469, D470, D473, D474). `auditoria_invariantes.py` con 0 ERROR en la
  raíz y en el 02; instantánea `--forzar`.
