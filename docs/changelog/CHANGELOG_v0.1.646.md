# v0.1.646 — las flechas de la dovela se distinguen en el tema claro, y el contorno exterior en el oscuro

Dos decisiones de la propietaria (2026-12-31) sobre lo que la v0.1.644 dejó fuera.

## Qué se encontró

- En el tema claro, dos flechas de la dovela seguían por debajo de 3:1 contra lo que tienen debajo: la normal (2,8) y el cortante entre
  dovelas (2,1). El cortante de la base es rojo y va sobre la superficie crítica, que también lo es: se veía la punta y no la flecha.
- El contorno exterior daba 1,2 sobre el papel oscuro. Su color por defecto, `#2c2c2c`, es la tinta del tema claro.

## Qué cambia

- **Las flechas de las fuerzas llevan su borde claro en los dos temas**, también en la imagen exportada y en la impresa. Lo demás no
  cambia en el tema claro: sin las flechas, 0 píxeles distintos.
- **El contorno exterior con su color por defecto se dibuja claro en el tema oscuro**, en la ventana principal y en Interpretar. Un color
  elegido por el usuario se respeta, y la exportación y la impresión siguen usando el oscuro sobre papel blanco. El texto de ayuda del
  color, en *Opciones de visualización*, lo dice.

El color por defecto está ahora en un solo sitio, `DEFAULT_EXTERNAL` (`ogr_gui/canvas/canvas_view.py`). Quien elija a mano ese mismo
color tendrá también la tinta del tema: el programa no puede distinguir los dos casos.

## Queda fuera

- El contorno no lleva borde: con un material muy claro, su tinta clara se distingue del papel y no tanto del terreno.
- Los demás contornos (materiales, agua, grieta) tienen colores que los identifican, y no cambian.

## Tests

- `tests/test_dark_result_strokes_v1644.py`: el borde de las flechas sobre papel blanco, con la de la base encima de la crítica; el
  contorno por defecto y el elegido, en pantalla y sobre papel; y su contraste medido en la imagen.
- `tests/test_dark_theme_v1316.py` exigía que ningún contorno cambiara con el tema. Ahora lo exige a todos menos al exterior con su color
  por defecto.

## Después de publicar: el test de las flechas fallaba en Linux

La CI de Linux salió roja en `test_each_force_is_told_from_its_edge` (run 52979290236), y era el test: el borde de la flecha está.
Contaba píxeles blancos en dos puntos del trazo. El borde asoma 1,5 px, y que un píxel caiga entero dentro depende de cómo encaje la
flecha en la rejilla de la pantalla, o sea, del tamaño que las letras de cada sistema dejan al lienzo. En Windows fallaba igual con
otros tamaños de ventana: 12 de 72 medidas.

Ahora mide qué parte del trazo tiene blanco a cada lado, a 3:1 con el rojo. En 64 tamaños de lienzo, con borde es el 29 % o más en el
peor lado, y sin borde el 0 %; el test pide el 10 %. Solo cambia el test, sin versión nueva.
