# v0.1.642 — las marcas de la búsqueda miden píxeles

## Qué se encontró

- Las cruces de la rejilla de búsqueda y los triángulos de los límites del talud decían medir 8 y 10 píxeles, y no los medían (D577).
  En un modelo de 5 m, 122 y 97, y ocho veces más al acercarse: las cruces se fundían en una trama de líneas que tapaba el talud.
- **Eran dos causas, y arreglar una no bastaba.** El tamaño se pasaba a metros al dibujar la escena, y el zoom no la dibuja otra vez;
  y llevaba un mínimo en metros, medio metro de brazo, así que redibujar tampoco lo corregía. La v0.1.85 ya había quitado de aquí
  una dependencia parecida, la del tamaño de la escena, y dejó estas dos.
- La misma vista salía distinta según el camino: alejarse, tocar el modelo y volver a *Ver todo* dejaba la cruz al doble.

## Qué cambia

- El tamaño lo decide la vista al pintar: 8 y 10 píxeles con cualquier modelo y a cualquier zoom (`ogr_gui/canvas/screen_marks.py`).
- **Las cruces no se tocan nunca.** Si los centros están tan juntos que se montarían, la cruz encoge hasta dejar dos píxeles con la
  siguiente, y es un punto cuando no queda nada de ella.
- Toda la rejilla es **un** elemento de la escena, no dos por centro. Con 101 × 101 centros, redibujar la escena pasa de 710 a 9 ms.
- *Exportar imagen*, *Imprimir* y el SVG las llevan con ese mismo tamaño.

## Queda fuera

- Al repasar el lienzo salen otros tamaños con un mínimo en metros: el círculo de las letras W, P y D del agua (entre 0,5 y 5 m de
  radio, con la letra en píxeles), las flechas de las cargas, la placa y la punta de los soportes y la flecha de su fuerza. No se
  tocan: se dicen antes (regla 6).

## Tests

- `tests/test_screen_marks_v1642.py`: mide en la **imagen** lo que cambia al quitar la marca, en modelos de 5, 50 y 500 m, a tres zooms,
  con y sin redibujado. Sus siete casos fallan con el lienzo anterior.
- `test_model_marks_v1641` pregunta por los centros a la pieza nueva. `test_figure_upright_v1603` y
  `test_figure_room_v1609` exigían más de 100 elementos en la escena para saber que no estaba vacía, y casi todos eran cruces. El
  primero exige más de 10; el segundo, los mismos que sin el foco ilegible, que es lo que quería comprobar.
