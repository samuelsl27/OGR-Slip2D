# OGR Slip2D v0.1.577

**Fija OGR-Core v0.2.30 y aplica los dos topes del enjambre de partículas multimodal (D495).** El núcleo
añade `SearchSettings.pso_max_minima` (como mucho tantos mínimos, los de menor factor) y
`pso_max_minima_fos` (solo los mínimos con factor menor que ese valor), con `None` por defecto y sus dos
reglas. Aquí:

- el enjambre los aplica a la lista de mínimos que informa, antes de que la optimización los recorra, y
  solo en el modo multimodal;
- las tres puertas preguntan las dos reglas del núcleo: `check_analysis_settings`, los `_RULES` de la API y
  el diálogo de Opciones de superficie, que tiene dos filas nuevas en el panel del enjambre.

## 0. Lo que se encontró

- **Dónde se aplican los topes.** La ayuda de la referencia no dice si cuentan antes o después de optimizar
  los mínimos; sus originales solo los declaran (`b_maxMins`/`maxMins` y `b_maxFS`/`maxFS` en la sección
  del enjambre; el 103 y el 105 MMO piden como mucho 4, por debajo de 3). Se aplican a los mínimos que
  informa el enjambre: son su salida, y la optimización solo baja un factor, así que un mínimo que pasa el
  tope de factor lo sigue pasando después. Primero el tope de factor y luego el de número, para que el de
  número se quede con los más bajos de los que cumplen. La superficie crítica de la corrida sigue siendo la
  más baja de todo lo evaluado: los topes deciden qué mínimos se informan y se optimizan.
- **El diálogo no tenía dónde ponerlos.** Un ajuste sin editor en la ventana es lo que D08 tuvo que
  arreglar, así que van dos filas, activas solo con «Informar de varios mínimos»: «Número máximo de
  mínimos» (casilla y entero desde 1) y «Solo mínimos con factor de seguridad menor que» (casilla y número
  mayor que 0). Sin marcar, sin tope (`None`). Un valor de un archivo que la regla rechaza se enseña tal
  cual, sin recortar, y el análisis lo rechaza con su motivo (el patrón del lambda mínimo, D473).
- **En el banco, el modelo `modelo_mmo.ogr` del 105 ni siquiera buscaba en modo multimodal**: tomaba la
  búsqueda del banco (50 partículas, 50 iteraciones, un mínimo). El conversor del banco no traía la
  configuración del enjambre del original; desde hoy trae partículas, iteraciones, modo, radio y topes
  (fuera del programa, en el banco). Lo que se midió está en la sección 4.

## 1. Cambios

- `pyproject.toml`: `ogr-core @ ...@v0.2.30` (y las dos menciones de `AGENTS.md`).
- `ogr_slip2d/particle_swarm.py`: `ParticleSwarmSearch(max_minima=None, max_minima_fos=None)` y
  `_capped`, que `_report_minima` aplica a las semillas de especie en el modo multimodal.
- `ogr_slip2d/analysis_runner.py`: `build_search` pasa los dos topes; `check_analysis_settings` pregunta
  `pso_max_minima_refusal` y `pso_max_minima_fos_refusal`.
- `ogr_api/settings_schema.py`: `search.pso_max_minima` y `search.pso_max_minima_fos` en `_RULES`.
- `ogr_gui/dialogs/grid_dialogs.py`: las dos filas del panel del enjambre, su lectura y su escritura, y los
  valores por defecto (sin tope).
- `ogr_gui/i18n/__init__.py`: el castellano de las dos filas y sus ayudas.

## 2. Tests

- `tests/test_pso_minima_caps_v1577.py` (nuevo, 9 casos), sobre el talud de dos capas del 103 (Guo y
  Griffiths 2020), con una corrida sin topes compartida: con la misma semilla, el tope de número deja los
  `n` primeros mínimos y el de factor exactamente los que quedan por debajo (regla 7, contra la corrida sin
  topes, nunca contra un número guardado); los dos juntos; nada en el modo de un mínimo; `build_search`
  los pasa; el análisis, la API y el diálogo rechazan o escriben lo que deben. Mutantes: sin `_capped`
  fallan 3; sin las reglas en el análisis, 1.
- `tests/test_setting_refusals_v1350.py`: las dos muestras de los códigos nuevos ya no dependen de que el
  núcleo los tenga.

## 3. Interfaz (lista de comprobación de la guía)

- Identidad: nada de la tabla cambia; ningún nombre comercial.
- Acción: no aplica (dos campos de un diálogo que ya está en el menú).
- Diálogo: valores leídos del modelo; cada control con su test; cabe en 1366×728 (`test_dialogs_fit_v1315`,
  en la suite); sin `exec()`; probado sin pantalla.
- Resultado y lienzo, proceso largo, mensaje: no aplica.
- Suite: el diálogo no tiene gemela en `ogr_ui`.

## 4. Lo que se midió en el banco

Los cinco originales multimodales del 02 (103 MMO en sus cuatro razones y 105 MMO), convertidos con la
configuración del enjambre del original (50 partículas, 500 iteraciones, radio del 10 %, como mucho 4
mínimos por debajo de 3) y buscados en OGR con y sin los topes, en el mismo proceso
(`_auditoria/P11c/d495_enjambre.*` del banco):

- **los topes no cambian nada en ninguno:** el enjambre informa de 2 a 4 mínimos por método, nunca más del
  tope. Los 7 mínimos que se anotaron al preparar D495 eran del modelo del banco con 50 iteraciones, no de
  la configuración del original;
- **103 MMO:** Spencer entre +0,17 y +0,22 % de la referencia y GLE entre +0,05 y +0,65 %;
- **105 MMO:** Bishop +1,62 %, Janbu +2,18 %, Spencer +2,82 % y GLE +0,92 % (el modelo del banco, con un
  mínimo y 50 iteraciones, daba +1,53, +1,76, +3,81 y +1,35 %). Lo que queda no viene de los topes: es la
  sensibilidad de Surface Altering al arranque, ya medida en D540.

Así que la regla 7 de los topes se demuestra en el test (sección 2), donde el enjambre sí informa de más
mínimos que el tope; en el banco no hay hoy ningún modelo donde muerdan.

## 5. Pendiente

- Avisar a OGR-Core para que corrija la fila de Slip2D en `docs/consumidores.md` (su trabajo `pins` está en
  rojo hasta entonces).
