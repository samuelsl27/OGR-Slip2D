# Plan de implementación

## Enfoque

Cinco pasos, una versión cada uno. Una pieza se cambia entera de una vez: se reescriben sus importaciones y se borra la copia.
Los pasos 1 a 3 se pueden hacer ya; el 4 y el 5 esperan a una versión nueva de OGR-GUI.

```
[OGR-Core] ogr_core ─► ogr_slip2d ─► ogr_api ─► {ogr_gui, ogr_cli, ogr_mcp}
[OGR-GUI]  ogr_ui ─────────────────────────────► ogr_gui   (y nadie más)
```

| Versión | Paso | Piezas |
|---|---|---|
| 0.1.654 | 1 | dependencia, `i18n`, `themes`, `icons`, `button_floor`, `wheel_guard`, `gc_guard`, `qt_catalog` |
| 0.1.655 | 2 | `dialog_size`, `disabled_reasons`, `user_prefs`, `file_folders`, `background`, diálogo de progreso |
| 0.1.656 | 3 | `status_bar`, `snap_engine`, `snap_dialog`, `DataTipMode`, `number_box` |
| siguiente | 4 | `contours` y su diálogo |
| siguiente | 5 | `legend`, `xy_chart` |

Los números son orientativos: si entra antes otra versión, se corren.

## El ensayo

El 2027-01-01, en una copia desechable fuera del repositorio y sin instalar nada: el paso 1 aplicado con módulos puente, y la suite entera
(8846 tests, 8 procesos). Pasan 8836, fallan 6, 4 se saltan y salen 24 fugas. Explicado todo lo que falla:

| Qué sale | Por qué | Qué se hace |
|---|---|---|
| 24 fugas | la rueda, el suelo de los botones, la paleta original y el recolector, las cuatro ya consentidas, con el nombre de `ogr_ui` | cambiar el nombre en la lista blanca |
| `test_its_colours_are_the_old_literals` | fija el gris viejo de las palancas apagadas | el color nuevo, con P1 aprobada |
| `test_no_lazy_identity_translations` | cuenta todo el diccionario, y ahora entran textos de `ogr_ui`: 13, con un tope de 12 | contar solo el español propio |
| tres de `test_runner_wrapper_v1473` | dicen que el único paquete compartido es el núcleo y que el idioma vive en `ogr_gui.i18n` | decir los dos paquetes y el módulo nuevo |
| `test_a_saved_project_gives_its_path` | no es del cambio: con la carpeta temporal larga del ensayo falla igual en la 0.1.653 | nada |

De los 4 que se saltan, dos son los de siempre y dos no encuentran el banco desde la copia. Ningún test de cálculo ni de validación se mueve. **Lo que el ensayo no dice:** al borrar las copias fallarán además los tests que leen su
código por ruta, y los pasos 2 a 5 no se han ensayado enteros, solo las piezas que se citan en la spec con su medida.

## Archivos que se tocan

### Paso 1

| Archivo | Qué cambia |
|---|---|
| `pyproject.toml` | `ogr-gui @ git+https://github.com/samuelsl27/OGR-GUI@v0.2.12`. Comprobado: pide las mismas bibliotecas que ya hay, con la misma exclusión de PySide6 6.12.0, y no depende del núcleo |
| `ogr_gui/i18n/__init__.py` | conserva el español propio, lo registra y reexporta las **funciones** de `ogr_ui.i18n` y sus dos tablas, `_DICTS` y `_LISTENERS`, que nunca se reasignan. `_LANG` no: se quedaría con el valor del primer momento |
| `ogr_gui/themes/`, `resources/icons.py`, `button_floor.py`, `wheel_guard.py`, `gc_guard.py`, `qt_catalog.py` | se borran; unas 77 importaciones en 51 archivos pasan a `ogr_ui` |
| `ogr_gui/__main__.py` | `install_style(app)` |
| `ogr_gui/dialogs/misc_dialogs.py` | versión de `ogr-gui` en *Acerca de* |
| `tests/_runner.py` | `ogr_ui` compartido y fijado; cuatro entradas de la lista de fugas cambian de nombre. El runner del núcleo ya admite dos paquetes fijados (probado) |
| `tests/test_version_consistency_v176.py` | la fijación de `ogr-gui`, también con `--dev-core` |
| `tests/test_ogr_ui_adopted_v1654.py` (nuevo) | capas, una sola copia, un solo idioma, las seis claves, preferencias conservadas |
| `packaging/` | `THIRD-PARTY-NOTICES.md`; el `.spec` solo si el ejecutable no recoge `ogr_ui` |
| `AGENTS.md`, guía de interfaz, `docs/architecture.md`, `tech-stack.md`, `CONTRIBUTING.md`, README | dónde viven las piezas, y que `ogr_ui` solo se cambia en OGR-GUI |

### Paso 2

| Archivo | Qué cambia |
|---|---|
| `ogr_gui/dialog_size.py` | se queda solo `clear_layout`, en un módulo con nombre propio, `layouts.py` |
| `ogr_gui/disabled_reasons.py` | se borra; `no_iso_lines_reason` pasa a `contours.py` (hecho así en la 0.1.655: no queda un módulo homónimo) |
| `ogr_gui/user_prefs.py` | `PREFERENCES = Preferences("OGR Slip2D", "ogr-slip2d")` y la firma de los proyectos |
| `ogr_gui/file_folders.py` | se borra; `attach` en las dos ventanas |
| `ogr_gui/background.py` | se borra; `ResultsWriter` y `write_results_file` pasan a `results_writer.py` |
| `dialogs/hydraulic_properties`, `seismic_records` y `water_pressure_grid` | preguntaban a Qt directamente: pasan por `file_folders` (no estaba previsto) |
| `ogr_gui/dialogs/misc_dialogs.py` | fuera los dos diálogos de progreso |
| `ogr_gui/main_window.py` | `install_progress`, junto a la guarda de la rueda |

### Paso 3

| Archivo | Qué cambia |
|---|---|
| `ogr_gui/canvas/canvas_view.py`, `canvas/__init__.py` | formas de enganche guardadas, punto de referencia del dibujo, `nice_step` del núcleo |
| `ogr_gui/canvas/snap_engine.py`, `dialogs/snap_dialog.py`, `widgets/status_bar.py`, `widgets/number_box.py` | se borran |
| `ogr_gui/data_tips.py` y quien compara el modo | `DataTipMode` de `ogr_ui` |
| `ogr_gui/canvas/snap_shapes.py` | nuevo: las formas guardadas **y solo las cercanas al cursor**. Guardarlas no bastaba: el motor de `ogr_ui` costaba un 11–20 % más por movimiento. Desde la 0.1.659, con `ogr-gui` v0.2.14, lo cercano lo busca el motor y aquí solo se guardan |
| `ogr_gui/widgets/number_item.py` | `file_cell`, para un número no finito de un proyecto (no estaba previsto) |
| los 32 archivos que usan las casillas | importaciones; `ask_number`, `exact_text` y `read_number` viven en otros módulos |

### Paso 4

| Archivo | Qué cambia |
|---|---|
| `ogr_gui/contours.py` | pasa a llamarse `contour_fields.py`, para no tener el nombre de su gemela. Quedan los campos de Slip2D, que pasan a dar `ContourField`. Ya comprobado: los arranques del factor, el Ky, el Newmark y el agua salen iguales a los de hoy, ajuste a ajuste |
| `ogr_gui/interpret_window.py`, `field_contours.py` | usan esos campos y su `fit_percentile` |
| `ogr_gui/dialogs/contour_options_dialog.py` | se borra (`disabled_reasons.py` se borró en el paso 2) |
| `ogr_gui/dialogs/legend_options_dialog.py` | con los intervalos dados por su tamaño, su número se ve y no se ofrece cambiarlo (no estaba previsto) |

El campo de usuario se llama como su expresión, y el diálogo pasa los nombres por `tr()`: un test comprueba que una expresión que coincida
con una clave del diccionario no salga traducida.

## Petición a OGR-GUI

Con la evidencia de cada punto y en este orden:

1. Un botón de rango que se pueda deshabilitar con su motivo (P2).
2. La leyenda sobre una esquina de la vista: `stick_to`, `leave_view`, `set_background`, `paper_image` y `CORNERS`.
3. El `mark` de `show_xy_chart`, y `show_value_chart`.
4. Las comillas «nombre» en cuatro mensajes del núcleo (P3). No bloquea nada.

## Decisiones de diseño

- **Importaciones reescritas y copias borradas, salvo en `i18n`.** Un módulo puente en `ogr_gui` para cada pieza evitaría tocar archivos, pero deja dos
  nombres para lo mismo, y un test que cambie una variable del puente no cambia nada. En `i18n` sí se queda el módulo, porque ahí vive el
  español de Slip2D y lo importan 70 archivos del programa y 186 de tests.
- **`themes`, `icons` y `button_floor`, en la misma versión.** Poner un tema instala el suelo de los botones y vacía la caché de iconos:
  separados, actuarían sobre la copia que nadie usa.
- **`install_style` en el arranque, no en la ventana.** Así lo decidió la propietaria para la suite, y los tests que abren una ventana
  siguen con el estilo de siempre. El precio es que no lo ven: se comprueba con capturas y con un test que lo pone y lo quita.
- **`install_progress` en la ventana, no en el arranque.** Sin él, *Cancelar* solo se mira entre pasos contados, y los tests de cancelación
  construyen la ventana sin pasar por el arranque.
- **Formas de enganche guardadas.** Se rehacen cuando cambia el modelo, no en cada movimiento del ratón. Riesgo: engancharse a donde estaba
  un vértice. Lo cubre un test que mueve, deshace y comprueba.
- **En `main`, sin rama**, como el resto del trabajo.

## Riesgos

| Riesgo | Cómo se ve |
|---|---|
| Dos idiomas o dos temas a la vez | el test de que `tr` es el mismo objeto, y el que busca copias en `ogr_gui` |
| Un test que lee el código de una pieza deja de encontrarla y pasa en vacío | cada censo afirma que encuentra algo, como en la spec 010 |
| Un test se retira y con él una regla de Slip2D | se compara uno a uno con el de OGR-GUI; ante la duda, se queda y apunta a `ogr_ui` |
| El ejecutable congelado no lleva `ogr_ui` | se congela en local en el paso 1 y se pasa `--self-test`. Los instaladores de los tres sistemas solo se comprueban con una corrida de `release.yml`: se lanza a mano si la propietaria lo pide |
| La CI no puede instalar la dependencia | se ve en el primer push. El repositorio es público |
| Un diálogo crece y no cabe | `test_dialogs_fit_v1315`, en español y en los dos temas |

## Validación

No hay cálculo nuevo. Enganche: la batería de posiciones, apuntada antes del cambio. Puntos polares: la trigonometría. Contornos y
leyenda: imágenes iguales píxel a píxel a las de la versión anterior.
