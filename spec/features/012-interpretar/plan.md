# Plan 012 — Mejoras de la ventana Interpretar

Sin código. Aprobado por la propietaria el 2026-12-28 con el plan de D529, D528 y D530. Dos versiones, como
manda la spec: la **A** es 0.1.624 y la **B**, 0.1.625. Un commit por RF en `main`; el número y el changelog, en
el último de cada versión.

De lo que la spec daba por ausente, algo ya existía al empezar: E y X a cada lado, copiar la tabla, centrar la
dovela y marcarla con sus fuerzas (RF-1 a RF-3), y el factor en el combo de método (RF-11).

## Decisiones

| Decisión | Alternativa descartada y por qué | RF |
|---|---|---|
| *Data Tips* es **un solo ajuste**: el menú (excluyente) y la palabra DATA TIPS escriben el mismo modo, y la palabra devuelve el último que no era «Ninguno» | Dos ajustes, modo y encendido, como estaban: podían contradecirse, y nadie leía ninguno | 10 |
| Con «Ninguno», el lienzo de Interpretar no enseña **ningún** letrero, tampoco los propios de cada objeto (`CanvasView.tips_off`, apagado en el modelador) | Callar solo la ficha: las regiones y los soportes hablaban igual, y el ajuste no se notaba | 10 |
| Momento resistente y motor en el **motor** (`ogr_slip2d/moment_summary.py`), leídos de lo que el método publicó; si su cociente no devuelve el factor (1 %), se da el motivo y no dos números | Calcularlos en la interfaz: sería una segunda fórmula, sin validar | 10 |
| El factor crítico lleva su **rótulo enmarcado** en el eje, como en la referencia | Solo los rótulos de las consultas: no habría rótulo sobre el que preguntar | 10, 5 |
| Los datos de dovela salen de **una función del motor** (`ogr_slip2d/slice_data.py`), con valor, unidad y, si falta, su motivo; el panel los pinta | Más *getters* en la ventana: un dato que falta salía «—» sin decir por qué, y no se podía probar sin pantalla | 1 |
| El exceso de presión se **registra** en la dovela al sumarlo (`Slice.excess_pore_pressure`), sin que nadie lo vuelva a leer en el cálculo | Restarlo después: con corte de succión o presión negativa la resta no lo devuelve | 1 |
| Las filas ocultas del panel se guardan en la **sesión**, no en el proyecto | En el `.ogr`: es una preferencia de lectura, no del modelo | 3 |
| Valores sobre la superficie: diálogo **no modal**, dibujado en `_draw_overlays_again` como la línea de empuje | Una capa del lienzo: la escena se rehace en cada edición y habría dos dueños | 4 |
| Las anotaciones de Interpretar se escriben por el **paso de deshacer de la ventana principal** | Una pila propia: dos historiales del mismo proyecto | 5 |
| La tabla de métodos y el rótulo anclado viven **en la ventana**, y no en el `.ogr` | Anotaciones del núcleo: llevarían al modelo un número que cambia con cada cálculo | 5 |
| El nivel de agua ▽ es un **tipo de anotación del núcleo** (0.2.37): se guarda y sale en DXF y PNG | Dibujarlo solo aquí: no saldría en el plano, que es donde se usa | 5 |
| Un solo sitio crea la impresora, `ogr_gui/printing.py`, con el cajetín; lo podrá usar D561 | Repetir el código de la ventana principal | 6 |
| «Añadir al informe» usa las **figuras adicionales** del informe del núcleo (0.2.37) | Coser el PDF después: haría falta otra librería | 6 |
| Factor frente a λ: se **vuelve a resolver** la superficie crítica sobre una serie de λ al pedir la gráfica | Guardar las muestras en cada superficie de la búsqueda: memoria por algo que casi nadie mira | 7 |
| La leyenda se coloca desde Interpretar, sobre el lienzo, sin cambiar la pieza gemela de `ogr_ui` | Otra leyenda: dos escalas de color | 12 |

## Capas y archivos

- Motor: `ogr_slip2d/moment_summary.py`, `slice_data.py`, `slicer.py` (solo registra), `support_integration.py`
  (qué soporte puso qué fuerza), `lambda_curve.py` (B).
- Interfaz: `ogr_gui/interpret_window.py`, `data_tips.py`, `canvas/canvas_view.py`, `printing.py`,
  `dialogs/` (los diálogos nuevos), `i18n/__init__.py`.
- Núcleo (sesión de OGR-Core, 0.2.37): autor vacío, tipo `WATER_LEVEL`, figuras adicionales del informe.

## Pruebas

| RF | Archivo | Qué demuestra |
|---|---|---|
| 10 | `tests/test_moment_summary_v1624.py`, `tests/test_interpret_data_tips_v1624.py` | Formas cerradas con φ = 0; M_r/M_d = F; cada modo da su texto y «Ninguno» nada |
| 1 | `tests/test_slice_data_v1624.py` | Fuerzas entre dovelas contra la EM 1110-2-1902, apéndice G; equilibrio de cada dovela con lo que se enseña; friccional + cohesiva = resistencia; un dato ausente lleva su motivo |
| 2, 3 | `tests/test_slice_panel_v1624.py` | Avanzar cambia tabla y marca; quitar una casilla quita la fila de la vista y de la copia |
| 4 | `tests/test_values_on_surface_v1624.py` | Cada opción cambia el dibujo; «Quitar» lo borra |
| 5 | `tests/test_interpret_annotations_v1624.py` | Lo dibujado sale en las dos ventanas, se deshace y se guarda; no caduca los resultados; tabla y rótulo no llegan al `.ogr` |
| 6 | `tests/test_interpret_print_v1624.py` | Cada campo sale con su valor; vacío, no sale; la escala impresa es la pedida |
| 7 | `tests/test_lambda_curve_v1625.py` | En λ del resultado, F de momentos = F de fuerzas = F |
| 8, 9, 11, 12, 13 | `tests/test_interpret_minor_v1625.py` | Cada opción mueve filas, columnas o dibujo |

Los casos de validación no se tocan: ningún factor cambia.
