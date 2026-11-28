# OGR Slip2D v0.1.530

**D258 cerrada (decisión de la propietaria: opción A).** Al final de una corrida con varios métodos, cada método se
queda con el menor de dos factores: el de su propia crítica y el de las críticas de los demás evaluadas con él. Es
lo que documenta la referencia en su base de conocimiento («Why do my results change when I add or remove limit
equilibrium methods?»). Al terminar el cálculo, toma las superficies de mínimo global de todos los métodos y las
calcula con los demás «in case one turns out to be a better surface». El resultado dice de qué búsqueda salió la
superficie, y la corrida lo dice con una nota con código. El interruptor de módulo es `CROSS_METHOD_CRITICALS`.

## 0. Lo que se encontró

- **La ficha se reproduce exacta con 0.1.526.** La tabla del 109 sale como la de la ficha: la superficie de Bishop
  da 2,1634 / 2,025 / 2,8204 / 2,6995 con los cuatro métodos.
- **Block y Path dan la misma población a todos los métodos.** La ficha decía que eso no estaba comprobado. Se midió
  en el talud de ejemplo con 200 superficies y Bishop, Spencer y Janbu: la geometría es la misma, 201/201 en Path y
  178/178 en Block, y solo cambian los recuentos de intentos. Así que la crítica de búsqueda de un método ya está en
  la población de los otros, y el cruce solo puede mover algo después de *Optimize Surfaces*. En una rejilla
  circular no puede mover nada.
- **El censo del banco**, con 0.1.526 y sin escribir en él (`02_…/_auditoria/D258_cruce/`, con su resumen). Son 31
  escenarios no circulares con dos métodos o más. El 109 no entra: en la comparativa solo tiene la fila de Bishop.

  | Juego de superficies | Filas | Gana el cruce | Se acercan al publicado | Se alejan |
  |---|---|---|---|---|
  | crítica de la búsqueda archivada | 83 | 1 (085 activo, GLE: ver abajo) | — | — |
  | optimizada archivada (la que publica el banco) | 83 | 16 | 6 | 3 |
  | reoptimizada con los extremos libres de 0.1.529 | 85 | 14 | 5 | 2 |

  - Con los extremos libres, los movimientos grandes son: 077 caso 2 con Bishop, +13,09 % → +6,38 % (con la
    superficie de Spencer); 079 caso 1 con GLE, +2,56 % → +0,93 %; 041 con Bishop, +1,07 % → +0,24 %; y 039 arena
    con GLE, +3,96 % → +2,06 %. El resto se mueve menos de 0,1 puntos.
  - Con las optimizadas archivadas (extremos fijos), el 077 caso 2 con Bishop se pasaba por debajo: de +12,10 % a
    −10,46 %.
- **El único cruce sobre las críticas de búsqueda archivadas es del archivo, no del cruce.** Es el 085 activo con
  GLE: la superficie de Spencer le da 2,3125 frente a los 2,3213 de la suya. Las dos críticas las escribió 0.1.187,
  y las dos superficies se evalúan aquí con 0.1.526. Con la misma población, una búsqueda de GLE con el motor de hoy
  ya habría evaluado esa superficie.
- **Lo que encontró la suite `--fast` y se corrigió antes de publicar.**
  - **El cruce reevaluaba en todas las corridas superficies que el método ya había evaluado.** En una rejilla
    circular, 3 métodos hacían 6 rebanados más. Lo vio `tests/test_slice_share_v1397.py` («los métodos posteriores
    no rebanan»).
    - Ahora `_already_seen` no pasa una superficie que la propia búsqueda del método ya evaluó: una de las que la
      geometría y la semilla dan a todos los métodos (`SAME_SURFACES_EVERY_SAMPLE`, con búsquedas del mismo tipo)
      que no se ha conducido después, o una superficie del usuario.
    - Lo optimizado (`steered`) y las búsquedas que se conducen por sus factores (Recocido, el enjambre, Auto
      Refine) sí se cruzan.
  - **El marcador `{fos}` de la nota.** Casaba con la expresión «FoS» que `tests/test_terms_spanish_v1323.py` caza
    en los textos; pasa a `{factor}`.
- **Cómo se eligió el caso del test.** El caso pequeño tenía que discriminar también con 0.1.526, que tiene los
  extremos fijos.
  - Con Path de 20 superficies y 100 evaluaciones no discrimina en 0.1.526: el cruce no gana en ningún par. Con la
    0.1.529 sí, porque los extremos libres dejan críticas más distintas.
  - Con Path de 10 y 50 evaluaciones discrimina en los dos. En 0.1.526, Janbu simplificado publica 1,10896 y la
    superficie de Bishop le da 1,10178.

## 1. Qué cambia

- **`ogr_slip2d/analysis_runner.py`:**
  - **`run_analysis` va en tres pasadas.** Primero todas las búsquedas, después el cruce y al final las notas de cada
    método sobre la superficie que publica. Lo que se decía entre dos métodos (un método no registrado, el salto de
    Sarma) se guarda con su orden, así que los avisos salen en el orden de siempre. Las notas sísmicas de D437 se
    calculan después del cruce, porque deciden la superficie que se publica.
  - **`_cross_method_criticals`.**
    - Evalúa cada crítica con la búsqueda del otro método, es decir, con sus filtros, su foco, su admisibilidad y su
      objetivo, y compara por `rank_key`.
    - Una superficie recortada por una capa débil se pasa como su base, para que cada método elija su propio caso.
    - Lo que se pasa son las críticas de antes del cruce: lo que un método gana no se le da a un tercero.
    - La ganadora entra como la de *Optimize Surfaces*: en `evaluations` y `steered`, y suma en `valid_count` y en
      `attempts`, por la identidad de D377.
    - Los métodos de dovelas no verticales (Sarma) ni dan ni toman: sus cuñas son suyas.
    - No se pasa lo que la búsqueda del método ya evaluó (`_already_seen`, arriba).
  - **Coste:** como mucho N·(N − 1) evaluaciones más por corrida, y ninguna en una rejilla circular ni en una
    población sin optimizar.
- **`ogr_slip2d/search.py`:** `SearchResult.crossed` y `crossed_from`.
- **`ogr_slip2d/method_note_messages.py`:** el código `method.crossed_critical` («its critical surface is the one the
  {source} search found: …»), con su castellano.
- **`ogr_api/results.py`:** `search_summary` dice `crossed_from`, solo cuando la crítica viene del cruce.

## 2. Tests

- **`tests/test_cross_critical_methods_v1530.py`**: 6 tests, unos 3 s.
  - **Regla 7.** Con el interruptor apagado no hay cruce. Encendido, Janbu toma la superficie de Bishop.
  - **La identidad que describe la referencia, como referencia externa.** El factor publicado es el de
    `evaluate_surfaces` sobre la superficie del otro. Para cada par de métodos, el mínimo publicado no queda por
    encima de la crítica del otro.
  - La nota, `crossed_from`, el resumen del agente y la identidad de D377 están.
  - Sin semilla (Random Numbers = random), ningún método queda por encima de la crítica de otro (§5).
  - Una rejilla circular no cruza nada.
- **Mutante:** con el interruptor a False fallan 4 de 5.
- **`tests/test_method_notes_v1348.py`**: la muestra del código nuevo.

## 3. En el banco

- **`d258()`** en el `verificar_cierres.py` del 02, como CUBIERTO POR TEST. Mide en vivo el caso de Path de 10
  superficies y 50 evaluaciones: ningún método puede quedar por encima de la crítica de otro.
  - **Con 0.1.526:** NO SE SOSTIENE, «janbu_simplified publica 1.10896 y la crítica de bishop_simplified le da
    1.10178».
  - **Con este árbol:** CUBIERTO POR TEST. Cruzados: Janbu con la de Bishop y Spencer con la de Janbu.
- **El flujo del banco no ve este cambio.** `ejecutar_no_circular.py` optimiza fuera de `run_analysis` para guardar
  separadas la columna de la búsqueda y la de la optimizada. El censo de arriba es lo que el cruce movería ahí.
  Llevarlo al flujo del banco es una decisión aparte.

## 5. La revisión adversaria de 0.1.527–0.1.530

**Arreglado:**

- **Media: sin semilla, el cruce se saltaba.** Con Random Numbers = random no hay semilla, y Path, Block y Slope
  sortean para cada método una población distinta (D417). `_already_seen` daba por hecho que la población era la
  misma y no pasaba nada al otro método.
  - Medido por la revisión en el talud de ejemplo (Path de 10, sin Optimize): Bishop publicaba 1,2572 y la crítica de
    Janbu le daba 1,2084.
  - Ahora `_already_seen` exige semilla en las dos búsquedas.
  - Lo prueba un test nuevo, que con el mutante falla dos de dos.
- **Baja: la nota con Newmark y deslizamiento hacia arriba.** El cruce ordena por Ky. Después, `_seismic_notes` puede
  publicar otra superficie, la de mayor desplazamiento neto (D437). La nota del cruce salía igual.
  - Ahora se dice después de las líneas sísmicas, y solo si la superficie cruzada sigue siendo la crítica.
- **Cosmético:** una barra de continuación perdida en `_already_seen`.

**Reportado sin arreglar, a decisión de la propietaria:**

- **Media: Overall Slope compara cosas distintas.** La corrida determinista de la estadística sale de `run_analysis`,
  así que ya lleva el cruce. Las muestras, en cambio, buscan con `search.run`, sin cruce.
  - Con varios métodos y Optimize, el factor determinista puede salir de la superficie de otro método, mientras la
    media y la PF salen de búsquedas sin cruzar.
  - Global Minimum es coherente: evalúa la superficie determinista ya cruzada.
  - Opciones: cruzar también en cada muestra, o no cruzar la corrida determinista de la estadística.
- **Baja: varios mínimos (el enjambre).** La crítica cruzada no está en `minima`. «Show GM Surfaces» y `minima`, en el
  resumen del agente, no enseñan la superficie publicada.
- **Baja: los trabajos del agente.** En capa débil, la clave `"surface"` del trabajo de optimización
  (`ogr_api/jobs/worker.py`) es la base sin recortar, y `res.surface` es la recortada. No se encontró ningún
  consumidor de esa clave.
- **Baja: diccionarios antiguos de `OptimizeSettings`.** Un `to_dict()` escrito por 0.1.528 o antes lleva
  `"move_endpoints": False`, que era el valor por defecto, y `from_dict` lo lee como una decisión. En el repositorio
  no hay ningún consumidor.

**Se comprobó que estaba bien:**

- el bit a bit de D261 y el NaN del API;
- todo `move_endpoints` pasa por `ends_move()`;
- el orden de los avisos;
- la copia factorizada, `slice_store`, Sarma, las superficies del usuario y la rejilla circular, que no cuesta nada;
- los únicos consumidores de `OPTIMISE_A_WEAK_LAYER`;
- las traducciones y la restauración de los interruptores.

## 4. Pendiente

- La suite entera, al cerrar la tanda P5d.
- Prueba a mano, apuntada en `PRUEBAS_A_MANO.md`: en una corrida de varios métodos con Path y Optimize, la nota de
  la superficie cruzada en el panel de avisos, en castellano.

## 6. Cierre de la tanda P5d (0.1.527–0.1.530), 2026-11-28

- **La suite entera** con `--jobs 4` sobre 45d8447 sale en verde: 7793 tests, 0 fallos, 2 saltados, sin fugas y sin
  tramos muertos. La última serie en verde (7aff40b) fue hace 80 commits, así que la siguiente toca a los 100.
- **El banco**, con 0.1.530 instalado:
  - `verificar_cierres.py D258 D260 D261 D264` en el 02: las cuatro salen CUBIERTO POR TEST, con 0 bajadas.
  - D264 se escribe como CUBIERTO POR TEST y no como el «CERRADO» que pedía su prompt, porque esa es la palabra que
    reconoce `retirar_cerrados.py`.
  - Cada `dNNN()` se probó primero contra el árbol de 0.1.526 (`PYTHONPATH`), y las cuatro dieron NO SE SOSTIENE.
  - Pasos siguientes: `instantanea.py 0.1.530`, `retirar_cerrados.py --escribir D258 D260 D261 D264` (4 secciones
    retiradas y 4 renglones en el índice), poda de `PAQUETES` (P5 queda vacío), la cadena de P5 tachada y
    `generar_prompts.py` (22 prompts; las 2 FALTA son D469 y D470, anteriores).
  - `auditoria_invariantes.py`: 0 ERROR en la raíz y en el 02. Después, `instantanea.py 0.1.530 --forzar`.
- **No se ha re-corrido el banco no circular.** Sus `resultados*.json` son de 0.1.185 a 0.1.257, así que una
  re-corrida mezclaría unas 270 versiones de motor con esta tanda. Las A/B en disco
  (`_auditoria/P5_D264/` y `_auditoria/D258_cruce/`) atribuyen fila a fila lo que mueve cada cambio. Re-correrlo es
  decisión de la propietaria: son unas 4 h en serie, según los `segundos` archivados.
- **Una trampa de esta tanda.** Varias ediciones con `Path.write_text` pasaron a CRLF `verificar_cierres.py`,
  `sonda_d261.py`, `PRUEBAS_A_MANO.md`, `INDICE.md`, `NOTAS.md` y tres archivos del repositorio. Se devolvieron a LF
  antes de cerrar. En el repositorio, git ya normalizaba al hacer commit.
