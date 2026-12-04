# OGR Slip2D v0.1.540

**El ajuste de procesos dice lo que hace: reparte la búsqueda en rejilla y nada más (D137).** Ningún número
cambia. Siete de las ocho búsquedas nunca leyeron `parallel_search` ni `parallel_cpu_percent`, y el diálogo de
ajustes prometía igualmente «En este equipo: N de M».

## 0. Lo que se encontró

- **Re-medido con 0.1.539 el 2026-12-04**, con la sonda de la ficha (un espía de `_worker_count` y de
  `processes.stoppable_pool`, `parallel_cpu_percent = 100`, Spencer): `GridSearch` sobre el 001 consulta el ajuste
  una vez y abre un pool; `PathSearch` (085 pasivo, 600 superficies) y `BlockSearch` (007, 600) no lo consultan y no
  abren ninguno. `_worker_count` tiene una sola llamada, dentro de `GridSearch._run`.
- **Las ocho, ejecutadas** (`d137()` del banco, con muestras pequeñas): solo la rejilla consulta el ajuste. La
  búsqueda en talud, Auto Refine en sus dos familias, bloque, camino, recocido simulado y enjambre de partículas
  corren en un proceso. La ficha decía «seis de siete»: el enjambre no estaba en su cuenta.
- **Nada lo decía.** Las dos ayudas emergentes hablaban de «una búsqueda» y «la búsqueda»; el docstring de
  `_worker_count`, de «the search»; y la etiqueta «On this computer: N of M» daba N procesos también con una
  búsqueda que no iba a usar más que uno. Además el diálogo llevaba **su propia copia de la regla**, con el 8 de
  `_MAX_WORKERS` escrito a mano.
- **El banco no gana nada con subir el porcentaje en este PC.** 161 de los 194 modelos del 02 llevan el 50 % y 33
  el 100 %; con 32 procesadores lógicos y el tope de 8, el 50 % y el 100 % dan los mismos 8 procesos. 49 modelos no
  son de rejilla, y en ellos el ajuste no hace nada.

## 1. Qué cambia

Decisión de la propietaria (2026-12-04): la opción B de la ficha, que el ajuste diga que es de la rejilla. La A
(repartir las búsquedas sembradas sin mover un bit) queda abierta y sería trabajo de motor con plan propio.

- `ogr_slip2d/search.py`: `PARALLEL_SEARCH_METHODS = frozenset({"grid"})` y `workers_for_share(percent,
  search_method, cpu_count)`, la regla en un solo sitio: redondea hacia abajo, nunca menos de uno ni más de
  `_MAX_WORKERS`, un porcentaje que no es número vale el 50 % por defecto, y cualquier búsqueda fuera del conjunto
  da 1. `_worker_count` la aplica (su comportamiento no cambia) y su docstring dice que es de la rejilla.
  `_MAX_WORKERS`, `_PARALLEL_MIN_CIRCLES` y la regla del foco no se tocan.
- `ogr_gui/dialogs/project_settings_dialog.py` (página Avanzado): la etiqueta pregunta a `workers_for_share` con
  la búsqueda del proyecto, en vez de copiar la regla. Con una búsqueda que no es de rejilla da 1 y lo dice:
  «En este equipo: 1 de 32 — Búsqueda por caminos corre en un solo proceso; solo la búsqueda por rejilla reparte
  sus superficies». Las dos ayudas emergentes nombran la búsqueda en rejilla y dicen que las demás usan un
  proceso. Tres cadenas nuevas con `tr()` y su castellano; las dos viejas se sustituyen.
- **Pedido a OGR-Core**, en `referencias/_traspaso_ogr-core_0.1.540/`: el comentario de los dos campos en
  `AdvancedSettings` dice «the search». Solo es un comentario; no bloquea nada.
- **Banco**: los modelos no se tocan; una nota N2 en el `LEEME.md` del 02 con la cuenta de `_MAX_WORKERS`.

## 2. Pruebas

- `tests/test_parallel_share_v1540.py` (8 casos, sin abrir ningún pool):
  - la regla y su redondeo, y que toda búsqueda fuera de `PARALLEL_SEARCH_METHODS` da 1;
  - `_worker_count` es la misma regla pasadas sus dos salidas tempranas;
  - **la declaración es el motor**: recorre el código de `ogr_slip2d` y exige que toda llamada a `_worker_count`
    esté dentro de `GridSearch`, así que un llamador nuevo hace fallar el test hasta que la declaración y el texto
    lo sigan;
  - el diálogo, construido y nunca mostrado: N de la regla con la rejilla, «1 de 32» y el nombre de la búsqueda con
    cada una de las otras seis, «1 de 32» sin nota con la casilla apagada, y las ayudas nombrando la rejilla.
  Contra 0.1.539 fallan todos los que importan la regla y los del diálogo (la etiqueta decía «8 de 32» con la
  búsqueda por camino).
- `d137()` en el `verificar_cierres.py` del 02: las ocho búsquedas ejecutadas con el espía, y el diálogo con cada
  búsqueda. CUBIERTO POR TEST; sin la declaración del motor, NO SE SOSTIENE.
- `python tests/_runner.py parallel_share parallel_search project_settings` (91, 0 fallos) e `i18n budget` (49, 0
  fallos).

## 3. La suite

- **Entera en serie** (`python tests/_runner.py`, la que tocaba: la anterior en verde fue hace 100 commits):
  7866 casos, 7864 pasan, **0 fallos**, 2 saltados, sin fugas; unos 26 min. El runner la apunta
  (`full serial run recorded`). README: 7856 → 7864.
- Antes, con el motor y el diálogo ya cambiados, `--fast --jobs 4`: 7447, 0 fallos (no vale para publicar).

## 4. El banco en la misma tanda (sin versión)

D137 se cerró en el banco con esta versión (`d137()`, CUBIERTO POR TEST; instantánea 0.1.540 del 02). Las otras
cinco fichas de la tanda P0 se cerraron sin versión con 0.1.539 y constan en `CHANGELOG_v0.1.539.md` §4–§7: D239,
D139, D236, D138 y D192. Con ellas P0 queda en D242, D375, D471 y D475.

Pruebas a mano apuntadas en `PRUEBAS_A_MANO.md` (sesión 8): el diálogo de D137.

## Lista de comprobación de interfaz (guía de interfaz)

- Identidad: no cambia nada de la tabla de identidad; ningún nombre comercial.
- Acción: no aplica (no hay acción nueva; el ajuste ya era alcanzable desde *Project Settings*).
- Diálogo: el valor sale del modelo (la búsqueda del proyecto) y de la regla del motor; el control ya tenía su
  test de regla 7 (`test_parallel_search_v197`); la etiqueta parte la línea (`setWordWrap`) para que la nota en castellano no
  ensanche la página; sin `exec()`; probado sin pantalla y sin dejar estado (`os.cpu_count` restaurado).
- Resultado y lienzo, proceso largo: no aplica.
- Mensaje: dice qué pasa (un proceso), con qué búsqueda y por qué.
- Suite: las cadenas nuevas van en `ogr_gui/i18n/__init__.py`, que tiene gemela en `ogr_ui`, pero son textos de
  Slip2D y no tocan el mecanismo: no hay nada que llevar a OGR-GUI.

## 5. Nace D476 (2026-12-05, sin versión)

Por decisión de la propietaria, al cerrar la tanda, se abre la ficha del hallazgo sin arreglar de D139. Hay 21
llamadas directas a `evaluate_circle` en el `verificar_cierres.py` del 02 que no miran `is_valid`. Están en 17
funciones, en cuatro clases:

- A: leen `.fos` y deciden con él (9);
- B: pasan el resultado como determinista a `run_global_minimum` (5);
- C: leen a propósito otra cosa que el factor (4);
- fuera de `COMPROBACIONES` (3).

Medido con 0.1.540, con un espía bajo las quince comprobaciones activas: 277 llamadas, 0 inválidas. El riesgo es
latente.

La ficha queda en P0, detrás de D475, sin versión, con su prompt largo en `_auditoria/doc/prompts_largos/D476.md`
de la raíz del banco. Criterio de cierre: `d476()`, con un recuento a 0 y un mutante que fuerza resultados
inválidos.
