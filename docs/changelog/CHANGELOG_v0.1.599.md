# OGR Slip2D v0.1.599

**Dos casos en los que una casilla numérica no tomaba lo que se tecleaba, o guardaba más de lo que enseñaba.** Los
encontró OGR-GUI al llevarse la casilla a su 0.2.8, y se han reproducido aquí en la 0.1.598.

## 0. Lo que se encontró

- **Un rango entero negativo.** Entre −0,5 y −0,01, «-0.02» acababa en −0,2: el signo se leía del valor, y como
  −0,0 ≥ 0 es cierto, «-0» se comparaba con el máximo y el cero se rechazaba. No se ha encontrado en el programa ninguna
  casilla con un máximo negativo escrito en el código, así que hoy no parece que afectara a nadie.
- **Un decimal de más en un número grande.** Con 3 decimales, «123456789.0001» se veía como «123456789.000» y valía
  123456789,0001: la tolerancia era relativa al número.

## 1. Qué cambia

En `ogr_gui/widgets/number_box.py`, el signo es el que está escrito, y un número solo entra si es exactamente el que se
enseña con los decimales de la casilla. Ningún cálculo cambia.

## 2. Pruebas

`tests/test_number_box_v1592.py`: un test por caso; los dos fallaban en la 0.1.598.

## 3. Núcleo

Sigue fijado `ogr-core` v0.2.33. La v0.2.34, con D510 y D506, se fija en una versión aparte, la 0.1.600.
