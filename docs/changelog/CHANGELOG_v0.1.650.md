# v0.1.650 — los datos de usuario del agua se dibujan

## Qué se encontró

- *Agua subterránea > Definir datos de usuario* pide una expresión de la altura total, la altura de presión y la presión intersticial.
  La calculaba, decía el rango y guardaba los valores en la ventana, y nadie los leía (D573, regla 7): en la demo, 92 valores y ni un
  píxel distinto.
- Los valores salían en SI aunque el proyecto estuviera en otras unidades, así que `H - 25` restaba 25 m a quien leía pies en la leyenda.
- Un comentario y un test decían que evaluar sin las funciones incorporadas de Python impide ejecutar código ajeno. **No es cierto**: solo
  quita sus nombres. Hoy no hay riesgo, porque la expresión la teclea el usuario en la sesión.

## Qué cambia

- La expresión es un campo más (decisión de la propietaria): al aceptarla se dibuja sobre la malla, con su leyenda y con todas las opciones de
  contorno, y queda en la lista de campos con su propio texto como nombre. Dura lo que la ventana y no se guarda en el `.ogr`.
- La ventana guarda la **expresión**, no los valores: si se recalcula la filtración, el campo es el nuevo.
- H, P y u van en las unidades del proyecto, y el cuadro las dice. La leyenda empieza con los decimales que pide su rango.
- Donde la expresión no tiene un valor finito, el mensaje dice en qué nodo, con el número de *Exportar todos los valores nodales*.
- Una diferencia que es cero salvo redondeo, como `P - u/9.81`, sale de un solo color. El margen se mide moviendo los tres campos una parte
  en mil millones y viendo cuánto se mueve el resultado. El primer intento era relativo a H, P y u, y habría borrado un campo pequeño de
  verdad, como `u*1e-12`.
- La entrada sale en gris, con su motivo, si no hay filtración calculada.
- `user_field` deja escrito que no se puede leer una expresión de un archivo de proyecto mientras la evalúe Python.

Gemela en ogr_ui: `contours` (`user_field`, `USER_FIELD`).

## Tests

- `tests/test_user_water_field_v1650.py`: `H` da el dibujo de la altura total píxel a píxel; el cero es de un color; otra expresión en la
  misma escala y otra filtración cambian el dibujo; el rango en pies es el de la leyenda y el de las opciones; los errores dicen el nodo y no
  cambian nada; y el proyecto no lleva la expresión.
- `test_user_data_expression_is_sandboxed` no ejercía el programa: llamaba a `eval` por su cuenta. Ahora prueba la función de la entrada.
