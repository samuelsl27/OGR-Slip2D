# OGR Slip2D v0.1.538

**D235: un modelo de resistencia que da NaN o −∞ en una base deja la superficie inválida, con su razón, en los diez
métodos.** Hasta aquí se leía como roca rígida y Bishop publicaba 2,787·10¹⁰ por válido. Con OGR Core v0.2.18,
que trae también D205, D182 y D183. Ningún número del banco se mueve.

## 0. Lo que se encontró

- **El censo antes de cambiar** (`_tools/censo_tau_no_finito_d235.py` en la raíz del banco, solo mide; terminado
  el 2026-12-04 con 0.1.537): 230 modelos de 02–07, 3 794 587 375 lecturas de τ, **ningún NaN ni −∞**. Las 56 799
  +∞ son todas de «Firm soil» del 060 (`infinite_strength`, a propósito). Por eso el cambio no mueve el banco.
- **Trampa del censo:** con `spill_slices=False` cada trabajador guardaba en RAM todas las dovelas evaluadas, y 12
  trabajadores llegaron a 31 GB con 7 libres. Así se colgó la primera vez. Con el volcado a disco por defecto (D383)
  y 8 trabajadores, ~1 GB cada uno.
- **Dónde capturar.** Siete de los diez métodos ya pasan por un envoltorio común, `self_consistent_envelope`
  (D84). No vale un segundo decorador encima: `Spencer.compute_fos.__wrapped__` y el de GLE tienen que seguir
  siendo el cuerpo desnudo, porque el reintento de `refine_unclosed_lambda` lo llama sin el bucle de la envolvente
  (D254). Por eso la captura va **dentro** de ese envoltorio, y el Ordinario y Sarma, que no lo llevan, se decoran
  con `readable_strength`. Las dos rutas usan el mismo resultado, `LEMMethod._unreadable_strength_result`.
- **Sarma con las caras de los materiales no llega a leer la base**: rechaza antes la superficie porque la cara
  cruza un material que no es de Mohr-Coulomb (`sarma_refused`). Es una razón cierta y se deja; el test lo resuelve
  con las caras con su c y φ dados.
- **Lo que dijo OGR-Core y no era así:** `REGISTRY.get` de un modelo sin registrar no da `None`, lanza `KeyError`.
  La guarda de `core_messages._show` lo captura.

## 1. Qué cambia

- `ogr_slip2d/methods/base.py`:
  - la razón nueva `REASON_UNREADABLE_STRENGTH = "unreadable_strength"`, en `ALL_REASONS`;
  - el decorador `readable_strength`;
  - la captura dentro de `self_consistent_envelope`, con su cuerpo movido a `_solve_at_own_stress` sin cambiar nada;
  - `LEMMethod._unreadable_strength_result`, que nombra el material, su modelo, la σ′n, lo que dio el modelo y las
    dovelas cuya base está en ese material, numeradas desde 1 como en Interpretar. El error no dice qué base se
    leía; todas las del material son lo que el usuario puede corregir.
- `ogr_slip2d/methods/ordinary.py` y `ogr_slip2d/methods/sarma.py`: `compute_fos` con `@readable_strength`.
- `ogr_slip2d/messages.py`: el código `lem.unreadable_strength`.
- `ogr_slip2d/interpretation.py`: `error_code` da −101 y no −111: no había nada que converger.
- `ogr_gui/core_messages.py`: la tabla `STRENGTH_MESSAGES` del núcleo, y el tipo `strength_model` muestra el
  identificador de un modelo sin registrar en vez de reventar.
- `ogr_gui/i18n/__init__.py`: el castellano de los dos mensajes.
- `docs/audits/enum_coercion_census_v1192.md`: la columna que faltaba (D183), medida por OGR-Core con v0.2.17, y
  su cierre en el §6.

## 2. Tests

- `tests/test_unreadable_strength_v1538.py` (11 casos), con la lente de la ficha:
  - NaN deja inválida la superficie con la razón y el código nuevos en los diez métodos;
  - −∞ hace lo mismo;
  - el mensaje nombra la lente, el modelo y las dovelas 7 de la ficha;
  - la puerta de la búsqueda lo devuelve y la exportación da −101;
  - el castellano sale bien;
  - lo que no se mueve: `infinite_strength` en Bishop 2,787·10¹⁰ y Mohr-Coulomb 1,5511.
  - Contra 0.1.537 y el núcleo de v0.2.17 fallan 7; los 4 de lo que no se mueve pasan en los dos.
- `tests/test_report_slice_rows_v1538.py` (4 casos, D205): la tabla de dovelas del PDF coincide celda a celda con
  `slice_rows` en un talud con una lente de curva de potencia. Contra v0.2.17 fallan 2: la lente sale «0»/«0» y φ
  redondeado.

## 3. La fijación y la suite

- **La fijación sube a v0.2.18 en su propio commit** (83988e3), antes de esta versión. La etiqueta de OGR-Core
  (61b840b) solo cambia el número de versión y el changelog frente a `ffa96f0`, contra el que esta parte de D235 se
  probó con `--dev-core` (7856 casos, 0 fallos). La suite de ese commit, sin esta versión: 7843, 0 fallos (corrida en
  un árbol de trabajo aparte; el tercer saltado es el test que busca el banco junto al repositorio).
- **Suite entera con `--jobs 4`**, con el núcleo instalado desde la etiqueta: 7858, 7856 pasan, 0 fallos, 2 saltados,
  sin fugas ni tramos muertos. README 7856.
- **Prueba a mano pendiente** (D205): generar el PDF del 44 y del 1 y mirar la fila 13 de la tabla de dovelas.

## 4. Lo que queda

- **La CI de Linux sale roja desde el 2026-12-03 en `test_gc_guard_v1302.py::test_without_it_the_worker_destroys_it`**
  (el control, sin la guarda). No es del núcleo: falla igual con v0.2.17 en la CI de OGR-Core, y en la de Slip2D desde
  `8216709`. La última CI verde instaló PySide6 6.12.0; las rojas, 6.12.1, y aquí hay 6.12.0. Sin arreglar en esta
  versión (regla 6).

## 5. Cierre en el banco

- **Censo de D235 con 0.1.538** (`_tools/censo_tau_no_finito_d235.py` de la raíz, 8 trabajadores, 8141 s): 230
  modelos, 3,81·10⁹ lecturas de τ, 0 NaN, 0 −∞, 56 799 +∞, todas de «Firm soil» (`infinite_strength`, 060), y 0
  modelos con error. Ningún crítico cambia frente al censo de 0.1.537. Cinco modelos (040, 041, 044, 045 y 061) dan
  exactamente el doble de lecturas, y no es un cambio de cálculo: v0.2.18 pasa también la tangente analítica por
  `math.isfinite` (D235: una tangente NaN o infinita se aparta para la secante), y el espía cuenta toda llamada a
  `isfinite`. Al control del censo se le enseñó que el NaN de prueba lanza con el núcleo nuevo.
- `d182()`, `d183()`, `d205()` y `d235()` en el `verificar_cierres.py` del 02 dan **CUBIERTO POR TEST** con 0.1.538.
  Cada una mide en vivo y pide los tests de Slip2D y los de OGR-Core en la etiqueta fijada. Contra el árbol de 0.1.537
  y v0.2.17, las cuatro dan **NO SE SOSTIENE**, así que discriminan.
- Instantánea `Evaluaciones/0.1.538` del 02. Las cuatro fichas salen de `ERRORES_Y_DISCREPANCIAS.md` con su renglón en
  el índice, se podan de `PAQUETES` (P1 queda vacío) y se tachan en la cadena de P1.
- Prompts regenerados: 14, con las 4 FALTA anteriores (D469, D470, D473, D474).
- `auditoria_invariantes.py` con 0 ERROR en la raíz y en el 02; instantánea `--forzar`.
- Pruebas a mano apuntadas en `PRUEBAS_A_MANO.md`. D205: el PDF del 44 y del 1. D235: un material NaN por
  `python_exec`, con Calcular e Interpretar.
