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

## 5. D475 cerrada en el banco, sin versión (2026-12-05)

**D475, el verificador del 02 no podía medir 32 cierres.** Grupo A (15): leían el núcleo dentro del repositorio.
Grupo B (13): rechazaban censos buenos medidos en la ruta anterior del repositorio. Grupo C (4): medían algo que el
programa cambió después.

- **Grupo A**, con el ayudante de D471 (sin escribir otro):
  - 10 lecturas en una línea y 5 partidas en dos pasan por `FM.fuente`.
  - Los cuatro recorridos de paquetes (`d126` y `d101`–`d103`) recorren el núcleo importado
    (`_carpeta_paquete`). Con `REPO_MOTOR / "ogr_core"`, `d101`–`d103` no veían ningún archivo y pasaban sin mirar
    nada. `ogr_fem2d` es `ogr_core/fem` y entra con el núcleo.
  - **D126** afirma lo mismo que siempre: el código que usa el programa no nombra al producto. Ahora lo mide en el
    núcleo importado.
- **Grupo B**: `_mismo_arbol` acepta la ruta anterior del repositorio.
  - La ruta está escrita en `ruta_motor.UBICACIONES_ANTERIORES`, con su fecha y su porqué. Va ahí y no en el
    verificador porque D187 exige que solo `ruta_motor.py` escriba la ruta del motor, y `d187` lo vio.
  - Solo cuenta frente al repositorio vivo, el que deduce `ruta_motor` (no `REPO_MOTOR`, que una discriminación
    redirige).
  - Comprobado con un worktree real (`worktree_d475.json`): rechazado.
- **Grupo C:**
  - **D251**: al día con D260 (0.1.528). La base poligonal de una capa débil se recorre (`walk_start`), y la pregunta
    responde None. Las dos eras nombran lo que es la superficie.
  - **D261**: la sonda llamaba a `run_configured_optimization`, que rechaza la tolerancia 0 desde 0.1.531. Ahora
    llama al paseo como lo llama esa puerta, sin su comprobación: con 0.1.541 termina con 0 iteraciones, y con
    0.1.526 lo mata el plazo.
  - **D69**: investigado y resuelto aquí, por decisión de la propietaria. Lo cuenta el apartado siguiente.
  - **D187** caía en cascada.
- **D69, el Bishop del 092 sin conexión en el borde**:
  - Desde la re-corrida de 0.1.515 (D450, el agua libre contra la cara del muro empuja a la masa), Bishop pasó de
    0,647391 (centro en y = 20,47) a 0,964846. El centro quedó en el suelo de la rejilla (y = 15, la coronación por
    decisión de D74), como el de `modelo.ogr` (0,967107), que ya estaba declarado.
  - Medido con 0.1.541 (`_auditoria/P0_D475/d69_092_borde.json`): bajando el suelo tres filas el mínimo sigue
    bajando en los dos modelos (0,955752 en y = 13,18, −0,94 %). Es un mínimo de BORDE, el caso de D74.
  - Sobre el círculo publicado Bishop da 1,006893 (sin conexión) y 1,041729 (modelo), frente a 1,037. El salto de
    D450 acerca Bishop al publicado: antes estaba un 32 % por debajo.
  - `minimo_en_el_borde` se re-deriva con la regla de su productor (`medir_d74._bordes`) y se escribe solo esa
    clave y una nota (`d69_092_declarar_borde.py`). No se llama a `medir_d74.declarar`, que reescribiría la
    decisión de D74 con la versión instalada.
- **Hallazgos que el prompt no traía:**
  - `_version_nucleo`, que nadie llamaba y leía `__version__`, tumbaba `d175`. Se quita.
  - La guarda de D187 sobre la ruta escrita, ya dicha arriba.
- **`d475()`**, CUBIERTO POR CODIGO. Exige:
  - las 32 cierran en vivo;
  - 0 lecturas del núcleo en el repositorio fuera de un respaldo;
  - `_mismo_arbol` acepta la ruta anterior, y rechaza otra carpeta y la ruta anterior frente a otra carpeta; el
    worktree archivado salió rechazado;
  - la discriminación archivada: 13 muestras de los tres grupos (árboles 0.1.159, 0.1.209, 0.1.251 y 0.1.526, más
    el `referencia.json` del 092 de antes para D69).

## 6. D476 cerrada en el banco, sin versión (2026-12-05)

**D476, llamadas a `evaluate_circle` del 02 que no miraban `is_valid`.** Leídas a mano las 21. El prompt contaba 3
fuera de `COMPROBACIONES`, pero `_orientaciones` la llama `d17` (D17), que decide con sus factores. Quedan:

- **11 de la clase A** (d06, d13, d36 ×2, d38, d208, d222, d223 ×2 y las dos de `_orientaciones`). Pasan por
  `_evaluado_valido`, junto a `_circ`:
  - `None` sigue siendo `None`;
  - un resultado inválido levanta `_SinFactorValido` (una `BaseException`, para que no la trague un
    `except Exception`), y `_sin_criterio_si_invalido` la dice SIN CRITERIO con el motivo del motor;
  - `_circ_valido` de d119 no servía: es local y no guarda nada.
- **5 de la clase B** (d92, d89, d88, d85, d248). La medida va en su docstring y su marca.
  - Medido (`_auditoria/P0_D476/clase_b_run_global_minimum.json`): con Spencer sin horquilla sobre el círculo
    publicado del 85 activo, `run_global_minimum` no publica el método, porque sus muestras fallan en la misma
    superficie y la corrida lo dice.
  - **Para la propietaria (regla 6):** `run_global_minimum` copia `det.fos` a `deterministic_fos` sin mirar
    `is_valid` (`ogr_slip2d/probabilistic.py`). Si las muestras sí dieran factor, publicaría el número inválido
    como determinista. Es del motor; no se toca aquí.
- **4 de la clase C** (`_codigos_ej1_p4`, la segunda de d89, d251 y d253), con su `# D476:`.
- **1 fuera** (la `d16` de agosto), sin tocar.

`d476()`, SE SOSTIENE, exige tres cosas:
- el recuento: 0 sueltas en 400 funciones alcanzables desde `COMPROBACIONES`, frente a 20 antes (las 18 de la ficha
  y las 2 de `_orientaciones`);
- el mutante (`converged=False`): las 8 de la clase A, con D17, salen SIN CRITERIO;
- la clase B escrita.

La sonda de la ficha, antes y después: las mismas 277 llamadas (284 con D17), 0 inválidas y los mismos veredictos
archivados.

## 7. D242 cerrada en el banco, sin versión (2026-12-05)

**D242, el foco del caso 2 del 79 y del 81 rechazaba la superficie publicada de su propio caso.** Re-medido con
0.1.541: `accepts False`, el arco dentro 0/1001 en los dos.

- **La ventana nueva.** Las figuras 79.3 y 81.3 no dibujan ventana, así que se elige una: la banda de la cara, de
  1 ft bajo el pie a 1 ft sobre la cara. Va en sus únicos productores (`_foco` del 79, `construir` de
  `lote_duncan_wright.py` para el 81). `accepts` la acepta, con 4 de los 72 puntos de muestra dentro.
- **Regeneración.** `modelo_2.ogr`, y también `modelo_2_path.ogr`, que hereda la ventana y el prompt no lo decía.
  Hallazgo:
  - el productor escribe también el `modelo_1.ogr`, y su forma cambiaba por claves nuevas por defecto
    (`design_standard`), así que los resultados del caso 1 caducaban;
  - el caso 1 no se mueve, así que se devolvieron sus dos `.ogr` de la instantánea 0.1.540, con su huella.
- **Los números**: los dos casos 2, re-corridos con 0.1.541:

  | | 79 | 81 |
  |---|---|---|
  | Spencer | 1,445560 | 1,157014 |
  | frente a lo archivado | −0,09 % (1,446878) | −0,09 % (1,158011) |
  | frente al talud infinito | +0,15 % (1,4434) | +0,20 % (1,1547) |
  | centro crítico | el mismo | el mismo |

  - Los no circulares salen idénticos al bit, porque la ventana no toca la búsqueda de camino.
  - El clasificador de D37: las dos filas de la ficha salen de C3.
  - Siguen en C3 las dos filas del 79 caso 2 frente al círculo del caso 1, que es un emparejamiento anterior del
    clasificador y no de D242.
- **Lo que la ventana nueva movió** (medido, sin tocar el motor):
  - **Janbu del 81 caso 2** pasa a (54,2; 34,0), el suelo de la rejilla, y D69 bajaba.
    - `medir_d69.py` lo da cosmético: con el suelo en −166 y en −366 sigue en 1,155387.
    - Se amplía como el caso 1, con la misma regla: y desde −6 y 22 intervalos, en el `REJILLA` del
      `construir_modelo.py` del 81 y en `rejilla_del_modelo`/`ampliacion` de su referencia.
    - Re-corrido: los mismos números y sin aviso.
  - **Las dos filas no circulares del caso 2 perdían su dispersión de D138**, porque la re-corrida reescribe el
    archivo entero. Se re-midió solo esa con `dispersion_semilla.py` (tres semillas) y se archivó.
- **`d242()`** en el VC del 02, SE SOSTIENE. `accepts` da True en los dos `modelo_2.ogr`, y cada
  `modelo_2_path.ogr` lleva la misma ventana. Contra los `.ogr` de antes daba False en los dos.
- **De paso** (no lo causó D242): `d37` exigía que D138 siguiera abierta para reenviarle filas, y D138 se cerró el
  2026-12-04. Ahora vale abierta o en el índice, como `d366` y `d433`.

## 8. D375 cerrada en el banco, sin versión (2026-12-05)

**D375, un interruptor cambiado en el padre no llega a los trabajadores de un pool.** Por decisión de la
propietaria, la opción A: se impone en el banco y el programa no cambia.

- `_Contexto` de `elegibilidad_critica_d155.py` es el único sitio que conmuta interruptores por tabla. Con alguno
  cambiado, parchea `ogr_slip2d.search._worker_count` para que devuelva 1, hasta que sale.
  - Es la única puerta del reparto (0.1.540, D137).
  - Con 1 no se abre pool ni se toma prestado el de un `pool_scope`, así que tampoco hace falta negarse si hay uno
    abierto.
- **El riesgo era más ancho que el prompt**: `pool_scope` (0.1.396) reutiliza un pool abierto antes del cambio,
  también con `fork`, y Python 3.14 en Linux ya no usa `fork`.
- **Medido** (`_auditoria/P0_D375/sonda_d375.json`: talud de ejemplo, Lowe-Karafiath, 726 círculos,
  `THETA_AT_BOUNDARY` apagado):

  | caso | factor | pools |
  |---|---|---|
  | en serie | 1,097673 | 0 |
  | repartida con el interruptor a mano | 1,097155 (el valor por defecto) | 1 |
  | repartida con `_Contexto` | 1,097673, la huella de la serie | 0 |

  Una sonda desde la entrada estándar no lo ve: el pool se rompe (BrokenProcessPool) y cae a la serie. Por eso va
  en un archivo con guarda.
- **El censo** (`_auditoria/P0_D375/censo_d375.md`):
  - 552 tests, 28 herramientas de la raíz y 169 del 02. Conmutan 82, 3 y 18; conmutan y buscan 18, 2 y 5;
    funciones candidatas 3, 1 y 2.
  - En vivo, con un espía de `stoppable_pool`, ninguna conmuta y reparte a la vez:
    - de los 13 tests medidos, solo uno abre pool, y en un test que no conmuta;
    - `d467` y `d258` abren 0;
    - `estancamiento_d158` pone la serie en otra función.
- **`d375()`** en el VC de la raíz, CUBIERTO POR TEST. Corre la sonda en vivo: el defecto se reproduce a mano, y con
  `_Contexto` no hay pool y sale la serie. Exige además el censo escrito.

## 9. El cierre de la tanda P0

- **El VC de la raíz entero** (`_auditoria/P0_D471/vc_raiz_0541.log`):
  - 221 comprobaciones;
  - la única bajada fue D310, latente desde 0.1.539: el control de `test_gc_guard_v1302` se renombró a propósito en
    30ae481 (PySide6 6.12.1). `d310` acepta los dos nombres y se escribió aparte;
  - ninguno de los 38 de D471 sale como «NO SE ESCRIBE».
- **El del 02 entero.** En seco salieron cuatro bajadas:
  - D69, por el Janbu del 81 caso 2 en el borde (§7);
  - D37, por D138 cerrada (§7);
  - D79, por la comparativa sin regenerar;
  - D187, en cascada.

  Arregladas las tres y regenerada la comparativa, el seco salió **sin bajadas** y se escribió: 266 claves, 0
  bajadas. Es la nueva línea base del 02.
- **El ciclo de cierre:**
  - instantáneas 0.1.541 de la raíz y del 02;
  - `retirar_cerrados.py --escribir` de las cinco (5 secciones y 5 renglones del índice);
  - `PAQUETES` de P0 vacío y su cadena tachada;
  - prompts regenerados: 4, las 4 FALTA anteriores (D469, D470, D473 y D474), ninguna de la tanda;
  - `auditoria_invariantes.py` a **0 ERROR** en la raíz (en seco) y en el 02;
  - instantáneas `--forzar`.
- **P0 queda vacío.** El programa no cambia: ni una línea de `OGR-Slip2D` fuera de este changelog.
- **Para la propietaria** (regla 6, sin tocar):
  - `run_global_minimum` copia como `deterministic_fos` un determinista inválido sin mirarlo (§6);
  - el clasificador de D37 empareja el 79 caso 2 con el círculo del caso 1 (§7).

## 10. Nacen D477 y D478, y los seis abiertos tienen prompt largo (2026-12-05)

Por decisión de la propietaria, los dos hallazgos que la tanda P0b dejó sin tocar (regla 6) abren ficha en el
banco, sin versión, medidos con 0.1.541 y con su prompt largo:

- **D477** (P1, motor). `run_global_minimum`, `run_sensitivity` y `run_overall_slope` copian `det.fos` como
  determinista sin mirar `is_valid` (`ogr_slip2d/probabilistic.py:1676` y `:2068`, `ogr_slip2d/sensitivity.py:395`).
  - Medido: el talud de ejemplo, Bishop, con el determinista marcado `converged = False`, se publica igual
    (2,717554, 20 muestras), sin ninguna nota.
  - La puerta del programa pasa `SearchResult.critical`, que ya filtra los inválidos. El riesgo es de quien llama
    directamente: el banco, un script o `python_exec`.
- **D478** (P0, banco). El clasificador de D37 compara el mínimo del caso 2 del 79 con el círculo publicado del
  caso 1 (dos filas en C3, −3,30 % y −3,19 %), porque la superficie `spencer` del 79 no declara su modelo.

`PROMPTS_RESOLUCION.md` del banco tiene ahora sus seis prompts largos, con 0 FALTA. Los de D469, D470, D473 y D474
los redactaron agentes que volvieron a medir cada ficha con 0.1.541 (scripts y salidas en
`_auditoria/P10_D469/`, `P8_D470/`, `P2_D473/` y `P10_D474/`). Lo nuevo que encontraron:

- **D469.** El agua libre falsa se reproduce: 196,2 kN/m, y Spencer sale un +12,7 % del lado inseguro.
  - Apareció una esquina del 059 con agua que no existe.
  - Arreglarlo midiendo el agua sobre el terreno real mueve el 059 en −1e-4, por encima de la tolerancia de 1e-12 de
    `test_lambda_closure_v1180`. Es una decisión para la propietaria.
- **D470.** El censo amplio da 28 combos y no 16, más otra forma con el mismo efecto.
  - Ocho cambian en silencio un valor guardado. Entre ellos la técnica de optimización, el método de búsqueda y el
    tratamiento de capas débiles, que están fuera de la lista de la ficha.
- **D473.** Ningún `.ogr` del banco baja de −1,5.
  - Simulando la salida (a), sí hay raíces de λ por debajo de −1,5 en búsquedas reales del banco, y son de la
    familia espuria de D143.
- **D474.** Se reproduce todo.
  - En el segundo círculo la cara cae en una dovela con un tope de 72,18°.
  - El prompt deja escritas las dos salidas, medidas sin tocar el motor.

Las citas de los seis pasan `comprobar_citas_prompts.py`, y las auditorías de la raíz y del 02 dan 0 ERROR. El
programa no cambia.


## 11. D478 cerrada en el banco, sin versión (2026-12-05)

La ficha pedía declarar `modelo_1.ogr` en la superficie `spencer` del 79 y del 81, porque el clasificador de D37
comparaba el mínimo del caso 2 con el círculo del caso 1. **Antes de tocarlo, la premisa no se sostuvo entera**
(regla 6), y la propietaria cambió la salida.

- **Lo medido.** Una superficie SIN `modelo` se evalúa sobre el `.ogr` de la corrida (`ejecutar_caso`). Su F y el
  mínimo de la búsqueda salen del mismo modelo, así que la desigualdad de D37 vale: el círculo de otro caso es una
  **sonda válida** de la búsqueda. Lo que no significa nada es `otro-modelo`, y el clasificador ya lo aparta.
  - Las dos C3 del 79 estaban bien clasificadas: la ventana del caso 2 aparta a propósito el círculo profundo (D242).
  - La C5 del 52 húmedo es un hallazgo real. El círculo seco de la fig. 52.4 da 1,192153 sobre el modelo húmedo y
    la búsqueda húmeda 1,195094 (−0,25 %, con el centro entre nodos a 0,76).
  - Declarar `modelo` haría que esas superficies se evaluaran sobre SU modelo en todos los archivos. Las sondas
    cruzadas se perderían, y la C5 del 52 saldría de D37 sin arreglarse.
- **El censo.** 27 carpetas con dos o más `.ogr` base y 45 superficies evaluables sin `modelo`. La ficha decía 18
  carpetas, pero su propio guion da 14, y faltaban las 13 con una sola superficie.
  - 22 superficies son de un caso, y 23 valen para todos los modelos de su carpeta.
  - Hay además 10 carpetas con un solo caso y sus variantes no circulares.
  - La regla: dos `.ogr` son el mismo caso si solo difieren en algo que el manual no publica.
- **Lo que cambia.** Solo herramientas del banco. Ningún `referencia.json` ni ningún resultado se toca.
  - `_tools/caso_de_superficie.py` (nuevo) lleva el censo con la figura o la tabla de cada decisión, y escribe
    `_auditoria/D478_censo.md`.
  - `clasificar_d37.py` lo importa. Marca cada fila de otro caso con `sonda_de_otro_caso` («círculo de
    modelo_1.ogr (fig. 79.2)») y no cambia su causa.
  - Sobre las 27 carpetas salen 22 filas, con las mismas causas y los mismos Δ % que antes en las 14 de la ficha.
    3 van etiquetadas: las dos C3 del 79 y la C5 del 52.
- **`d478()`** del 02, SE SOSTIENE, con el criterio reescrito.
  - En vivo sobre el 52, el 79 y el 81, una fila lleva la etiqueta si y solo si la regla del censo lo dice; las
    del 79 siguen C3 y la del 52 sigue C5.
  - El censo no deja fuera ninguna superficie ni le sobra ninguna.
  - Con el clasificador sin etiqueta da NO SE SOSTIENE.

Además, en `_auditoria/P1_D477/` de la raíz queda medido lo que D477 dejaba sin medir: `run_overall_slope` con un
determinista inválido también lo publica como «FS determinista» (2,717554) sin nota. Y para D473, el pedido a
OGR-Core está en `referencias/_traspaso_ogr_core_0.2.21/`. El programa no cambia.
