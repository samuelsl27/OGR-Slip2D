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

**D239, un `.ogr` con dos productores.** `02_Slide2_Problema020/construir_modelo_bloque.py` guardaba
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
