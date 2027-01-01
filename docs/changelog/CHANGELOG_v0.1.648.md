# v0.1.648 — una sola fuente para las fuerzas entre dovelas

## Qué se encontró

- La línea de empuje, el diagrama de cuerpo libre y las flechas de la dovela elegida **no dibujaban las fuerzas del método** (D569).
  Volvían a resolver las dovelas con las razones X/E publicadas, multiplicadas por un factor *k* que se buscaba hasta que el extremo
  cerrase, y con el signo que mejor cerrase. Ese cierre tiene varias raíces, y en una superficie plana los dos signos cierran igual. En
  el problema 59 del manual 02, con Janbu generalizado, la primera cara salía con −15 841 kN/m donde el método tiene 1 075.
- El panel de dovela sí las daba bien: desde 0.1.624 suma las N y las T publicadas desde el extremo libre. Así que la misma cara tenía dos
  fuerzas, una en la tabla y otra en el dibujo.
- Las flechas del lienzo no estaban en la ficha; leen el mismo estado, y se arreglan con él.
- Donde la suma no cierra, el panel lo decía y el dibujo no: ponía un estado que no era del método, y en la línea de empuje la nota
  «método solo de momentos» también para Spencer.

## Qué cambia

- `compute_interslice_state` toma E y X de la suma del panel, N la publicada y S la resistencia entre el factor. El cálculo de *k* y el
  del signo se han quitado. Las alturas salen del mismo equilibrio de momentos de siempre.
- Si la suma deja en el extremo más de un 5 % de la E mayor, no se dibuja nada y se dice por qué, con el motivo del panel (decisión de la
  propietaria). El cuerpo libre lo dice antes de pedir el número de dovela. Por debajo del 5 %, lo que queda abre el polígono de la última
  dovela, y por encima del 2 % la nota dice que es de la iteración del método.
- Bishop, Ordinary, Janbu simplificado y corregido, que no resuelven esas fuerzas, siguen con la marcha de antes. Sarma no cambia.

Ningún factor de seguridad cambia.

## Lo que se midió

- Los modelos del manual 02 con rejillas reducidas, antes y después: 1848 superficies críticas con fuerzas, 23 con más de un 5 % entre el
  dibujo y el panel antes, **ninguna** ahora. Los 3210 factores, idénticos.
- 29 críticas se quedan sin dibujo. Casi todas son de un solo problema, el 70, y por otra causa, que se cuenta abajo.
- En el problema 1, con Spencer, la línea de empuje se mueve como mucho 1,6 cm, en la última cara, donde la fuerza casi es cero. Es la
  tolerancia del método: con 1e-6 quedan 0,1 mm y con 1e-10, 4e-9 m.

## Una anomalía que queda abierta (D581)

- En el problema 70, un talud sumergido, Corps of Engineers #1, Lowe-Karafiath y Janbu generalizado publican como críticas, y convergidas,
  superficies con factores de 0,65 a 2,08 donde Spencer da en esas mismas entre 2,4 y 3,9. El método las resuelve **deslizando cuesta
  arriba**: prueba los dos sentidos de la recursión y se queda con el primero que tenga raíz, y ahí el bueno no tiene ninguna. La resistencia
  que publica va al revés que la que usó, y por eso la suma no cierra.
- La primera explicación fue otra y era falsa: que la raíz era un salto del residuo al entrar una dovela en resistencia cero. El residuo
  es continuo y llega a cero; lo que estaba cambiado era el sentido.
- No se corrige aquí, porque mueve factores.

## Tests

- `tests/test_interslice_one_source_v1648.py`: las fuerzas entre dovelas impresas en la EM 1110-2-1902 (figuras G-7a y G-9), leídas del
  estado que se dibuja; en seis métodos, cinco superficies y tres modelos, cada cara con la fuerza del panel y cada dovela en equilibrio; y
  una cuña que no cierra, con el mismo motivo en el panel, la línea y el cuerpo libre.
- Siete archivos fijaban el estado antiguo y cambian:
  - `test_free_body_chart_v1595`: la última dovela puede dejar hasta un 1 % (0,64 kN/m de 368 con Spencer; antes, cero por el ajuste de *k*).
  - `test_interslice_support_v1221`: el cierre pasa de 1e-6 a 5e-3 (se miden entre 5e-4 y 1e-3), y N es ahora la publicada, a 1e-12.
  - `test_interslice_thrust_v1222`, `test_tension_zero_strength_v1560` y `v1562`: prueban la marcha llamándola, porque el dibujo ya no la usa.
  - `test_postprocess_v122`: la cuña degenerada ya no tiene estado: lo que publica Spencer deja 378,9 de 4424,1 kN/m, un 8,6 %.
  - `test_thrust_outside_v1596`: el momento de la masa cuenta lo que queda en la última dovela.
