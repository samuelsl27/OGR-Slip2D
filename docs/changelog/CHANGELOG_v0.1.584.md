# OGR Slip2D v0.1.584

**Fija OGR-Core v0.2.32 y cablea tres de sus cuatro pedidos de la tanda P11d.** El ángulo de usuario del
Corps of Engineers #1 (D544). La forma del Fellenius con los empujes del agua en las caras y la fuerza de un
anclaje en la dovela de su cabeza (D500). Las cuatro reglas nuevas del núcleo, preguntadas en el análisis, la
API y los diálogos. El Janbu generalizado (D501) y el freático como dato de la malla de presiones (D543) van en
sus propias versiones. Ningún valor por defecto cambia un número.

## 0. Lo que se encontró

- **El ángulo de la EM es 19,4°, y ahora consta.** `test_modified_swedish_v198` decía que el ejemplo del
  apéndice G «no imprime» la inclinación y la fijaba en 18° (la de las tablas) y en 18,43° (el 3:1 de la
  figura G-5). La EM sí la da, en el texto de la sección G-5 (p. G-9): «the average embankment slope is 2.84
  (horizontal) to 1 (vertical), yielding an interslice force inclination of 19.4 degrees». Lo repite el
  resumen G-8 del ejemplo 1, F = 1,35. Con 19,4°, las doce dovelas de la figura G-9 cierran en **1,3583**
  (+0,61 %); con 18,43°, en 1,3435 (−0,48 %). El test viejo no se toca: valida la recursión, no el ángulo.
- **El sentido del ángulo de usuario no se puede leer de la geometría, como la cuerda.** Corps #1 lo pide
  en `_theta_angles(slices)`, que tiene subclases en tres archivos de tests con esa firma. Cambiarla las
  rompía. El sentido de la superficie (`slide_sign`) lo deja `compute_fos` en el método antes de pedir los
  ángulos. Un método resuelve una superficie a la vez.
- **VM03 (manual de verificación nº 3 de otra referencia, Fellenius a mano), con OGR sobre el círculo publicado y 20 dovelas:**

  | Caso | A mano | Turnbull y Hvorslev | Empujes en las caras | Empujes + cabeza |
  |---|---|---|---|---|
  | Etapa 1 | 1,424 | 1,4797 (+3,9 %) | **1,4304 (+0,45 %)** | — |
  | Anclado | 1,534 | 1,6281 (+6,1 %) | 1,5788 (+2,9 %) | **1,5400 (+0,39 %)** |

  Lo que queda (+0,4 a +0,5 %) no es de la forma. El cociente entre las dos formas de OGR, 0,96668, es el de
  las tablas del manual (1,4216/1,4719 = 0,96583) a 0,09 %. El resto lo deja igual el corte de OGR en las dos
  formas. Por eso el test pide 0,5 % a la cifra del manual y 0,15 % al cociente; el 0,3 % del plan era
  optimista.
- **Anomalía, sin corregir (regla 6).** El Fellenius de Turnbull y Hvorslev del VM03 daba 1,4759 con OGR
  0.1.547 (`G5_Problema001.md`) y da 1,4797 ahora (+0,26 %). No sale del suelo de resistencia en tracción
  (ninguna base en tracción; con `SIGNED_EFFECTIVE_NORMAL` apagado, el mismo número). Las dovelas no son de
  1 m (8 → 8,991): algún corte entre 0.1.547 y hoy las movió. Queda para el banco.
- **La fuerza en la cabeza mueve también Spencer**, −0,85 % (1,6856 → 1,6713). El plan decía que «apenas».
  La línea de acción es la misma, pero el reparto entre dovelas cambia el λ. Bishop anclado pasa de 1,6903
  (+1,5 % sobre el 1,665 a mano) a 1,6775 (+0,75 %).
- **Identidad hidrostática de las dos formas del Fellenius.** Con el talud bajo agua quieta, el círculo y la
  poligonal dan el mismo factor bit a bit en las dos formas. Con el freático cortando las caras dan 3e-5 y
  1,4e-4, el error de la regla de 9 puntos de `interslice_water_thrust` sobre una presión con un codo.
- **El diálogo redondea lo que enseña.** 1/3 se ve como 0,333, y aceptar Propiedades del proyecto sin tocar
  nada lo habría guardado así: el archivo cambiaba y todo resultado salía caducado. Un valor que el cuadro
  sigue enseñando redondeado se queda como estaba (`_kept`).
- **El MCP no se genera solo.** `settings_set` pasa por el esquema de la API, así que los ajustes de
  `advanced` llegan solos, pero `support_set` y `support_pattern_add` son envoltorios escritos a mano: se les
  añade `force_at_head`.

## 1. Qué cambia

- **Fijación**: `pyproject.toml` y `AGENTS.md` a `v0.2.32`, con el `.venv` reinstalado desde la etiqueta
  (`--no-deps --force-reinstall`).
- **Se quitan las condiciones del puente** `b61412c`: `janbu_generalized` en `METHOD_NAMES` y en la página de
  métodos, `advanced.ordinary_pore_force` en `CHOICES` y las cuatro muestras de `test_setting_refusals_v1350`.
  Quedan dos excepciones hasta que el motor tenga el método: `_PENDING` en `test_methods_page_v178` y
  `pending` en `test_labels_spanish_v1321`. Mientras, su casilla sale atenuada con su aviso.
- **D544**, en `methods/modified_swedish.py`: `CorpsOfEngineers1(interslice_angle_deg=...)`, θ =
  `slide_sign`·ángulo y el interruptor `USER_ANGLE_FOR_CORPS1`. `build_method` lo pasa desde
  `advanced.corps1_interslice_angle_deg`.
- **D500, Fellenius**, en `methods/ordinary.py`: `OrdinaryFellenius(pore_force=...)` y
  `ORDINARY_PORE_FORCES`, en los dos caminos (círculo y general). Con `"side_water_thrusts"`:
  - N′ = W cos α − u·l + (U_L − U_R) sen α;
  - el agua del estanque y de la grieta entera, porque es el equilibrio con todas las fuerzas del agua;
  - un valor desconocido lanza `ValueError`, para que ninguna puerta que se salte la regla calcule otra forma
    sin decirlo.
- **D500, anclaje**, en `support_integration.py`: `FORCE_AT_HEAD_APPLIED` y `SupportEffect.at_head`. La dovela
  bajo `head.x` recibe la fuerza, y la magnitud, la dirección y el punto de cruce no cambian. Sin efecto en
  `_held_boundaries`.
- **Reglas**: `check_analysis_settings` pregunta las cuatro. En la API:
  - `_RULES` lleva el ángulo y la relación;
  - `CHOICES` lleva la forma;
  - `support_set` y `support_pattern_add` aceptan `force_at_head` y piden la regla;
  - `support_info` lo enseña.
- **Interfaz**:
  - en la página de métodos, tres filas, cada una atenuada mientras su método no está marcado: el ángulo del
    Corps #1 (casilla y valor), el agua del Fellenius y la línea de empujes de Janbu;
  - en Propiedades del soporte, «Aplicar la fuerza en la cabeza», solo activa con un tipo que la admite;
  - todo con `tr()` y su español.

## 2. Pruebas

- `tests/test_corps1_user_angle_v1584.py` (7): EM G-9 con 19,4° a 1 % de 1,35. Espejo: el mismo factor y
  `boundary_ratios` con el signo del sentido. El ángulo mueve el factor (5° < cuerda < 40°). None y el
  interruptor apagado son la cuerda. `build_method` lo pasa, y el análisis rechaza 90°.
- `tests/test_ordinary_side_water_v1584.py` (9): la identidad bajo agua (círculo y poligonal, 1e-12), con el
  freático cortando las caras (3e-4), el VM03 (0,5 %) y su cociente (0,15 %). La opción mueve el número, el
  valor por omisión es el de antes, y la forma desconocida la rechazan el análisis y el constructor. La normal
  publicada es la de la forma.
- `tests/test_support_force_at_head_v1584.py` (8):
  - la dovela de la cabeza, con el resto igual;
  - otro tipo conserva el cruce;
  - VM03 anclado al 0,5 %;
  - las reglas en el análisis y la API;
  - ninguna cara sostenida;
  - mueve el Fellenius, y el interruptor apagado es el cruce.
- `tests/test_p11d_settings_v1584.py` (8): la API acepta y rechaza los tres ajustes, `settings_get` dice los
  rangos. En el diálogo, lo no tocado se queda bit a bit, lo puesto se escribe, cada control se atenúa sin su
  método, y un valor de archivo fuera de rango se enseña tal cual.

Lista de comprobación de la guía de interfaz:

- **Identidad**: sin cambios ni marcas.
- **Acción**: no aplica, ninguna acción nueva.
- **Diálogo**:
  - los valores salen del modelo;
  - cada control tiene su test de regla 7;
  - sin `exec()`;
  - sin estado global;
  - el ajuste a 1366×728 lo mide `test_dialogs_fit_v1315` en la suite.
- **Resultado y lienzo**: no aplica.
- **D-4, deuda que ya estaba**: como los demás ajustes avanzados de los métodos (λ, fuerzas entre dovelas, la
  resistencia en tracción), estos no salen en el visor de información ni en el informe, que vive en el núcleo.
  Se reporta y no se corrige de paso.
