# v0.1.656 — la barra de estado, el enganche y las casillas son los de `ogr_ui`

Tercer paso de la spec 014. Ningún resultado cambia: no se ha tocado el motor.

## Qué cambia para quien lo usa

- **Puntos relativos y polares al dibujar** (decisión P5 de la propietaria). En *Introducir X,Y*, `@5, 0` es un punto a 5 m a la derecha del
  último que se puso, y `@5<90`, uno a 5 m hacia arriba. El ángulo va en grados desde +x, en sentido antihorario.
- **Lo que no se puede leer dice por qué.** Antes la caja no dejaba escribirlo o no hacía nada al pulsar Intro. Ahora el texto se queda,
  marcado entero, y el motivo sale en la barra de estado.
- **`1.5;2.5` ya no vale**: se escribe `1.5, 2.5` o `1.5 2.5`. El punto y coma servía de separador y ahora se rechaza con su motivo.
- **ORTO y OSNAP apagados llevan un borde**: ya no parecen botones deshabilitados.
- **Las casillas dicen por qué no entra una cifra** también cuando sobran decimales. Ya lo decían con la coma y con el rango.
- **Dibujar sobre un modelo muy grande va fluido.** Con 20 000 vértices, cada movimiento del ratón costaba 20–30 ms y cuesta 0,1–0,3 (hasta 2,3
  con ORTO y OSNAP). El punto al que se engancha es el mismo.

La caja del punto es 80 px más ancha, para que se lean las tres formas de escribirlo; los mensajes de la barra tienen esos 80 px menos.

## Qué cambia en el código

- Se borran de `ogr_gui` `canvas/snap_engine`, `dialogs/snap_dialog`, `widgets/status_bar` y `widgets/number_box`. `DataTipMode` también viene
  de `ogr_ui`, y `nice_step`, del núcleo.
- `canvas/snap_shapes.py` (nuevo): lo que se da al motor de enganche, que ya no lee los contornos del núcleo.
- `CanvasView.draw_reference_changed` avisa del último punto del dibujo, y la ventana lo pasa a la barra de estado.
- `file_cell`, en `widgets/number_item.py`: una celda para un número que viene de un proyecto.

## Qué se encontró

- **Guardar las formas no bastaba.** La idea de la spec era convertir los contornos una vez y guardarlos. Hecho así, cada movimiento costaba un
  20 % más que antes, porque el motor compartido lee sus puntos más despacio que los vértices del núcleo; con los propios vértices, un 11 %
  más. Lo que sobraba era mirar los 20 000: ahora recibe solo los tramos que el cursor puede alcanzar. Uno más lejos que todas las tolerancias
  no puede ganar, y el resultado no cambia.
- **La caché no hay que invalidarla.** Un arrastre, un deshacer, el agente o el terminal cambian los contornos por caminos distintos, y olvidar
  uno engancharía a un vértice que ya no está. Los vértices son inmutables: comparar las dos listas lo decide, y cuesta 0,05 ms.
- **ORTO mira lejos.** El cruce del eje con una línea puede estar a cualquier distancia del cursor, y ningún test lo veía: quitando esa
  cláusula todo seguía en verde. Ahora hay un caso con la respuesta conocida.
- **La ventana dejaba de caber en media pantalla.** La caja nueva es de ancho fijo y subía el mínimo de la ventana de 861 a 1043 px en
  castellano. Cuando falta sitio, ahora encoge (893 px).
- **Un vértice con un número no finito cerraba *Editar coordenadas*.** La celda de `ogr_ui` lo rechaza, y el diálogo no se abría justo donde
  se corrige. Ahora se ve `nan`. Si se acepta sin corregirlo, esa fila no cuenta, como cualquier otra que no sea un número.

## Tests

- `test_ogr_ui_entry_snap_v1656` (nuevo, 11): lo que se da al motor contra el motor con el modelo entero, también tras siete formas de editar;
  los puntos relativos y polares; que la barra sepa el último punto en cada momento del dibujo; y la ventana estrecha. Cinco mutaciones, cinco
  rojos.
- Diez archivos sustituían el cuadro de Qt que pide un número. Ahora sustituyen `ask_number` en la ventana que lo usa.
- `test_ogr_ui_adopted_v1654`: la lista de piezas por adoptar baja de ocho a cuatro.

## Comprobado

- 24 000 posiciones del cursor apuntadas con el motor de la 0.1.655 **antes** de cambiarlo, con y sin ORTO, OSNAP y dibujo empezado, también
  tras mover un vértice y deshacer: mismo punto, mismo tipo y mismas líneas, hasta el último bit.
- Las capturas de 36 diálogos en los dos temas, píxel a píxel contra la 0.1.655. Solo cambian el número de versión de *Acerca de* y el
  diálogo de importar DXF, que difiere entre dos corridas iguales.
- Suite entera: 8881 tests, 8879 pasan y 2 se saltan, como siempre en Windows. Comparada test a test con la 0.1.655, solo cambian los once
  nuevos y el del cuadro que pide un número, que cambia de nombre.
- El programa congelado en Windows pasa su autocomprobación. Los instaladores no se han construido.

## Lo que falta

Los pasos 4 y 5 (contornos, leyenda y gráficas) esperan a OGR-GUI.
