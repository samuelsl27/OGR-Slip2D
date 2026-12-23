# OGR Slip2D v0.1.595

**El diagrama de sólido libre enseña todas las fuerzas, y su polígono (D503).** Las flechas que salían de la dovela
no se dibujaban: quedaban sus rótulos, sueltos, y la cabecera se cortaba.

## 0. Lo que se encontró

- `annotate` de matplotlib no dibuja una flecha cuya punta cae fuera de los ejes, pero sí el texto. Los ejes se
  ajustaban a la dovela y no a las flechas.
- **Faltaban fuerzas.** El recorrido equilibra también el sismo (vertical y horizontal), el agua embalsada y el
  empuje horizontal del agua. El diagrama no las dibujaba, así que lo que se veía no estaba en equilibrio.
- El dibujo estaba escrito dos veces, para dovelas y para cuñas de Sarma, con el mismo fallo en las dos.
- Con E y X de las dos caras seguidas, el polígono se pliega sobre sí mismo y no se lee. El orden es cara
  izquierda, cargas, cara derecha y base.

## 1. Qué cambia

- `ogr_gui/free_body_chart.py`, uno para dovelas y cuñas. A la izquierda, la dovela con sus fuerzas. A la derecha, el
  polígono de fuerzas a su escala, que dice si cierra o cuánto queda abierto.
- Los límites salen de todas las flechas, y los rótulos se colocan sin taparse, también al cambiar el tamaño de la
  ventana. El aviso del cierre va en su propia línea.
- `postprocess.slice_forces_drawn`: las fuerzas de una dovela, las mismas que equilibra `_march`. Nuevas en el dibujo:
  kv·W, kh·W, Pw (agua sobre la dovela) y Hw (agua horizontal).
- `WedgeArrow` pasa a llamarse `ForceArrow`. Los números y los factores no cambian.

## 2. Pruebas

`tests/test_free_body_chart_v1595.py`: en Bishop, Spencer y Corps of Engineers #2, con charca, bulón y sismo, las
fuerzas de cada dovela suman cero; toda flecha queda dentro de los ejes con su rótulo, y ninguno tapa a otro, con
cuatro tamaños de ventana. Lo mismo en cuñas de Sarma.

## 3. Anomalía por decidir (regla 6)

**La flecha U de una dovela apunta hacia fuera del suelo.** El agua empuja la base hacia dentro, en el sentido de N, y
así la dibuja el diagrama de Sarma. En las dovelas verticales está al revés desde la primera versión publicada (0.1.59). No entra en el polígono
(N es la normal total y ya la incluye; el diagrama lo dice), así que no altera ningún número. No se ha cambiado.
