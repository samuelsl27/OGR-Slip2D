# v0.1.614 — Un solo editor de resistencia en Definir materiales, y cabe en su diálogo (D523, D524)

## D523 — copias muertas del editor encima del bueno

Con un primer material anisótropo generalizado, *Definir materiales* se abría con tres tablas de tramos, una sobre otra:
dos muertas y la buena. Con Snowden se repetían sus dos botones de función. El panel se construye varias veces mientras
el diálogo se abre, y cada vez pedía borrar el editor anterior con `deleteLater()`. Qt deja ese borrado para el bucle de
eventos que estaba en marcha al pedirlo, y ese no vuelve hasta que se cierra el diálogo.

Cada control se **oculta** antes de pedir su borrado (`clear_layout`, en `ogr_gui/dialog_size.py`). No se desprende con
`setParent(None)`: el panel se reconstruye también desde la señal de uno de sus propios combos, y Python lo destruiría
mientras la emite. El editor de *Definir soporte* tenía el mismo código y usa la misma función. Los otros sitios con
`deleteLater` se han mirado y no lo necesitan: las páginas de *Ajustes de proyecto* salen antes de su pila, que las
oculta, y el diálogo hidráulico no reconstruye controles.

## D524 — los campos de ángulo de Snowden, fuera del diálogo

Las etiquetas eran la descripción entera de cada parámetro. Con el diálogo abierto en un Mohr-Coulomb, al elegir Snowden
sus cinco campos quedaban 204 px a la derecha de lo visible. Con un Snowden de primer material sí se veían, porque el
diálogo se abre al ancho de lo que enseña.

- Los cinco ángulos llevan etiquetas cortas («A1, estratificación hasta (horario)»). La frase entera, con la clave y la
  unidad, está en la ayuda emergente de la etiqueta y del campo.
- **El defecto no era solo de Snowden.** Al recorrer los 23 tipos de resistencia salieron cortados también SHANSEP y los
  tres modelos sin drenaje por profundidad, y algunos más por unos píxeles. Una etiqueta larga parte ahora sus líneas.
- **Hoek-Brown generalizado** cortaba el diálogo entero por otra causa: su botón *GSI...* ensanchaba la columna al
  aparecer. Su sitio queda reservado, así que el diálogo se abre unos 90 px más ancho (869 px en español).

**Gemela en ogr_ui:** `dialog_size` (`clear_layout`, función nueva).

## Tests

`tests/test_strength_editor_v1614.py`: un solo editor al abrir, también en Snowden y en *Definir soporte*, y los 23 tipos
dentro de la columna visible en los dos idiomas. Los cinco casos fallan con el código anterior.

En Windows la plataforma sin pantalla no tiene fuentes y Qt da 12 px a cada letra, así que un ancho medido ahí no es el
de nadie. El test carga la fuente que trae matplotlib y la quita al terminar.
