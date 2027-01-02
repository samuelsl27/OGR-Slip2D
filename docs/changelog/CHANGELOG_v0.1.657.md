# v0.1.657 — los contornos de Interpretar son los de `ogr_ui`

Cuarto paso de la spec 014, con `ogr-gui` v0.2.13, que trae lo que se le había pedido. Ningún resultado cambia: no se ha tocado el motor.

## Qué cambia para quien lo usa

- ***Opciones de contorno* tiene más opciones**, en dos columnas: cinco paletas nuevas (Turbo, Magma, Plasma, Cividis y Batlow), el intervalo
  dado por su tamaño y no solo por su número, y una tabla de colores propia.
- **El rango que no se toca no se redondea.** Aceptar el diálogo dejaba el mínimo y el máximo con cuatro decimales.
- **Lo que se dibujaba sigue igual**: el factor, el Ky, el desplazamiento de Newmark, los campos del agua y el del usuario salen con los mismos
  colores y el mismo rango.
- ***Opciones de leyenda*** enseña el número de intervalos y no deja cambiarlo cuando se han dado por su tamaño. Dice por qué.

## Qué cambia en el código

- `ogr_gui/contours.py` y su diálogo se borran. Lo que es de este programa queda en `ogr_gui/contour_fields.py`: los campos, la escala de la
  que parte cada uno, los motivos de lo que no se ofrece y el dato de usuario. `options_dialog` abre el diálogo de `ogr_ui` con todo eso.
- *0 a 6* en gris en una corrida de Ky o de Newmark es ahora un dato (`RangePreset.not_for`), y el diálogo lo mira también al cambiar de campo.
- Los cuatro mensajes del núcleo que aquí se escribían con «» ya los dice así `ogr_ui`: salen del diccionario. Solo quedan dos textos propios
  distintos de los suyos.

## Qué se encontró

- ***Opciones de leyenda* habría dejado de funcionar a medias.** Con los intervalos dados por su tamaño, su número se vuelve a calcular cada
  vez, y el que se escribiera allí se perdía sin decirlo (regla 7). Además su casilla llega a 40: con 70 intervalos habría enseñado 40.
- **El nombre de un campo se traduce, y la expresión del usuario es el nombre de su campo.** Hoy ninguna clave del diccionario es una
  expresión que se pueda escribir, pero nada lo garantizaba. La expresión se pone ahora tal cual, y un test mete una clave igual para verlo.
- **El censo de diálogos perdía este sin avisar.** Busca los de `ogr_gui.dialogs`, y al mudarse dejaba de medirse. Está puesto por su nombre.

## Tests

- `test_contours_of_ogr_ui_v1657` (nuevo, 10): las opciones nuevas mueven el dibujo y la leyenda, en los centros y en el agua; la leyenda y los
  contornos dicen el mismo número; lo que el usuario escribe no se traduce; y todo lo que este programa le da al diálogo tiene su español.
- Ocho archivos de contornos piden lo mismo que antes al diálogo nuevo. Cambia cómo se le pregunta: los botones de rango van en una lista, el
  tamaño del intervalo es una casilla y hay una paleta más, la tabla propia.
- Seis mutaciones, seis rojos.

## Comprobado

- 152 capturas de Interpretar contra la 0.1.656, píxel a píxel y en los dos temas: el factor, el Ky, el Newmark, los tres campos del agua y el
  del usuario, en cada modo, con el rango automático y con uno escrito; la leyenda en las cuatro esquinas y la impresa. Son iguales, salvo un
  mensaje de la barra de estado que se borra solo a los pocos segundos y salió en unas sí y en otras no.
- El diálogo mide 712 × 678 en castellano en los dos temas: cabe en 1366 × 728.
- Suite entera: 8891 tests, 8889 pasan y 2 se saltan, como siempre en Windows. Comparada test a test con la 0.1.656, solo cambian los diez
  nuevos. La primera corrida salió en rojo por uno: el test nuevo usa el modelo que calcula otro archivo, y no lo había declarado.
- El programa congelado en Windows pasa su autocomprobación. Los instaladores no se han construido.

## Lo que falta

El paso 5: la leyenda y las gráficas.
