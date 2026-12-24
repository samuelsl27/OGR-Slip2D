# OGR Slip2D v0.1.601

**La letra W, P o D de una superficie de agua sale dentro de su círculo** (ficha D521).

## 0. Lo que se encontró

- La letra se centraba sumando a su posición, que está en metros, medio alto del texto en píxeles dividido por
  `max(1, m22)`. El lienzo invierte el eje y, así que `m22` es negativo y el divisor valía siempre 1: en el talud de
  ejemplo la «W» bajaba 15 m y salía por debajo del modelo.
- Aunque el divisor hubiera sido el zoom, habría fallado igual: la rueda cambia el zoom sin volver a dibujar la escena.
- Esa letra caída agrandaba además el recuadro de *Exportar imagen* (se trata con D512, en 0.1.603).

## 1. Qué cambia

La letra se centra con la transformación propia del ítem, que va en píxeles porque el ítem ignora la de la vista. El
círculo, su tamaño, su color y la convención W/P/D no cambian. Interpretar usa el mismo lienzo, así que queda igual.

## 2. Pruebas

`tests/test_water_letter_v1601.py`: las tres letras, a menos de un píxel del centro de su círculo a tres zooms, y tras
ampliar sin redibujar. En 0.1.600 fallaban las dos pruebas (119 px de desvío).
