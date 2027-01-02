# v0.1.659 — `ogr-gui` v0.2.14: el enganche y la caja del punto, sin añadidos de aquí

Las dos medidas que la 0.1.656 resolvió de este lado están ahora en `ogr_ui`, a petición nuestra. Aquí se quitan. Ningún resultado cambia.

## Qué cambia para quien lo usa

Nada que se vea: engancha en los mismos puntos y la ventana sigue cabiendo en media pantalla.

## Qué cambia en el código

- `canvas/snap_shapes.py` ya no parte los contornos ni busca los tramos cercanos al cursor: eso lo hace el motor. Solo guarda la forma de cada
  contorno mientras sus vértices sean los mismos. Desaparecen `reach_of` y `near`, y queda `of`.
- `main_window.py` ya no toca el ancho de la caja de *Introducir X,Y*, que cede sola cuando falta sitio.

## Qué se encontró

- **Los recuadros de aquí eran justos, sin margen.** El extremo calculado de un tramo largo puede caer fuera del recuadro por el último bit, y
  entonces no se veía un punto que sí entraba. Lo encontró la sesión de OGR-GUI al llevárselo; los suyos llevan margen. En 24 000 posiciones no
  aparece ni una vez.
- **Lo que hace barato un movimiento ha cambiado de sitio, y el test también.** Antes se contaban los vértices que recibía el motor. Ahora los
  recibe todos, y lo que importa es darle **el mismo objeto**: la primera vez lo mide entero. El test nuevo lo pide para un contorno intacto,
  y pide uno nuevo solo para el que se edita.

## Tests

- `test_ogr_ui_entry_snap_v1656`: el de los pocos tramos se cambia por el de la forma conservada; los demás siguen, también el de las siete
  formas de editar.

## Comprobado

- Las 24 000 posiciones del cursor apuntadas con el motor de la 0.1.655: las mismas respuestas hasta el último bit.
- Con 20 000 vértices, cada movimiento cuesta alrededor de 0,1 ms, también con ORTO y OSNAP. El primero, unos 20 ms.
- Dos mutaciones, dos rojos: guardar la forma de un contorno editado, y hacerla nueva en cada movimiento.
- La ventana más estrecha en castellano, sin pantalla: 886 px (893 en la 0.1.658).
- Suite entera: 8892 tests, 8890 pasan y 2 se saltan, como siempre en Windows. Comparada test a test con la 0.1.658, solo cambian los cuatro
  del enganche.
- El programa congelado en Windows pasa su autocomprobación. Los instaladores no se han construido.
