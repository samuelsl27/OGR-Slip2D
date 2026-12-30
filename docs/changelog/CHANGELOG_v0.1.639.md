# v0.1.639 — «Ocultar geometría» deja solo la dovela y su superficie

## Qué se encontró

- El botón promete «solo la dovela seleccionada, para una captura limpia», y dejaba a la vista las cargas, los límites del talud, los
  objetos de foco, las superficies dibujadas a mano, las anotaciones, las capas de agua y el mapa de centros (D563).
- **La causa es la forma, no un olvido.** Ocultar era apagar once opciones de visualización: lo que no tenía opción seguía, y
  `show_loads` existía y no la leía nadie. Cada dibujo añadido desde la 0.1.91 volvía a entrar en la captura.
- Al volver se restauraba una copia de las opciones hecha al ocultar. Si entretanto se cambiaba la rejilla o el nivel freático, el
  cambio se perdía.

## Qué cambia

- «Solo el resultado» es un **estado del lienzo** (`CanvasView.result_only`), que se pregunta donde empieza el dibujo del modelo, el de
  las anotaciones y el de la rejilla y la regla. Lo que se añada mañana queda oculto sin tocar ninguna lista.
- Quedan la dovela con sus fuerzas y **su superficie** (decisión de la propietaria, 2026-12-30). Al pasar a una dovela de otra
  superficie, cambia la superficie. Sin ninguna dovela en el panel queda la superficie sobre la que actúan las consultas, para no
  dejar la hoja en blanco.
- Ocultar ya no toca las opciones de visualización, así que no hay nada que restaurar.
- Lo que se enciende mientras está oculto (las dovelas, la línea de empujes, una capa de agua) aparece al volver.
- El lienzo respeta `show_loads`. La ayuda del botón dice qué se queda.

## Queda fuera

- La leyenda puesta en una esquina del dibujo sigue: tiene su propio interruptor en el menú.

## Tests

- `tests/test_slice_alone_v1639.py`: un modelo con una cosa de cada tipo, comprobado por lo que **se queda**, y todo de vuelta después.
