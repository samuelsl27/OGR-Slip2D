# OGR Slip2D v0.1.596

**La línea de empuje se marca donde sale de la masa, y se dice por qué (D504).** En Corps of Engineers #2 bajaba de la
superficie de deslizamiento en caras con mucho empuje, dibujada igual que el resto, y parecía un error del cálculo.

## 0. Lo que se encontró

La ficha dejaba abierto si era un fallo del recorrido o del método. **Es del método.** Medido en el talud de ejemplo
sin soportes (25 dovelas):

- La altura de cada cara se volvió a calcular por otro camino, con los momentos de todo lo que hay a su lado de la masa
  en una sola suma. Coincide con la publicada hasta el redondeo. El recorrido es correcto.
- Lo que cambia es el momento que le falta a la masa entera, como fracción de E máximo por la altura:

  | Método | Momento sin equilibrar | Caras fuera (de 24) |
  |---|---|---|
  | Spencer | 0,04 | 3 |
  | Lowe-Karafiath | 0,27 | 6 |
  | Corps of Engineers #2 | 0,67 | 9 |

- El recorrido desde los dos extremos (0.1.222) deja ese momento, a medias, en las dos dovelas vecinas de la central. Las
  demás están en equilibrio, y por eso las caras 5–11 de Corps 2 salen lejos del centro: es donde las pone el
  equilibrio de su lado con las fuerzas de ese método. La hipótesis de que el salto del centro era el fallo no se
  sostuvo: el salto es la consecuencia.
- Duncan, Wright y Brandon (2014) lo dicen así:
  - los métodos de equilibrio de fuerzas calculan las fuerzas entre dovelas «pero no su posición» (p. 236), que solo es
    incógnita de los completos (tabla 6.2, pp. 106-107);
  - que la línea salga de la dovela es una de las tres formas en que aparece la tracción (p. 235). Es lo que pasa en las
    caras 3–5, junto a la coronación, con todos los métodos.
- Bishop deja 15 caras fuera por lo mismo, y además no cierra en fuerzas. Interpretar no ofrece su línea; el diagrama de
  sólido libre sí usa sus alturas.

## 1. Qué cambia

- `postprocess.thrust_outside` y `thrust_line_pieces`: qué caras quedan fuera, y la línea cortada donde cruza la base o
  el techo de la dovela.
- En el lienzo, a rayas dentro de la masa, como antes, y de puntos fuera. La barra de estado dice en cuántas caras y
  por qué: tracción en Spencer y GLE; en los demás, que el método no da dónde actúan esas fuerzas.
- El diagrama de sólido libre lo dice cuando Z_L o Z_R quedan fuera de la dovela.
- No cambian las alturas, los factores de seguridad ni `thrust_is_admissible` (D155).

## 2. Pruebas

`tests/test_thrust_outside_v1596.py`: la altura de cada cara contra el equilibrio de todo su lado, el momento que falta
en cada método, y que lo marcado es lo que está fuera de la masa y nada más.
