# v0.1.658 — la leyenda y las gráficas son las de `ogr_ui`

Quinto y último paso de la spec 014. En `ogr_gui` ya no queda ninguna copia de una pieza compartida. Ningún resultado cambia.

## Qué cambia para quien lo usa

- **La leyenda en una esquina no se sale de una ventana muy baja.** En una vista más pequeña que ella enseña su principio: el título y el
  arranque de la barra.
- Lo demás se ve igual, también impreso.

## Qué cambia en el código

- Se borran `ogr_gui/widgets/legend.py` y `ogr_gui/xy_chart.py`. Las ventanas importan `ogr_ui.widgets.legend` y `ogr_ui.xy_chart`, con las
  mismas llamadas.
- `test_ogr_ui_adopted_v1654` ya no tiene lista de piezas pendientes: solo la de los módulos que llevan el mismo nombre porque cada lado
  tiene el suyo.

## Qué se encontró

- **La leyenda se habría quedado sin título.** La de aquí decía «Factor de seguridad» desde que se creaba; la compartida no sabe qué mide y
  nace vacía. Interpretar le pone el título cuando hay valores, y con una búsqueda que no dejó ninguna superficie válida no los hay. Ahora se
  lo pone al crearla.
- **Una de las gráficas no sale igual, y es un arreglo.** La etiqueta del punto señalado no se leía si la única serie no tenía nombre. Ninguna
  gráfica de este programa está en ese caso: la única que señala un punto, la de λ, tiene dos series con nombre.

## Tests

- `test_contours_of_ogr_ui_v1657`: un caso más, el título de la leyenda sin superficies válidas.
- Cinco archivos buscan las dos piezas en su sitio nuevo.
- El presupuesto de textos sin `tr()` baja de 9 a 8: las coordenadas de la barra de estado se han ido con la leyenda.

## Comprobado

- Las 152 capturas de Interpretar de la 0.1.657, otra vez contra la 0.1.656: la leyenda en su panel y en las cuatro esquinas, con y sin
  fondo, con y sin regla, y la impresa a dos tamaños. Iguales, píxel a píxel, las 152.
- Cinco gráficas de líneas y una de valores dibujadas con las dos piezas, en los dos temas: iguales, salvo la del punto sin nombre de serie.
- Suite entera: 8892 tests, 8890 pasan y 2 se saltan, como siempre en Windows. Comparada test a test con la 0.1.657, solo cambia el nuevo.
- El programa congelado en Windows pasa su autocomprobación. Los instaladores no se han construido.

## Lo que queda

La caja de *Introducir X,Y* y el enganche con modelos grandes, que la 0.1.656 resolvió de este lado, están ya en `ogr-gui` v0.2.14: se quitan
de aquí en la versión siguiente.
