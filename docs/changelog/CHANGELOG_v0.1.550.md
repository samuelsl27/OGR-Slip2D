# OGR Slip2D v0.1.550

**D479 (paquete P11).** Un círculo cuyo punto más bajo toca el suelo del contorno exterior deja de rechazarse como
−103. La tangencia se lee como contacto, no como corte, sea cual sea el dibujo del contorno.

## 0. Lo que se encontró

- **La ficha se reproduce con 0.1.549.** El círculo publicado del 77, (1037,847; 710,959) R 583,959, tiene su punto
  más bajo en y = 127,000, que es exactamente el suelo. `GridSearch.evaluate_circle` devolvía None con Bishop y con
  Spencer.
- **No era la intersección con el terreno.** `candidate_chords` daba la cuerda (588,50; 1187,14) sin problema. Quien
  la tiraba era `leaves_soil_region`: la ecuación del círculo con la arista del suelo tiene una raíz **doble** en
  x = 1037,8. Esa raíz cae dentro de la cuerda, sobre el arco inferior y fuera del terreno, así que contaba como
  salida por el suelo (−103).
- **Por qué dependía del dibujo.** Con una raíz doble, el signo del discriminante es redondeo. Con el contorno
  anterior (pie en 1241) salía negativo y el círculo pasaba. Con el del original (pie en 1240,5) salía cero o
  positivo y el círculo se rechazaba. El mismo círculo tenía o no tenía factor según la geometría que rodeaba al
  punto de contacto, no según el contacto mismo.

## 1. El cambio

`ogr_slip2d/surface.py`, `leaves_soil_region`: si la cuerda que el círculo corta sobre la recta de la arista
(`sqrt(disc) / sqrt(a)`) no pasa de la tolerancia que la función ya usa, `1e-6 · max(cuerda, R)`, es una tangencia
y se ignora. Esa tolerancia es relativa y no depende de las unidades. Un descenso real bajo el suelo de
profundidad d corta una cuerda de 2·sqrt(2Rd). En el 77, la tolerancia equivale a un descenso de 7e-11 ft.

## 2. Medido

Círculo publicado del 77 con el contorno del original:

| | 25 dovelas | 50 dovelas | Referencia |
|---|---|---|---|
| Bishop | 1,584156 | 1,582756 | 1,5843 |
| Spencer | 1,651425 | 1,649712 | 1,6587 |

El mismo círculo, subido 1e-6·R, da lo mismo hasta la sexta cifra. Bajado un 1 % de R, sigue rechazado como −103.

## 3. Test

`tests/test_tangent_floor_v1550.py`, sobre el talud de demostración (suelo y = 0), con círculos centrados en x = 25
y cy = R para R entre 18 y 24:

- la identidad de continuidad: el factor del círculo tangente es el límite del mismo círculo subido ε;
- un descenso de 1e-6·R sigue saliendo como −103.

Sin el cambio fallan dos de los cuatro. Los tests de contención vecinos (`left_soil_refusal`, `disjoint_masses`,
`surface_purity`, `drawdown_methods`, `composite`: 108) siguen en verde y sin moverse.

## 4. Pendiente

- En el banco: `correr_todo.py 77 --forzar`, la comparativa y el cierre de D479.
