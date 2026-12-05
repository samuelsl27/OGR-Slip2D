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
