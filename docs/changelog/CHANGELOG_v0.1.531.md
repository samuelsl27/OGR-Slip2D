# OGR Slip2D v0.1.531

**Fija OGR-Core v0.2.16, y la tolerancia de *Optimize Surfaces* pasa a la regla del núcleo** (la segunda mitad de
D261). La regla es `ogr_core.project.rules.optimize_tolerance_refusal`, código `rule.optimize_tolerance_not_positive`.
La preguntan `check_analysis_settings` y el API. El API deja de tener una cota propia para esa ruta.

## 0. Lo que se encontró

- **Un `.ogr` o un guion llegaban al cálculo con cualquier tolerancia.** El 0, un valor negativo, NaN o +inf se
  calculaban sin decir nada. Desde 0.1.527 el paseo termina siempre por el corte de punto fijo, pero con +inf para a
  las cinco pasadas, encontrara lo que encontrara: es una tolerancia que cualquier pasada cumple. Ahora el cálculo se
  rechaza con el código del núcleo, igual que una técnica desconocida (D259).
- **Lo que decía 0.1.527 del NaN en el API era falso.** Su changelog (§0: «El NaN pasaba también todas las cotas del
  API») y su comentario en `_check_bounds` daban por hecho que un NaN llegaba a las cotas.
  - **No llegaba:** `coerce_value` (`ogr_api/coerce.py`) rechaza desde 0.1.194 cualquier float que no sea finito,
    NaN y ±inf incluidos, antes de mirar ninguna cota.
  - **El test de 0.1.527 pasaba**, pero por ese otro camino. La prueba del NaN que se añadió a `_check_bounds` no
    podía dispararse.
  - **Ahora:** esa prueba se quita (la expresión vuelve a la de 0.1.526) y el comentario dice dónde se rechaza de
    verdad.
  - Al redactar esta versión se repitió la idea al revés: «la cota del API deja pasar +inf». También era falsa, por la
    misma razón, y la midió el test nuevo antes de escribirse aquí.
- **Se pregunta siempre, no solo con la casilla de *Optimize Surfaces* marcada.** Es lo mismo que con la técnica.
  Además, el *Optimize* del menú (`run_configured_optimization`) lee la tolerancia con la casilla desmarcada y pasa
  por `check_analysis_settings`.

## 1. Qué cambia

- **`pyproject.toml`:** `ogr-core @ …@v0.2.16`, con su línea en el comentario de la fijación. `AGENTS.md` dice la
  etiqueta nueva en sus dos sitios.
- **`ogr_slip2d/analysis_runner.py`:** `check_analysis_settings` pregunta `optimize_tolerance_refusal`, justo después
  de la técnica.
- **`ogr_api/settings_schema.py`:**
  - `search.optimize_tolerance` sale de `_BOUNDS` y de `_STRICT_LOWER`.
  - Entra en `_RULES`, que da la regla del núcleo y el rango que enseña `describe` («positive and finite»).
  - `_check_rule` la pregunta sobre el valor y responde con la frase del núcleo, la misma que da el cálculo.
- **`tests/test_setting_refusals_v1350.py`:**
  - la muestra de `rule.optimize_tolerance_not_positive` deja de estar condicionada a que el núcleo tenga el código;
  - el censo AST de frases sin código cubre `optimize_tolerance_refusal`.

Ningún número cambia. La tolerancia por defecto (1e-9) y cualquier valor finito positivo pasan intactos.

## 2. Tests

- **`tests/test_optimize_tolerance_rule_v1531.py`:** 7 tests, en menos de 1 s.
  - **Regla 7.** `check_analysis_settings` rechaza 0, −1, NaN y +inf con el código del núcleo. Con 1e-9, 1e-3, 5 y
    el valor por defecto no dice nada.
  - **La regla llega al resultado.** `run_analysis` y `run_configured_optimization` lanzan `AnalysisNotConfigured`.
  - **La identidad entre puertas.** El API rechaza 0 y −1 con la frase del cálculo, palabra por palabra, y NaN y +inf
    en `coerce_value`.
  - La ruta ya no está en `_BOUNDS`, y `describe` sigue dando el rango.
- **Mutante:** con `analysis_runner.py` y `settings_schema.py` de 0.1.530 fallan 6 de 7. El que pasa es el de los
  valores buenos.

## 3. Pendiente

- La fila de Slip2D en `docs/consumidores.md` de OGR-Core sigue diciendo `v0.2.15` y su v0.1.521. Se corrige allí,
  en la sesión de OGR-Core: `v0.2.16`, su v0.1.531.
- D472 (el paseo que devuelve la partida sin decir por qué) sigue abierta en P5.
