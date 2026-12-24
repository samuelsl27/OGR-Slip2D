# v0.1.606 — El motivo de que no haya línea de empujes es el del método (D509)

## Lo que se encontró

Con Sarma, la entrada *Línea de empujes* sale en gris y su dato emergente
decía que la línea «solo está definida para los métodos que resuelven las
fuerzas entre dovelas». Sarma las resuelve: el panel de la cuña las enseña. Lo
que no da es dónde actúan, porque equilibra fuerzas y no momentos.

El motivo verdadero estaba escrito desde v0.1.467, pero solo lo decía el
dibujo de la línea, y una entrada en gris no deja llegar hasta él.

De paso, a la lista de métodos del texto genérico le faltaba Janbu
generalizado, que tiene línea de empujes desde v0.1.586.

## Qué cambia

- `InterpretWindow._why_no_thrust_line(método)` es la única fuente del motivo.
  La usan la entrada del menú y la barra de estado.
- El texto genérico nombra también Janbu generalizado.

## Pruebas

`tests/test_no_thrust_line_reason_v1606.py`: Sarma, Bishop y Spencer. Los dos
primeros fallaban con el código anterior.

## Lo que queda

El motivo de Sarma es largo y se corta en la barra de estado de una ventana
estrecha (D519, abierta). El dato emergente lo enseña entero.
