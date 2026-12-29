# OGR Slip2D v0.1.539

**La CI de Linux vuelve a verde: el test de control de la guarda del recolector (D310) pedía un camino que PySide6
6.12.1 ya no toma.** No cambia el programa: solo el test. La guarda sigue haciendo falta, y con 6.12.1 más que antes.

## 0. Lo que se encontró

- **El síntoma.** La CI de Linux sale roja desde el 2026-12-03 (`8216709`, y también `cf47e0d`) en un solo test, el
  control sin guarda, `tests/test_gc_guard_v1302.py::test_without_it_the_worker_destroys_it`. Falla en la línea 173,
  `assert watcher.threads == []`, con Python 3.11, 3.12 y 3.13. Los otros tres tests de la guarda pasan en la misma
  corrida. Lo vio primero la CI de OGR-Core, que corre la suite de Slip2D contra su núcleo: falla igual con v0.2.17,
  así que no es del núcleo.
- **Lo único que cambió fue PySide6.** Entre la última CI verde (`14200a7`, 2026-11-29) y la roja no cambian
  `ogr_gui/gc_guard.py`, el test ni el runner. Lo que instaló cada trabajo:

  | Corrida | Py 3.11 | Py 3.12 | Py 3.13 |
  |---|---|---|---|
  | verde (2026-11-29) | 6.11.3 ✓ | 6.12.0 ✓ | 6.12.0 ✓ |
  | roja (2026-12-03) | 6.12.1 ✗ | 6.12.1 ✗ | 6.12.1 ✗ |

  En local hay 6.12.0 y pasa.
- **La causa, en el código de PySide.** PySide6 6.12.1 corrige PYSIDE-3473 («a bug causing the delete-in-main-thread
  attribute to have no effect for Python-derived classes», `changes-6.12.1`; commit `09c744d087`). `QWidget` lleva
  ese atributo en su sistema de tipos, y desde 6.12.1 `SbkObjectType_tp_new` lo pasa también a las subclases de
  Python. El `_CyclicDialog(QDialog)` del test es una de ellas.
  - **Hasta 6.12.0**, recolectado en un hilo trabajador, el diálogo se destruía en el propio trabajador. La ranura del
    observador quedaba encolada para el hilo principal, que es lo que pedía la línea 173.
  - **Desde 6.12.1**, shiboken no lo destruye allí. Encola el destructor con
    `Py_AddPendingCall(mainThreadDeletionHandler)` (`libshiboken/basewrapper.cpp`) y el hilo principal lo ejecuta en
    cuanto vuelve a correr Python. La ranura corre directa en `MainThread`, y `watcher.threads` ya no está vacía.
- **Ese camino nuevo es el del aborto de D310.** La pila nativa de 0.1.302 era `BindingManager::runDeletionInMainThread
  -> QObject::~QObject -> purecall -> abort`, el mismo destructor diferido. Con 6.12.1, sin la guarda, más objetos (todo
  widget derivado en Python, como los lienzos de matplotlib) van por ahí. La guarda retiene lo que el recolector
  encuentra fuera del hilo principal antes de que shiboken lo vea, y sus tests pasan con 6.12.1. No se toca.

## 1. Qué cambia

- `tests/test_gc_guard_v1302.py`: el control pasa a llamarse `test_without_it_the_dialog_does_not_wait`.
  - Comprueba lo que demuestra cualquiera de los dos caminos: sin guarda, el diálogo se libera sin que nadie llame a
    `release()` y sin procesar eventos.
  - Elige el camino por la versión de shiboken: hasta 6.12.0, la destrucción en el trabajador con la ranura
    encolada; desde 6.12.1, la llamada pendiente en el hilo principal.
  - Pide el camino por versión, y no «cualquiera de los dos», para que un tercer comportamiento falle aquí en vez de
    pasar por uno de estos.
  - Antes de mirar el espía, el hilo principal corre Python (`_main_thread_runs_python`), para que la llamada
    pendiente tenga su turno sin depender de cuánto código haya entre una línea y otra.
- La cabecera del archivo explica los dos caminos y la fecha en que la CI empezó a instalar 6.12.1.

## 2. Pruebas

- `python tests/_runner.py gc_guard`: 6 de 6 en local, con PySide6 6.12.0 (la rama vieja del control).
- **La rama de 6.12.1 solo se ha visto en la CI de Linux.** No se instaló PySide6 6.12.1 en local (decisión de la
  propietaria: arreglarlo directamente en esta versión). Lo que se sabe de esa rama sale de la CI roja: la línea 172
  (`spy.count() == 1`) pasaba y la 173 fallaba. Si la CI de este push sale verde, la rama nueva queda comprobada.
- Suite entera: ver §3.

## 3. La suite

- **Suite entera con `--jobs 4`**: 7858, 7856 pasan, 0 fallos, 2 saltados, sin fugas ni tramos muertos. README sigue
  en 7856: el control cambia de nombre, pero no se añade ningún caso.
- La última serie en verde fue hace 99 commits (`7aff40b`). Este commit es el 100, así que la siguiente versión se
  publica con la suite en serie.

## 4. D239 cerrada en el banco, sin versión (2026-12-04)

Tanda P0 (D137, D138, D139, D192, D236, D239). Antes de tocar nada se re-midió cada ficha con 0.1.539: las seis
se reproducen como dicen sus prompts.

**D239, un `.ogr` con dos productores.** `construir_modelo_bloque.py` del problema 020 del manual 02 guardaba
`modelo_bloque.ogr` con solo Spencer, y el productor que usa el banco (`_tools/derivar_no_circular.py`, entrada del
20 en `DERIVAR`) lo escribe con Bishop y Spencer. Re-medido hoy igual que en 0.1.485: `script ['spencer']`,
`vivo ['bishop_simplified', 'spencer']`, `save` en el script.

- El script se conserva como documentación de la tabla 20.3, y su `__main__` se niega con un mensaje que nombra
  al productor (código 2). No se regeneró `modelo_bloque.ogr`: el vivo es el bueno.
- Comprobación 18 nueva en el `auditoria_invariantes.py` del 02, «un solo productor», ERROR: cuenta los destinos
  de `DERIVAR` y lee por AST los `save` de los `.py` de cada carpeta de problema y de `_tools/lote_*.py`.
  Resuelve `AQUI / "x.ogr"`, `"modelo_%s.ogr" % c`, un nombre ligado por un `for` sobre un literal (también una
  tupla con elementos no literales, como `("modelo_seco.ogr", dict(agua=False))`) y una asignación previa.
  De 124 `save`, lee 113; los 11 que no se dejan leer sin ejecutar (un `destino` que llega por parámetro o por una
  comprensión) salen en el INFO, sin adivinarse. Un `save` en un lote es ERROR por sí mismo: no se puede atribuir
  a una carpeta y los lotes cargan el modelo archivado desde el 2026-09-11. Un comentario o una cadena no cuentan
  (el 14).
- **Al nacer encontró un segundo caso que la ficha no conocía**: el `modelo_aguas_arriba.ogr` del 5 lo escribían
  `construir_modelo.py` (`construir_aguas_arriba()`, del 2026-09-12) y `construir_modelo_aguas_arriba.py` (del
  2026-08-18). Mismos ajustes de búsqueda y de métodos, distinto nombre de proyecto; el vivo es el del primero. El
  segundo queda igual que el del 20, sin `save`.
- `d239()` en el `verificar_cierres.py` del 02: el script del 20 sin `save` por AST, la comprobación 18 con 0 dobles
  en el banco y exactamente el doble del 20 en un caso sintético en `tempfile` (el script viejo, más un archivo que
  nombra `modelo_path.ogr` del 14 solo en un comentario y en una cadena). SE SOSTIENE; contra las copias de antes
  (el script con su `save` y la auditoría sin la comprobación), NO SE SOSTIENE por las dos cosas.
- Ciclo de cierre: instantánea 0.1.539 del 02, D239 retirada, `PAQUETES` de P0 podado y la cadena tachada, prompts
  regenerados (13; las 4 FALTA anteriores), auditoría 0 ERROR en el 02 y en la raíz, instantánea `--forzar`.

## 5. D139 cerrada en el banco, sin versión (2026-12-04)

**D139, `_circ` no miraba `is_valid`.** Re-medido con 0.1.539 igual que en 0.1.485: de 31 llamadas de las seis
comprobaciones que pasan por `_circ` (`d05`, `d18`, `d45`, `d39`, `d42`, `d44`), 2 con resultado inválido, las dos
en `d18`: Spencer sobre los círculos publicados del 85 activo y pasivo, «no λ-bracket», 1,648419 y 1,382917. `d18`
daba SE SOSTIENE comparándolos.

- `_circ()` del `verificar_cierres.py` del 02 devuelve `None` si el motor declara el resultado inválido, como
  `ejecutar_caso.evaluar_circulos_publicados` desde D56; `aceptar_invalido=True` lo pide explícito. Con la guarda,
  de las seis solo cambia `d18` (a SIN CRITERIO).
- `d18()`, opción A del prompt: Spencer re-evaluado sobre el círculo **crítico de la búsqueda** de cada escenario
  (`resultados_modelo_activo.json` y `_pasivo.json`), válido, igual al archivo y distinto del otro: 2,205786 y
  2,040037. SE SOSTIENE, como estaba, ahora con factores que existen. El detalle lleva el cruce, que es lo que
  separa el ajuste de la geometría: el crítico activo da 2,205786 en los dos modelos (el soporte no lo cruza) y el
  crítico pasivo solo tiene raíz con el ajuste pasivo. Ninguna bajada.
- `d139()`: `_circ` sobre el círculo que la `d18` de antes leía para el activo (el publicado de GLE, porque el 85 no
  publica uno del activo) da `None` (sin la guarda, 1,648419), y un espía bajo `_circ` comprueba que ningún
  resultado inválido sale de él como número en las seis. SE SOSTIENE; contra el `verificar_cierres.py` de antes, NO
  SE SOSTIENE por las tres cosas (sin el parámetro, 1,648419, y los dos inválidos de `d18` colándose).
- Los mutantes de `d187()` siguen cayendo los 16. `d187` está en NO SE SOSTIENE, pero en cascada de la bajada vieja
  de `D69` (`092/resultados_modelo_sin_conexion.json`), que ya cuenta D475: no es de esta tanda.

**Hallazgo, sin arreglar (regla 6).** El prompt pedía recorrer las otras llamadas directas a `evaluate_circle` del
mismo archivo. Mirando las doce líneas siguientes a cada una, 21 llamadas en 17 funciones no tocan `is_valid`:
`d06`, `d13`, `_orientaciones` (dos), `d16` (la de agosto, fuera de `COMPROBACIONES`), `d36` (dos), `d38`, `d208`,
`_codigos_ej1_p4`, `d222`, `d223` (dos), `d92`, `d89` (dos), `d88`, `d85`, `d251`, `d253` y `d248`. Varias leen a
propósito el detalle de un resultado inválido (códigos de error, `details`), así que la ventana no decide nada: hay
que leerlas una a una. Queda para una ficha si la propietaria la quiere.

Ciclo de cierre: D139 retirada, `PAQUETES` podado y la cadena tachada, prompts (12; las 4 FALTA anteriores),
auditoría 0 ERROR en el 02 y en la raíz, instantánea 0.1.539 `--forzar`.

## 6. D236 cerrada en el banco, sin versión (2026-12-04)

**D236, la comparativa mezclaba familias.** Re-medido igual que en 0.1.485, y el censo sobre los 111 (que la ficha
no hizo) encontró dos problemas más: además del 7 y el 9, el **8** (Block Search, 3 filas) y el **104** (enjambre
de partículas, 2) salían rotulados «circular» con un modelo `non_circular`. Eran 12 filas, no 7.

- `generar_comparativa.py` del 02: la familia de una fila sale de lo que produjo su corrida
  (`familia_del_modelo`: `familia_superficie` del resultado, o el `surface_type` y la búsqueda del `.ogr` que
  nombra), y el bloque del que se leen los datos va aparte (`bloque`, que usan `filas_md` y
  `auditoria_cobertura.py`). El renglón «Medido con» cuenta por la misma regla.
- `fos_publicado(..., forma=)`: una fila no toma una superficie que **declara un bloque de la otra familia**
  (`reclamadas_por_la_otra_familia`). Se probó primero con la forma (círculo frente a poligonal), como proponía el
  prompt, y era falso: el 25, 26, 29, 40, 43, 48, 49, 50 y 53 publican una poligonal para su única tabla, con
  búsqueda circular, y 14 filas perdían su superficie publicada. Lo que distingue al 75 es que su poligonal de la
  fig. 7.29 la declara el bloque no circular `caso2`.
- `mecanismo` y `mecanismo_reproducido` por escenario (`mecanismo_de`), mandando sobre los del problema.
  **El 52 no era lo que decía la ficha**: el texto del manual (52.3) dice que las superficies 3 y 4 también son
  restringidas («analyzed with 2 sets of limits forcing the failure surface to intersect the top and bottom bench
  through the middle of the bench»), y `modelo_seco_path.ogr` y `modelo_humedo_path.ogr` no declaran límites ni
  focos. Las ocho filas `superficie4_*` siguen en «MECANISMO NO REPRODUCIDO», y es lo correcto; lo que estaba mal
  era la procedencia, una evidencia de problema que habla de las superficies 1 y 2. El `referencia.json` del 52
  declara ahora el mecanismo de sus seis escenarios con su cita del manual. Reproducir los límites de la superficie
  4 sería cambiar el modelo: queda fuera.
- Recuento, comparado con la tabla en memoria de antes: cambian **13 filas** y ninguna más. Las 12 del 7, 8, 9 y
  104 cambian solo de rótulo (estados intactos), y la GLE circular del 75 pierde el 1,1456 y pasa de DISCREPANCIA
  (−21,86 %) a REVISAR (−2,26 %, su búsqueda). La comparativa regenerada difiere de la del disco en esas filas y
  en el renglón «Medido con» (versión instalada 0.1.515 → 0.1.539, y 194 → 187 archivos circulares). Orden y
  número de columnas intactos.
- `d236()`: las tres exigencias con el 8 y el 104 añadidos, y la del 52 reescrita (cada escenario declara su
  mecanismo, y uno con `mecanismo_reproducido: true` da estado a sus filas aunque el problema diga lo contrario).
  SE SOSTIENE; contra el generador y la referencia de antes, NO SE SOSTIENE por todo. D79, D82 y D83 siguen en SE
  SOSTIENE (D79 cae mientras la comparativa del disco no se regenera, que es para lo que está).

Ciclo de cierre: D236 retirada, `PAQUETES` podado y la cadena tachada, prompts (11; las 4 FALTA anteriores),
auditoría 0 ERROR en el 02 y en la raíz, instantánea 0.1.539 `--forzar`.

## 7. D138 y D192 cerradas en el banco, sin versión (2026-12-04)

### D138: la dispersión por semilla de las búsquedas aleatorias

- **La medida.** `_tools/dispersion_semilla.py` del 02 (nueva) rehace entera cada corrida sembrada (camino, bloque,
  enjambre) que da número a una fila sin superficie publicada: 41 corridas y 102 filas. Usa las mismas funciones que
  la escribieron (`ejecutar_caso.ejecutar` y `ejecutar_no_circular.optimizar`), con tres semillas: la del modelo
  primero, 12345 y 777. Son 123 trabajos en procesos aparte, 16 a la vez, unos 35 min; 0 fallos. El control del 85
  pasivo sale igual que en la ficha: 2,071732, 2,034623 y 2,044482.
- **Lo que encontró, y no estaba en la ficha:** la semilla del modelo **no reproducía el archivo en 38 de las 41
  corridas**.
  - La búsqueda coincidía en 36. Lo que había cambiado desde 0.1.185–0.1.261, cuando se archivaron, es la
    optimización del banco.
  - En 72 de 98 filas el número se movía más de un 0,1 % (mediana 0,42 %). El peor era el 109 Bishop, de 2,1635 a
    1,5180, y el 109 GLE, de 4,79 a 1,72.
  - 25 filas cambiaban de estado solo por el motor.
  - Archivar una dispersión de 0.1.539 junto a números de otro motor no habría sido honesto.
  - **Decisión de la propietaria (2026-12-04): re-correr las 38** con 0.1.539 (`--recorrer` en paralelo, 17 min;
    `--instalar`). Cada corrida rehecha se instala solo si repite la medida de la semilla del modelo, y las 38 la
    repiten bit a bit. Se escriben con `escribir_resultado`, que sella y conserva las `notas`; ninguna clave
    archivada se pierde.
  - No se re-corren el 7, el 9 y el 78 3b, que ya reproducían. El 78 3b, además, está congelado (D78): ni se
    re-corre ni se le escribe la dispersión.
- **El archivo y la tabla.**
  - Cada resultado lleva `dispersion_semilla` (versión, semillas y, por método, valores, mínimo, máximo y qué número
    lee la fila). Es el optimizado si el archivo lo tiene para ese método y, si no, el de la búsqueda: el 85 pasivo
    con Spencer optimiza «sin factor».
  - `generar_comparativa.py` marca **⇅ mín–máx** junto al número.
  - Criterio de la propietaria: la fila sale **NO CONCLUYENTE** si su estado cambia entre la mejor y la peor
    semilla, con la causa en la celda. Una fila sembrada sin dispersión medida sale sin veredicto.
  - La cabecera lo cuenta: 102 filas, 99 con dispersión; las 3 sin ella son del 78 3b, sin superficie válida y sin
    veredicto.
- **Lo que cambia en la tabla, frente a la de antes de D138:**
  - 99 filas mueven algún número;
  - 33 cambian de estado: 19 pasan a NO CONCLUYENTE (9 desde DISCREPANCIA, 4 desde REVISAR y 6 desde OK), 12 de
    REVISAR a OK, 1 de DISCREPANCIA a REVISAR y 1 de REVISAR a DISCREPANCIA (78 1b GLE);
  - las 19 NO CONCLUYENTE son del 39 arcilla, 71, 74, 77, 78 (1a, 1b, 2a, 2b, 3a), 82, 85 activo y 109;
  - las dos del 70 de la ficha pasan de REVISAR a **OK**, ahora por su propio número (1,592409 y 1,590503) y no por
    la mejor semilla. Su dispersión no cruza el 1 %.
- `razones_d37.py`: 19 C5, 0 sin razón, 0 razón sin fila. D37 sigue en SE SOSTIENE.
- `d138()`: las filas reconstruidas en memoria; cada fila sembrada sin superficie publicada lleva su dispersión de
  tres o más semillas o va sin veredicto. Una dispersión medida con otra versión que la del archivo solo vale si la
  semilla del modelo da el número archivado (el 7 y el 9). Ninguna fila cuyo estado decide la semilla lleva
  veredicto, y el criterio cae con una dispersión sintética que cruza el 1 %. SE SOSTIENE; sin `estado_sembrado` en
  el generador, NO SE SOSTIENE.

### D192: las poligonales críticas archivadas a cuatro decimales perdían la pared de grieta

- Re-medido con 0.1.539 igual que en la ficha. `ab_pared_grieta_d189.py` encontró 8 críticas movidas en 19 modelos.
  Las del 039 arcilla `path` salían sin pared: GLE 1,033411 y Spencer 1,020215, frente a 1,01262 y 0,993957
  archivados. Las 6 del 052 tienen la grieta seca: mismo factor, solo pierden el dibujo.
- Decisión de la propietaria: **vértices sin redondear**.
  - `ejecutar_caso.resumen_superficie` y la superficie optimizada de `ejecutar_no_circular` archivan
    `vertices_exactos` y `pared_grieta`.
  - Los `vertices` redondeados se quedan, a propósito: son la partida de `optimizar`, y moverla re-rueda el paseo
    (D163). Por eso la re-corrida de D138 repite bit a bit la medida hecha antes del cambio.
  - La puerta para reconstruir es `ejecutar_caso.superficie_de_resumen`, y `aviso_de_pared` dice cuándo la masa
    reconstruida no lleva la pared archivada. `ab_pared_grieta_d189.py` usa las dos.
- El 039 arcilla se re-corrió dentro de las 38 de D138. Re-evaluadas desde el archivo, sus críticas recuperan la
  pared: GLE 1,01262 y Spencer 0,993957, exactamente sus mínimos de búsqueda.
- `d192()`: en todo el banco solo hay 2 críticas poligonales bajo una grieta con agua. Ninguna pierde la pared por el
  redondeo, y el archivador, la puerta y el aviso se ejecutan sobre una superficie sintética. CUBIERTO POR CÓDIGO;
  con el `resultados_no_circular_arcilla.json` de antes, NO SE SOSTIENE (las 2, a 4,4e-5 m de la línea).
- No se toca `CRACK_WALL_ON_LINE` ni su tolerancia.

### Una bajada falsa que trajo D236, arreglada

`d52()` leía «no circular» en la tabla como «fila de un bloque `no_circular`». Con los rótulos de D236 el 8 (la
poligonal publicada de su única tabla, en `referencia.superficies`) bajaba en falso. Ahora mide por el bloque de la
fila (`filas_familia`, campo `bloque`): 188 filas, 8 con superficie, ninguna sin declaración. Son los mismos números
que tenía archivados.

### El `verificar_cierres.py` del 02 entero, en seco

7,6 min. Bajan los 32 cierres que ya cuenta D475 (sus grupos A, B y C, uno por uno) y ninguno más.

Ciclo de cierre: D138 y D192 retiradas, `PAQUETES` podado y la cadena tachada, prompts (9; las 4 FALTA anteriores),
auditoría 0 ERROR en el 02 y en la raíz, instantánea 0.1.539 `--forzar`.
