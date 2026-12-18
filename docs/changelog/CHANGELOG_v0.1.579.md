# OGR Slip2D v0.1.579

**Fija OGR-Core v0.2.31: la grieta de tracción llena hasta una altura sobre su propio contorno (D546) y
«Solo superficies convexas» en el enjambre de partículas (D495).** El núcleo añade
`WaterLevelMode.FILLED_HEIGHT_ABOVE_BOUNDARY` con `TensionCrackProperties.height` y su regla
`tension_crack_height_refusal`, y `SearchSettings.pso_convex_only`. Aquí se cablean en el diálogo, la API, el
servidor MCP y el análisis, y se quitan las condiciones del puente `b2ff6e1`.

## 0. Lo que se encontró

- **La grieta.** La referencia llena la grieta «hasta una profundidad» medida desde el contorno de la grieta.
  Con un contorno inclinado (el 027-4 del banco, de (30,785; 26,822) a (60,96; 30,175) m, con 6 ft de agua) la
  cota del agua depende de dónde corta la superficie, y ningún modo lo decía. El motor ya pasaba al núcleo la
  cota del contorno en la x de la pared (`slicer._apply_tension_crack`), así que el modo nuevo no necesita nada
  más del motor. El 027-4 pasa de −3,0…−3,6 % a ±0,00 % de la referencia en sus ocho métodos.
- **«Solo convexas» del enjambre: qué dice la referencia.** Su ayuda de la búsqueda por bloques (a la que
  remiten caminos, Cuckoo y Simulated Annealing) dice que la casilla descarta las superficies no convexas que la
  búsqueda GENERA; la de Optimize Surfaces, que la optimización usa los ajustes de Surface Options del método de
  búsqueda (cotas, profundidad y «superficies cóncavas») cuando está marcada «Use checks for depth, elevation,
  concave surfaces». El PSO de superficies no circulares de Cheng et al. (2007, *Computers and Geotechnics*
  34(2), 92-103) exige superficies cóncavas hacia arriba al generarlas. Las partículas de OGR son círculos,
  convexos siempre, así que la casilla solo puede actuar en la optimización de las superficies del enjambre, y
  con «Use checks» marcada (los 20 originales del banco con enjambre la marcan). Decisión de la propietaria
  (2026-12-18), después de esta lectura.
- **Dos caminos equivocados antes de ese.** (1) Poner a 0° el ángulo cóncavo máximo no hacía nada con las
  comprobaciones apagadas, porque el techo cóncavo de `optimize_surface` solo existe con ellas: la casilla es
  ahora su propio campo, `OptimizeSettings.convex_only`. (2) Con un techo de 0° exacto, el 105 UMO se alejaba de
  la referencia (Bishop de +1,31 a +3,96 %, Janbu de +1,21 a +4,61 %): Surface Altering propone superficies
  «cóncavas» por 3e-15 grados (73 de 179 en una corrida del 103), que se rechazaban por redondeo. Ahora un giro
  cóncavo menor que `CONVEX_NOISE_DEG` (1e-6°) cuenta como recto.
- **Lo que queda, a ficha (regla 6).** Con el margen, el 105 MMO queda igual (+0,57 / +0,66 / +1,77 / −0,01 %
  frente a +0,37 / +0,48 / +1,83 / −0,16 %), pero el UMO empeora (+2,81 / +3,60 / +3,60 / +0,66 % frente a
  +1,31 / +1,21 / +2,73 / +0,63 %). Es porque el Surface Altering de OGR SÍ propone superficies cóncavas de
  verdad (mediana 0,017°, hasta 3,1° en el 103), y su docstring dice que todas son convexas. Con la casilla
  esas propuestas se rechazan. Va a una ficha del banco de la familia de D540.
- **El puente ocultaba el modo en el diálogo.** Con la etiqueta y sin el campo de altura, el modo habría dejado
  la grieta seca (altura 0): un ajuste que no hace nada. El diálogo lo ofrece ya, con su campo.

## 1. Cambios

- `pyproject.toml` y `AGENTS.md`: `ogr-core @ ...@v0.2.31`.
- `ogr_gui/labels.py`: la etiqueta del modo, sin condición; `tests/test_setting_refusals_v1350.py`: la muestra
  de `rule.tension_crack_height_invalid`, sin condición.
- `ogr_gui/dialogs/tension_crack_dialog.py`: el campo «Altura sobre el contorno de la grieta», activo solo con
  su modo; el valor de un archivo por debajo de 0 se enseña tal cual y lo rechaza el análisis (el patrón de
  D473).
- `ogr_slip2d/analysis_runner.py`: `check_analysis_settings` pregunta `tension_crack_height_refusal`;
  `build_search` del enjambre, con `pso_convex_only`, entrega a su optimización `convex_only`.
- `ogr_slip2d/optimize.py`: `OptimizeSettings.convex_only` (falso por omisión; en `to_dict` solo si está
  activado), el techo cóncavo que impone en `optimize_surface` con las comprobaciones encendidas, y
  `CONVEX_NOISE_DEG`.
- `ogr_api/ops/search_objects.py` (`tension_crack_set`) y `ogr_mcp/server.py`: el modo y su `height`, que la
  regla del núcleo valida.
- `ogr_gui/dialogs/grid_dialogs.py`: la casilla «Solo superficies convexas» del panel del enjambre, con un
  texto de ayuda que dice qué limita.
- `ogr_gui/i18n`: el castellano de la etiqueta, el campo, su ayuda y la de la casilla.
- Siete sitios de versión a 0.1.579.

## 2. Tests

- `tests/test_tension_crack_height_v1579.py` (7 casos). Referencia externa (regla 1): el 027-4 de la referencia,
  su archivo original convertido por el banco y escrito aquí, sobre su círculo crítico: Bishop, Spencer, Janbu
  corregido y GLE a ±0,1 % de sus factores; como control, la grieta llena (lo que el banco convertía hasta la
  0.1.578) queda entre −2,5 y −4 %. Regla 7: más altura, menos factor; altura 0, la grieta seca. Las tres
  puertas: el análisis rechaza una altura negativa, la API la rechaza (negativa por la regla del núcleo, NaN e
  infinito por su propia comprobación de número) y exige la altura con su modo, y el diálogo la lee y la
  escribe con su campo activo solo en su modo.
- `tests/test_pso_convex_only_v1579.py` (4 casos), sobre el talud de dos capas del 103 con un enjambre con
  semilla: con las comprobaciones encendidas y un ángulo cóncavo de 45° marcado, la casilla mueve el factor
  crítico; con las comprobaciones apagadas no cambia nada; `build_search` entrega `convex_only`; el diálogo
  escribe la casilla.
- **Mutantes:** si `optimize_surface` ignora `convex_only`, falla el caso que lo mueve; si lo aplica sin las
  comprobaciones, falla el que dice que entonces no cambia nada.

## 3. Interfaz (lista de comprobación de la guía)

- Identidad: nada de la tabla cambia; ningún nombre comercial.
- Acción: no aplica (un campo y una casilla de dos diálogos que ya están en el menú).
- Diálogo: valores leídos del modelo; cada control con su test de que mueve el número (regla 7); cabe en
  1366×728 (`test_dialogs_fit_v1315`, en la suite); sin `exec()`; probado sin pantalla.
- Resultado y lienzo, proceso largo, mensaje: no aplica (el agua de la grieta se dibuja ya con
  `water_level_at`, que el núcleo resuelve para el modo nuevo).
- Suite: los diálogos no tienen gemela en `ogr_ui`.
