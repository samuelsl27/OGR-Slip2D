# OGR Slip2D v0.1.541

**Fija OGR-Core v0.2.19, el lado del núcleo de D137.** Ningún número cambia, ni en el programa ni en el núcleo. El
comentario de `AdvancedSettings.parallel_search` y `parallel_cpu_percent` dice ahora lo mismo que el diálogo desde
0.1.540: el reparto en procesos es solo de la búsqueda en rejilla, y en Slip2D las otras siete búsquedas usan un
proceso.

## 0. Lo que se encontró

- **El pedido** salió de Slip2D 0.1.540 (`referencias/_traspaso_ogr-core_0.1.540/`). OGR-Core lo hizo en el PR 71
  (`222ec0c`, solo el comentario de los dos campos y la fila de `docs/consumidores.md`), y lo etiquetó en v0.2.19
  (`769bf8c`, PR 72).
- **Antes de la etiqueta**, la suite entera de Slip2D en `e1a03d9` corrió contra el núcleo sin etiquetar (`222ec0c`,
  0.2.19.dev0) con `--jobs 4 --dev-core`: 7866 casos, 7864 pasan, **0 fallos**, 2 saltados, sin fugas. Esa corrida
  no vale para publicar. Solo autorizaba la etiqueta.
- **Entre `222ec0c` y v0.2.19** solo cambian el número de versión (`pyproject.toml`, `ogr_core/__init__.py`), el
  changelog del núcleo y la fila del pedido en `docs/consumidores.md`, que se quita porque está hecho. Ningún
  archivo de código.

## 1. Qué cambia

- `pyproject.toml`: `ogr-core @ …@v0.2.18` → `@v0.2.19`, con su renglón en la historia de la fijación.
- `AGENTS.md`: la fijación en «Stack» y el ejemplo de la línea del runner (`shared: ogr_core 0.2.19 …`).
- El `.venv`, con la etiqueta instalada sin dependencias (`pip install --no-deps --force-reinstall`), como pide
  AGENTS.md: `ogr_core 0.2.19` desde `site-packages`.
- Versión en los siete sitios.

## 2. La suite

- Entera con `--jobs 4` contra la etiqueta instalada (`shared: ogr_core 0.2.19 … (installed, no git tree)`):
  7866 casos, 7864 pasan, **0 fallos**, 2 saltados, sin fugas ni tramos muertos. README sin cambios (7864): no hay
  tests nuevos. La serie no tocaba: la última en verde fue hace dos commits (`6316ce1`).
- El runner sigue señalando `test_optimize_weak_layer_v1528.py` (122,7 s) fuera de `tests/_slow.txt`. Ya lo
  hacía antes de esta versión, y aquí no se reescribe la lista.

## 3. Lo que queda

- `referencias/_traspaso_ogr-core_0.1.540/` está cumplido: se borra con el OK de la propietaria.
- La prueba a mano del diálogo de D137 sigue en `PRUEBAS_A_MANO.md`.

## 4. D471 cerrada en el banco, sin versión (2026-12-05)

Tanda P0 (D471, D475, D476, D242, D375). Antes de tocar nada se re-midió cada ficha con 0.1.541: las cinco
se reproducen como dicen sus prompts.

**D471, el verificador de la raíz no podía medir 38 cierres desde la spec 010.** 34 leían el núcleo dentro del
repositorio (`REPO_OGR / "ogr_core"`, `REPO_OGR / "ogr_fem2d"`) o importaban `ogr_fem2d`. Los otros 4 medían algo que
el programa cambió después.

- **Un ayudante para los dos verificadores**: `_tools/fuente_motor.py` de la raíz. El 02 lo carga por ruta, porque
  las dos carpetas tienen un `verificar_cierres.py`.
  - La fuente de un módulo se lee del módulo importado (`__file__`), así que se mide el núcleo que usa el motor.
  - Un módulo de `ogr_fem2d` se pide por su nombre viejo y se sirve el nuevo (la tabla del CHANGELOG_v0.2.0 de
    OGR-Core), o el viejo en un árbol anterior.
  - Un test que se fue a OGR-Core se lee allí, en la etiqueta que fija `pyproject.toml` (decisión de la
    propietaria). En `_tests`/`_tests_con` es opcional (`nucleo=True`) y solo lo piden las 12 comprobaciones de
    filtración cuyo test se mudó.
  - 51 lecturas e importaciones migradas en la raíz. Ninguna comprobación cambia lo que mide.
- **Grupo C, medido antes de tocarlo** (ninguno es un defecto del programa):
  - **D384**: el doble del pool no aceptaba `mp_context`, que `stoppable_pool` pasa desde 0.1.472 (9bb488e). Aquel
    commit arregló los dobles de los tests y no este.
  - **D406**: el caso «sin registro» vaciaba la lista a mano y dejaba `record_id` colgando. Desde 0.1.497 (D440,
    88c7faf) ese caso tiene su propia nota, `newmark_record_missing`. Ahora pasa por `set_seismic_records`, como el
    test de 0.1.451 en ese mismo commit.
  - **D374**: `critical` y `top_n` preguntan a `rank_key` desde 0.1.499 (D437). Se acepta si, en vivo, `rank_key`
    es `criticality_key` fuera de Newmark.
  - **D433**: D467 se cerró en P10. Ahora vale abierta o en el índice de cerrados, como ya hacía `d366` con D367.
- **D370**: el runner es `ogr_core.testing.runner` desde 0.1.473. Se mide la misma decisión en sus dos mitades:
  `tests/_runner.py` pasa `_release_windows` como gancho `after_run` y termina con `sys.exit`, y `cli` del núcleo
  llama al gancho sin `os._exit`.
- **Hallazgos que el prompt no traía:**
  - **Los 21 `construir_modelo.py` del manual 05, `_tools/ejecutar_filtracion.py` y `ab_arbol.py` de
    `_auditoria/P6_0356` importaban `ogr_fem2d`.** El manual 05 no se podía regenerar desde 0.1.473, y `d356` y
    `d367` no corrían. Por decisión de la propietaria se arreglan aquí, con el nombre nuevo y el viejo de respaldo.
    Comprobado: los 21 construyen, mallan y dan sus condiciones, y el 001 resuelto con `ejecutar_filtracion` da al
    bit el archivado (x_a 4,102244384441369, de 0.1.284). El 05 no se re-corre.
  - **`d337` pasaba en falso desde 0.1.473**: recorría `REPO_OGR / "ogr_core"`, que no existe, y contaba 0
    importaciones sin leer un archivo. Medido sobre el núcleo importado, encuentra `ogr_core/testing/runner.py:171
    importlib.util`. Es la única excepción del propio test de capas de OGR-Core (`test_core_layering_v10.py`,
    `ALLOWED`, con su razón), y se acepta igual, contada una vez. Además ahora se exige haber leído `__init__.py`.
  - **La discriminación destapó dos errores propios**, arreglados antes de archivarla:
    - `hay_fem()` preguntaba por `ogr_core.fem`, pero ese paquete ya existía antes de la spec 010 con los datos de la
      malla. Ahora pregunta por `ogr_core.fem.seepage`;
    - `d370` no comprobaba que existiera el runner del núcleo.
  - El filtro de `discriminar_vc.py` («OGR-Slip2D» en la ruta) quitaba también el site-packages del `.venv`, que
    vive dentro del repositorio. La copia nueva quita solo el repositorio.
- **`d471()`**, CUBIERTO POR CODIGO. Exige tres cosas:
  - las 38 cierran en vivo;
  - las dos verificaciones (`fuente_motor.lecturas_del_nucleo`, por AST) dan 0 lecturas del núcleo dentro del
    repositorio fuera de un respaldo;
  - la discriminación archivada (`_auditoria/P0_D471/discriminacion.json`): 11 muestras en 9 árboles (0.1.281,
    0.1.285, 0.1.346, 0.1.357, 0.1.398, 0.1.421, 0.1.450, 0.1.484 y 0.1.504). Todas dan SIGUE ABIERTO con el árbol
    de antes de su cierre y cierran con el de hoy.
