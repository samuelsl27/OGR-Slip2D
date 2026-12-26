# v0.1.620 — *Definir soporte* conserva los valores de cada tipo (D568)

Con dos tipos en la lista, lo que se editaba en uno (una capacidad de 77,5) se
perdía al seleccionar el otro: al volver enseñaba 200, y Aceptar guardaba 200, sin
aviso. *Definir materiales* tuvo el mismo defecto hasta 0.1.60.

## Qué se encontró, que era peor

**Borrar un tipo que no fuera el último cambiaba los valores de otro.** Con tres
tipos de 10, 20 y 30 kN, borrar el primero y aceptar dejaba 30 y 30: una capacidad
que nadie había escrito, en un tipo que nadie había tocado, y sin aviso. De los
nueve casos medidos (borrar cada fila de listas de 2, 3 y 4), salían mal seis.

`QListWidget.takeItem` mueve la fila actual **antes** de quitar el elemento, y la
fila ya se había quitado de `_rows`. El editor cargaba entonces la siguiente a la
que tocaba. Después, la fila actual ya tenía el número bueno, así que no llegaba
otro aviso para corregirlo, y Aceptar guardaba lo del editor en la fila
equivocada. Quien haya borrado tipos de soporte con una versión anterior debería
**revisar los valores del que iba detrás**.

Es la misma causa que D568: el editor no sabía de qué fila era lo que enseñaba.

## Corregido

- `_current_row` dice qué fila tiene el editor. Al cambiar de fila se guarda la
  que se deja.
- Al borrar, la fila que se va no se guarda, y el editor se carga cuando la lista
  ya está como queda.
- Una tabla de puntos que el usuario vacía sigue vacía al volver a su tipo. Salía
  otra vez con las filas por defecto.

No cambia la identidad de cada tipo (D66), ni sus números por pasar por él
(D559), ni lo que hace Cancelar.

## Tests

`tests/test_support_rows_kept_v1620.py`: volver, aceptar desde otro tipo, añadir y
duplicar tras editar, borrar cada fila, Cancelar, y pasar por las nueve clases sin
que cambie un bit.
