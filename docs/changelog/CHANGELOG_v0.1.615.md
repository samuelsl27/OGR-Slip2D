# v0.1.615 — La forma nueva de una resistencia antigua se puede adoptar tal como se propone (D525)

Un Snowden guardado antes de 0.1.229, o una tabla anisótropa guardada como puntos antes de 0.1.218, no se calcula hasta
que alguien lo revisa. *Definir materiales* enseñaba la forma nueva más parecida y pedía revisarla antes de aceptar. Pero
Aceptar sin tocar nada conservaba la antigua, sin decirlo, y Calcular volvía a negarse. Para guardar una propuesta que ya
estaba bien había que inventarse un cambio.

## Qué cambia

- Junto al aviso hay un botón, **Adoptar esta forma**, que guarda lo que se enseña. Es un paso de deshacer, con el resto
  de lo editado. Solo sale con un material en la forma antigua. (Decisión de la propietaria, frente a que Aceptar la
  adoptara: abrir el diálogo para otra cosa habría cambiado la resistencia.)
- Si el cálculo fuera a rechazar esa forma, no se adopta y se dice por qué. Pasa con casi cualquier tabla anisótropa
  antigua: sus puntos empezaban en −90°, y como tramos el primero no puede acabar ahí. Se quita esa fila y se adopta.
- Aceptar sin adoptar sigue conservando el material antiguo, y la barra de estado lo nombra.

Mirar un material sigue sin convertirlo (D217). Los tests que lo protegen no se han tocado.

## Tests

`tests/test_adopt_old_strength_v1615.py`: adoptar en los dos modelos, el rechazo con su motivo, cuándo sale el botón, el
paso de deshacer y el aviso de la barra.
