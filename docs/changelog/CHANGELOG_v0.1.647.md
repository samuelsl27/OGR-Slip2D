# v0.1.647 — los momentos de Ordinary con un soporte, sobre una superficie que no es un círculo

## Qué se encontró

- La ficha del factor en Interpretar da el momento resistente y el motor, y se niega si su cociente no es el factor publicado. Con
  Ordinary y un soporte activo sobre una poligonal (problema 85 del manual 02) se negaba, y los momentos existían (D571): daba 2,0759
  donde el método tiene 2,0298.
- **Era la parte normal del soporte, T_N, contada dos veces y en dos puntos.** En su camino general, Ordinary toma momentos de la normal
  del suelo sola, `N′ + u·l`, y del soporte solo la parte que va a lo largo de la base. Pero la normal que publica lleva T_N (D197).
  El resumen usaba esa normal y además la fuerza entera del soporte en su punto de aplicación.
- **La negativa tapaba casos peores.** Donde el error no llegaba al 1 % del control, los dos números salían, y eran falsos. En los modelos
  del banco con soportes, con la superficie crítica muestreada como poligonal y el soporte activo y pasivo, 53 de 62 casos cambian; el
  que más, un 0,7 %.

## Qué cambia

- `moment_summary` lee para Ordinary lo que Ordinary equilibró: la normal sin T_N, el soporte a lo largo de la base y su par. El
  cociente es ahora el factor a 1e-9, sin excepción en los 62 casos.
- `CLOSURE` sigue en el 1 %. Bishop, Spencer y GLE no cambian ni un bit: aplican la fuerza entera en su punto, con la normal entera.

Ningún factor de seguridad cambia, ni las fuerzas que publica el método.

## Tests

- `tests/test_moment_summary_ordinary_support_v1647.py`: el cociente contra el factor con soporte activo, pasivo, sin él, con agua y sismo,
  y con un muro cuyo empuje deja un par; y una poligonal que se acerca al círculo al afinar la muestra. El primer borrador de esta última
  comparaba momentos respecto de dos ejes distintos y daba un 27 % de diferencia: un par de momentos lo es respecto de un punto, y ahora
  los dos usan el mismo.
