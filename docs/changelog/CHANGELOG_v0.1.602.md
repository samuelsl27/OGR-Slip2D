# OGR Slip2D v0.1.602

**La magnitud de una carga se escribe junto a la carga** (ficha D518).

## 0. Lo que se encontró

- El punto medio de una carga repartida se pasaba a la pantalla después de reiniciar la transformación del pintor, o
  sea, con la identidad: una carga en (7; 25) metros escribía «20.0 kN/m²» a 7 y 25 píxeles de la esquina, y ahí se
  quedaba al desplazar la vista.
- La carga lineal tenía el mismo fallo, que la ficha no citaba.

## 1. Qué cambia

- Una sola función (`_paint_magnitude`) escribe las dos magnitudes, y convierte el punto antes de reiniciar.
- La de la carga repartida sale por encima de la cola de sus flechas, y no sobre ellas. La de una carga hacia arriba,
  por debajo.
- El tamaño del texto sigue sin depender del zoom, y el dato emergente no cambia.

## 2. Pruebas

`tests/test_load_magnitude_v1602.py`: las dos cargas, leídas de una captura de la vista con zoom y con desplazamiento, y
que el texto no crece al ampliar. En 0.1.601 fallaban las tres. Visto además con las fuentes de Windows.
