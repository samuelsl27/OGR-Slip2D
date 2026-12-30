# v0.1.643 — los puntos de la rejilla de presiones se ven igual en cualquier modelo

## Qué se encontró

- Cada punto de la rejilla de presiones se marcaba con un triángulo de 1,6 m de ancho, en metros del modelo (D579). En un talud de 5 m
  medía 195 píxeles, y dos puntos tapaban el talud; en uno de 500 m, 2,5 píxeles, y no se veía que hubiera rejilla.
- La v0.1.640 pasó a píxeles el **número** de cada punto por el mismo motivo y dejó el triángulo, así que el número salía dentro de él.

## Qué cambia

- El triángulo mide 10 píxeles de ancho, como el de un límite del talud, a cualquier zoom, y lo dibuja la misma función que ese
  (`triangle`, en `ogr_gui/canvas/screen_marks.py`). Conserva la forma, el color y el dato dentro.
- El número queda a su derecha, sin pisarlo.
- **En un modelo de 50 m se ve más pequeño que antes:** pasa de 25 a 10 píxeles.

## Tests

- `tests/test_screen_marks_v1642.py`: el ancho medido en la imagen con modelos de 5, 50 y 500 m a tres zooms, el dato dentro del
  triángulo y el número al lado sin tocarlo.
