# OGR Slip2D v0.1.571

**GLE tiene la función entre dovelas definida por puntos, y una función que no conoce ya no se
sustituye en silencio por la semiseno (D481).** El id nuevo es `points`. Sus puntos (x, f) los guarda
el proyecto en `MethodsSettings.interslice_points`, que llega con OGR-Core 0.2.29, pedido para esto.
x va de 0 en el extremo izquierdo de la superficie a 1 en el derecho, sea cual sea la dirección de
rotura: es el convenio de las cuatro funciones con nombre. Entre los puntos, f se interpola
linealmente. Se elige en el API y en Ajustes del proyecto → Métodos, con una tabla de puntos.

## 0. Lo que se encontró

- **La sustitución callada era de v0.1.74 y un test la exigía.** `interslice_function` devolvía la
  semiseno con cualquier nombre que no estuviera en la lista, y
  `test_project_settings_wiring_v174::test_an_unknown_name_falls_back_to_the_half_sine` lo fijaba. El
  problema 25 del manual de verificación de la referencia usa una función dada por puntos (f = 1, 1,
  0, 0 en x = 0, 0,3, 0,6, 1). Su GLE salía +7,2 % en la reevaluación de 0.1.547 y +5,85 % con
  0.1.570, sin que el proyecto ni el resultado dijeran por qué. El test pasa a exigir el error, con la
  razón en su docstring.
- **El API ya rechazaba un nombre desconocido; el motor no.** `ogr_api.settings_schema` se lo
  impedía a un agente desde v0.1.194. Un `.ogr` escrito a mano, un guion de `python_exec` o el
  conversor del banco llegaban al motor sin pasar por esa puerta.
- **El GLE del 25 con su función por puntos cuadra con la referencia** sobre su superficie crítica:

  | 25, GLE | Semiseno (hasta 0.1.570) | **Por puntos** | Referencia |
  |---|---|---|---|
  | Modelo convertido del original | 1,0677 (+5,85 %) | **1,0087 (−0,00 %)** | 1,0087 |
  | Modelo del test, publicado | 1,0677 | **1,00859 (−0,04 %)** | 1,009 |

  También se probó la función constante: 1,0514, que es el Spencer de OGR en esa misma superficie
  (+4,23 % frente al GLE de la referencia).
- **No se inventa forma para una tabla vacía.** Al elegir «Definida por puntos» sin puntos
  guardados, la tabla empieza vacía y la línea de debajo dice que no hay puntos. Una forma por
  defecto habría sido un dato sin fuente.
- **D489 queda medida, sin código** (banco, `_auditoria/P11c/d489_lambda_105.py`). El Spencer del
  105 sale +1,55 % porque el de la referencia, en la superficie de su mínimo global, se para en λ =
  0,186 sin igualar las F de fuerzas y de momentos (1,0821 frente a 1,0869), e informa la de fuerzas.
  En esos mismos λ, OGR da las dos F de la referencia a ≤ 0,04 % en dos de los tres puntos; en el
  tercero, la de momentos se separa 0,37 %, sin medir aún por qué. La cuenta está en la ficha D489.

## 1. Qué cambia

- **`ogr_slip2d/methods/gle.py`:**
  - `POINTS`, `INTERSLICE_IDS` (las cuatro formas con nombre y `points`) y `points_function`;
  - `interslice_points_problem` y `POINTS_PROBLEMS`, con seis motivos: no hay puntos, no son
    pares, menos de dos, no finitos, x no creciente, x no va de 0 a 1;
  - `interslice_function(name, points)` lanza `UnknownInterslice` o `InterslicePointsError`, en vez
    de devolver la semiseno.
- **`ogr_slip2d/analysis_runner.py`:**
  - `gle_setting_problem`;
  - `run_analysis` y `evaluate_surfaces` dejan GLE fuera con su nota y siguen con los demás
    métodos, como con Sarma desde v0.1.464;
  - `build_method` le pasa los puntos.
- **`ogr_slip2d/method_note_messages.py`:** `method.gle_unknown_function` y
  `method.gle_bad_points`, con el motivo como código anidado (`method.gle_points_*`); con su
  español.
- **`ogr_api`:**
  - `methods.interslice_function` acepta `points`, y el catálogo `interslice_functions` lo lista;
  - una regla cruzada rechaza el lote entero si sus puntos no definen una función. Solo cuando el
    lote toca la función o los puntos: un valor guardado lo rechaza el cálculo, no una edición ajena.
- **`ogr_gui/dialogs/project_settings_dialog.py`**, página Métodos:
  - la opción «Definida por puntos» y una tabla x / Valor f(x), con «Añadir punto» y «Quitar
    punto»;
  - una línea que dice en vivo si los puntos definen la función y, si no, por qué;
  - todo en gris con su porqué mientras GLE no esté marcado o la función sea otra;
  - una celda que no es número se guarda como texto, para que el cálculo la nombre, y no se pierde
    en silencio; la coma vale como separador decimal;
  - cambiar a otra forma conserva los puntos guardados.
- **`pyproject.toml`:** OGR-Core v0.2.29.
- **Banco:** el conversor de archivos de la referencia traslada su función por puntos cuando el núcleo
  tiene el campo. El 25 deja de llevar ese pendiente: el validador de originales da GLE 1,0087 →
  1,0087 y su peor diferencia es +0,03 % (Spencer).

## 2. Pruebas

- **`tests/test_gle_points_function_v1571.py`** (nuevo, 19 casos, unos 4 s):
  - el 25 a ±1 % del 1,009 publicado, y la semiseno a más de un 3 % (regla 7);
  - la interpolación y la identidad «dos puntos a la misma altura = función constante»;
  - los seis motivos;
  - las dos puertas del cálculo dejan GLE fuera con su nota;
  - ida y vuelta por archivo con el mismo factor;
  - el API, que acepta y rechaza el lote;
  - la ventana, y lo que escribe su tabla mueve el número.
- **Mutante:** con la sustitución callada de 0.1.570 puesta en `interslice_function`, caen 6 casos,
  entre ellos el del valor publicado (da 1,0677).
- **Vecinos** (notas de método, ajustes del proyecto, valores desconocidos, API de ajustes, i18n,
  ajuste de diálogos a pantalla, casos publicados y de validación): en verde.
- **Suite entera con `--jobs 4`:** 8068 casos, Failed 0, Skipped 2, sin fugas ni tramos muertos; la última serie en verde, hace 53 commits.
