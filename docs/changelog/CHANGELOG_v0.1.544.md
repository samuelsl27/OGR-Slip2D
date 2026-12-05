# OGR Slip2D v0.1.544

**D470 (paquete P8).** Los diálogos que todavía elegían la opción de un combo con `max(0, findData(valor))`, o con
`if i >= 0`, conservan ahora un valor guardado que no conocen, igual que Ajustes del proyecto desde D462 (0.1.522).
Lo enseñan como «Valor desconocido: <valor>» y lo devuelven intacto si nadie lo toca. Con un valor conocido, ningún
combo cambia: mismas opciones, mismo orden, mismos datos. No se mueve ningún número del banco, porque solo cambia lo
que escriben los diálogos.

## 0. Lo que se encontró

- **La medida de la ficha se reproduce con 0.1.543.** El script es `_auditoria/P8_D470/medir_d470.py` del banco,
  y su salida está en `salida_0.1.543.txt` y `medida_0.1.543.json`. Censo: 16 líneas con la búsqueda de la ficha
  y 28 con la ancha. Al aceptar sin tocar nada, las ocho de clase A escribían otra cosa:
  - el método de la Discrete Function salía como `inverse_distance`;
  - el `mapping` de «Angle or Surface» salía como `ab`, aceptado, si se tocaba otro control del panel;
  - el retroanálisis corría Bishop Simplified;
  - `optimize_technique`, `search_method` y `weak_layer_handling` salían como `monte_carlo`, `grid` y `highest`;
  - la interpolación de la rejilla de presiones salía como `tps`.
- **Lo que la ficha dejó sin medir, medido.** `define_support_dialog.py:254`, los parámetros de texto de un tipo
  de soporte con lista de opciones, **es de clase A**. Un `anchorage` desconocido de un Geosynthetic y un
  `failure_mode` desconocido de un pilote salían como `none` y `shear`, tanto desde archivo como asignados. Entra
  en el arreglo.
- **Dos sitios pedían cuidado y salieron limpios.**
  - **El método de búsqueda.** Los datos del combo son miembros de `SearchMethod`, y `apply()` escribía
    `m.value`, que con un valor desconocido revienta. Ahora el valor sin miembro se guarda tal cual, el relleno lo
    conserva al cambiar entre circular y no circular, y `apply()` escribe `getattr(m, "value", m)`.
  - Los demás lectores del combo ya toleraban un texto: la página (`_panels.get`, se queda la de la rejilla), el
    área mínima (`min_area_fallback` usa `getattr`), los valores por defecto (ninguna rama lo reconoce) y
    `optimize_enabled_for`.
  - Un método **conocido** de la otra familia sigue cayendo en el primero de la familia: es una elección de
    familia, no un valor desconocido.
  - **El retroanálisis.** Su diálogo se construía dentro de `_back_analysis`. Ahora lo construye
    `_back_analysis_dialog()`, en el molde de `_materials_dialog()` (D287), para que un test lo alcance sin
    `exec()`. Es el mismo `QDialog`, con los mismos hijos y en el mismo orden, porque siete tests parchean
    `QDialog.exec` y leen `findChildren(QDoubleSpinBox)`. La cola, lo que se hace con una corrida terminada, pasó
    a `_back_analysis_finished()`. D292 no cambia: el diálogo no escribe el proyecto.

## 1. Qué cambia

**Con `select_stored_value`** (`ogr_gui/combo_values.py`, de D462; no hay ayudante nuevo ni texto nuevo):

- `material_properties_dialog.py`:
  - **el método de la Discrete Function.** `given` ya guardaba el valor crudo, así que `is_unchanged()` es cierto y
    la resistencia sin tocar se conserva (D217). Es el análisis el que la rechaza con su nota;
  - **el `combo()` de «Angle or Surface»** (definición, mapeo y selección). Si se toca otro control,
    `get_params()` devuelve el valor desconocido, y OK lo juzga y lo rechaza con su motivo en vez de aceptar `ab`.
    Medido: la casilla «más débil» cambiada lleva al rechazo («The mapping function is one of …»).
- `main_window.py`, **el retroanálisis.** OK lleva el método guardado a `run_configured_back_analysis`, que lo
  rechaza con su nota (`AnalysisNotConfigured`, enseñada con `_info`).
- `optimize_settings_dialog.py`, **la técnica de optimización.** «Restaurar valores por defecto» sigue con
  `max(i, 0)`, porque ahí el valor siempre es conocido.
- `grid_dialogs.py`: **el método de búsqueda** y **el tratamiento de capas débiles**.
- `water_pressure_grid_dialog.py`, **la interpolación de la rejilla.** Desde archivo no puede llegar un valor
  desconocido (el lector lo rechaza, D429); asignado, sí.
- `define_support_dialog.py`, **los parámetros de texto de un tipo de soporte.**

**Con una marca `# D470: <porqué>`** en la línea anterior, para que el criterio de cierre lo lea. Son las 22
líneas de la búsqueda ancha que quedan:

- **B** (lee el valor y no lo escribe, o lo escribe intacto):
  - `material_properties_dialog.py:511` y `:557` normalizan antes del combo, y la resistencia sin tocar se
    conserva;
  - `random_variables_dialog.py:328`: enseñar no guarda nada (D413).
- **A a propósito:** `material_properties_dialog.py:2103` y `:2120` escriben `None` para un id que ya no está,
  que es lo que el motor ya hace con él (medido en la ficha: el número no cambia).
- **Ya resuelta:** `material_properties_dialog.py:766`, que tiene su propia entrada.
- **C** (estado de la ventana o del programa):
  - `contour_options_dialog.py` (campo, modo y paleta);
  - `snap_dialog.py`;
  - `preferences_dialog.py` (idioma y tema);
  - `random_variables_dialog.py:263`.

  **Gemelas en `ogr_ui`:** `snap_dialog`, `contour_options_dialog` y `preferences_dialog` las tienen. Como son de
  clase C, a OGR-GUI no hace falta pedirle nada.
- **N** (el lector rechaza el valor antes de que llegue al combo):
  - `boundary_dialogs.py:448` y `:526`;
  - `dxf_import_dialog.py:229`;
  - `hydraulic_properties_dialog.py` (modelo y tipo de suelo);
  - `load_dialogs.py:148` y `:165`;
  - `random_variables_dialog.py:317`.

  Los dos de `load_dialogs.py` se leyeron y no se midieron.

**Sin marcar y sin medir:** los `if idx >= 0` de aplicación y orientación de soportes y cargas
(`define_support_dialog.py`, `modify_support_pattern_dialog.py`, `support_properties_dialog.py`), y también
`boundary_dialogs.py:699`, `assign_water_surface_dialog.py:87` y `dxf_import_dialog.py:208`. La búsqueda ancha no
los cuenta.

## 2. Hallazgos de paso (regla 6: se dicen, no se arreglan aquí)

- **El motor lee un `weak_layer_handling` desconocido como `highest`, sin nota.** `weak_layer_variants` solo
  pregunta por `auto_cases`, y ni `check_analysis_settings` ni las reglas del núcleo lo rechazan (leído). Es del tipo
  de D429.
- **Los parámetros de texto de soporte tampoco los rechaza el análisis.** `PARAMETER_CHOICES` (núcleo) solo lo
  consulta el API al escribir. Según el comentario del núcleo junto a esa tabla, un pilote con un `failure_mode`
  desconocido calcula como cortante (leído, no medido).
- **Un `.ogr` con un campo que este tipo de soporte no tiene no se abre.** Medido: `Project.from_dict` de un
  `SoilNail` con `pullout_mode` revienta con
  `TypeError: SoilNail.__init__() got an unexpected keyword argument`. Es del núcleo, no de esta ficha: un archivo
  de una versión posterior que añada un campo a un soporte no se podría leer.
- **El *docstring* de `_surface_combo`** (`material_properties_dialog.py`) dice que OK rechaza una junta cuya
  superficie ya no está. Con la resistencia sin tocar, OK la acepta y la conserva (medido en la ficha).

## 3. El test

`tests/test_dialog_unknown_values_v1544.py`, clase `TestOtherDialogsKeepUnknownValues`, 9 casos y unos 5 s el
archivo entero, con una sola `MainWindow` compartida. Para cada combo arreglado:

- enseña el valor desconocido como desconocido;
- al aceptar sin tocar nada, el valor queda intacto;
- con cada valor que el combo lista, los datos son exactamente los de antes.

Además:

- en «Angle or Surface», con otro control tocado, OK no acepta `ab`;
- el método de búsqueda desconocido sobrevive a ida y vuelta entre circular y no circular;
- el retroanálisis lleva el método guardado a la corrida, y su rechazo llega a `_info`.

**Control:** contra el árbol de 0.1.543 (`git stash`) **caen los 9** por comportamiento. El del retroanálisis pasa
primero por `w._back_analysis()`, que existe en las dos versiones, para no caer en el import.

## 4. La suite

- **Entera, con `--jobs 4`**, contra la etiqueta instalada (`shared: ogr_core 0.2.21 … (installed, no git tree)`):
  7896 casos, 7894 pasan, **0 fallos**, 2 saltados, sin fugas ni tramos muertos.
- README: 7885 → 7894.
- La última serie en verde fue hace 15 commits (`6316ce1`).
- **Antes de la entera**, por áreas: materiales, variables aleatorias, optimización, búsqueda, rejilla de presiones,
  retroanálisis, i18n, soportes, cargas, contornos, DXF, preferencias y los tests de la ventana que abren el
  retroanálisis. Fueron 1400 + 170 casos, todos en verde.

## 5. El banco

- `d470()` del `verificar_cierres.py` de la raíz tiene tres partes, todas ejecutadas:
  - la sonda en vivo, con `from_a_later_version` y sin `exec()`;
  - el censo de marcas;
  - el test.
- Contra el árbol de 0.1.543 da **SIGUE ABIERTO**, con los siete valores de la ficha (`inverse_distance`, `ab`
  aceptado, `bishop_simplified`, `monte_carlo`, `highest`, `grid`, `tps`) y 28 + 2 líneas sin marca.
- Con 0.1.544 da **CUBIERTO POR TEST**: los siete salen intactos, y las 22 líneas que quedan están marcadas.
  `d462()` sigue en CUBIERTO POR TEST.
- La sonda de la ficha, con 0.1.544: las seis filas de clase A del arreglo dejan el valor intacto, y el
  retroanálisis lleva el valor guardado. `:2103` y `:2120` siguen escribiendo `None` (a propósito), y las filas B,
  C y N no cambian.

## 6. El cierre en el banco (2026-12-05)

- `d470()` del `verificar_cierres.py` de la raíz da **CUBIERTO POR TEST** con la versión instalada, 0.1.544.
  `d462()` sigue igual.
- La sonda de la ficha con 0.1.544 está en `_auditoria/P8_D470/` (`salida_0.1.544.txt` y `medida_0.1.544.json`),
  junto a la de 0.1.543, la línea base.
- D470 queda retirada de `ERRORES_Y_DISCREPANCIAS.md`. Su historia está en `Evaluaciones/0.1.544/` de la raíz,
  con la instantánea rehecha con `--forzar` tras retirar.
- Podada de `PAQUETES` y tachada en la cadena: **P8 queda vacío**.
- `PROMPTS_RESOLUCION.md`: 2 prompts largos (D469 y D474), 0 FALTA.
- Las auditorías de la raíz y del 02 dan 0 ERROR.
- La prueba a mano de D470 está apuntada en `PRUEBAS_A_MANO.md`: un `.ogr` con siete valores desconocidos, que se
  abre, se acepta sin tocar nada y se guarda.
