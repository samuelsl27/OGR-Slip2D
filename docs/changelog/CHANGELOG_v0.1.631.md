# v0.1.631 — el panel de asignar pinta desde el primer clic, y la X del enganche se ve

Los dos defectos que salieron al probar a mano la v0.1.630, y que aquella dejó apuntados.

## Qué se encontró

- **El *Panel de asignar materiales* decía «Activo: Arcilla» y no era cierto.** Se abre con el primer material marcado, y lo
  anuncia al final de su constructor, cuando la ventana todavía no lo escucha. El primer clic en una región contestaba «Elige
  primero un material». Volver a pulsar la fila marcada no lo arreglaba, porque la selección no cambia: había que elegir otro
  material y volver.
- **La X naranja del enganche a una línea no se dibujaba** con PySide6 6.12.0, la versión instalada aquí. `mapFromScene`
  da un `QPoint`, y sumarle un `QPointF` lanza una excepción. Dentro de un evento de pintado solo llega a la consola, y por
  eso nadie la había visto.
- **No era solo la X.** De las siete marcas de enganche fallaban cuatro: también el rombo de la línea de extensión y los dos
  ángulos rectos del modo orto. El círculo del vértice y los dos cuadrados no hacen esa suma.

## Qué cambia

- El primer clic pinta con el material que el panel enseña como activo.
- Las siete marcas de enganche se dibujan.

## Queda fuera

Dos defectos del mismo panel, anteriores, vistos y comprobados al corregir este. Siguen igual:

- **«(Ninguno — quitar la asignación)» no quita nada.** Con esa fila elegida, el clic en una región contesta «Elige primero un
  material» y la región conserva el suyo.
- **Tras Esc, el panel sigue abierto y no hace nada.** Esc devuelve el lienzo a *Seleccionar*. Volver a pedir el panel en el
  menú solo lo trae delante, sin activar la herramienta, y el clic en una región no pinta ni avisa.

## Tests

- `tests/test_snap_glyph_v1631.py`, 2 casos. Miran la imagen: el naranja tiene que estar en los píxeles por los que pasa cada
  marca. Una marca nueva tiene que decir allí qué forma tiene.
- `tests/test_assign_panel_first_material_v1631.py`, 2 casos, desde el menú y con clics de verdad en el lienzo.

Con el código de la v0.1.630 fallan los cuatro.

El caso que mueve el ratón pasaba solo y falló en la primera suite entera. `QTest.mouseMove` mueve el cursor de la plataforma, y
el movimiento se lo llevaba una ventana de *Interpret* que `test_sarma_report_v1468.py` deja abierta en el mismo sitio. No es un
fallo del programa: con esa ventana abierta, el lienzo marca el enganche en cuanto recibe el movimiento. Ahora el test se lo
manda directo.
