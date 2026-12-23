# OGR Slip2D v0.1.598

**En el diagrama de sólido libre, la flecha U de una dovela apunta hacia dentro del suelo.** Es la anomalía que la
0.1.595 dejó por decidir; se corrige con el visto bueno del titular (2026-12-23).

## 0. Lo que se encontró

- El agua intersticial empuja la base de la dovela desde abajo, en el sentido de N. La flecha salía al revés desde la
  primera versión publicada (0.1.59), mientras que el diagrama de las cuñas de Sarma la dibujaba bien.
- Salía además de un punto a la altura del centro de la base, y no de la base misma cuando está inclinada.

## 1. Qué cambia

Solo el dibujo: U va hacia dentro y sale de la base, junto a N. Su valor no cambia, y sigue fuera del polígono porque N
es la normal total y ya la incluye. Los factores de seguridad no cambian.

## 2. Pruebas

`tests/test_free_body_chart_v1595.py`: U es u·l según la normal interior de la base, y sale de un punto de la base.
