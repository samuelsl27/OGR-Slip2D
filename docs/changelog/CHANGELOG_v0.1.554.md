# OGR Slip2D v0.1.554

**D491 (paquete P11).** Cuando hay Slope Limits, la cara del talud se elige entre los tramos del terreno que
cubren esos límites. En el 105 la cara era un costado del modelo, y por eso el enjambre no encontraba nada.

## 0. Lo que se encontró

- **La ficha se reproduce con 0.1.553.** En el 105 UMO salían 0 partículas válidas de 2500, con los cuatro
  métodos.
- **Tamaño, anisotropía o límites: ninguno era la causa.** Con las partículas contadas una a una, 60 de 60 caían
  antes de evaluarse porque sus extremos quedaban fuera del terreno. El marco del enjambre iba de x = 0 a 0,25.
- **Por qué.** `ogr_core.geometry.ground_surface` toma como terreno, para cada x, la arista más alta del contorno.
  - Los costados del 105 no son verticales: se desvían 0,1 m en 354 m, porque así vienen las coordenadas del
    original. Por eso entran en el perfil como terreno.
  - Con 89,98°, son los tramos más empinados del perfil. `slope_face` elegía el costado izquierdo como cara del
    talud, y el marco se construía sobre él.
- **Los Slope Limits de la referencia los dejan fuera.** Van de 0,09995 a 699,625, las dos esquinas de la
  coronación.
- **Visto de paso, sin tocar (regla 6).**
  - **Núcleo:** que `ground_surface` cuente como terreno un costado casi vertical también afecta a las cuerdas de
    los círculos (un círculo que corta ese costado «aflora»). Se pide a OGR-Core por traspaso
    (`referencias/_traspaso_ogr-core_0.1.554/`).
  - **Marco del talud:** con superficies ya válidas, el 105 queda lejos de la referencia. Slope y PSO construyen el marco
    alrededor de la cara más empinada, que en el 105 es un solo banco de 33 m (332–366). La superficie de la referencia
    recorre el talud entero, de x = 131 a 654. Los límites filtran, pero no deciden dónde se genera (el conversor
    ya lo avisaba para Slope). Candidata a ficha.

## 1. El cambio

- `ogr_slip2d/failure_direction.py`: `steepest_face_index` y `slope_face` reciben `limits`. Con límites, solo
  cuentan como cara los tramos que se solapan con la envolvente de las ventanas en una longitud positiva
  (tolerancia de 1e-9 del ancho del perfil). Si ningún tramo se solapa, se usa el perfil entero, como antes.
- Los cinco lectores pasan sus límites, así que siguen de acuerdo en una sola cara: Path, Block sin objetos y SA
  directamente, y Slope y PSO a través de `slope_frame`.

## 2. Medido

**Modelos del 02 cuya cara cambia** (68 con límites y búsqueda que lee la cara): 034, 046 stage 1 y 2, 077
`modelo_path` (bloque con objeto, que no lee la cara) y 105 (los cuatro). En los tres primeros la cara antigua
caía fuera de los límites: el costado del 034 (como en el 105) y la cara de la izquierda en el 046.

A/B con Spencer y la búsqueda de cada `.ogr`:

| Modelo | 0.1.553 | 0.1.554 | Referencia |
|---|---|---|---|
| 034 block | 0 válidas | 876 válidas, 2,9001 | 2,38397 |
| 046 stage 1 path | 0 de 100 000 | 5000 válidas, 2,7593 | 2,52957 |
| 046 stage 2 path | 14,9638 (+120 %) | 8,5599 (+26 %) | 6,79643 |
| 105 UMO PSO | 0 de 2500 | 2063 válidas, 2,6423 | 1,07612 |

Los tres que antes no tenían dato ahora lo tienen, y ninguno empeora. Ninguno queda todavía dentro de ±1 %.

## 3. Test

`tests/test_face_within_limits_v1554.py`. Es una invariancia: el mismo talud con costados verticales y con
costados que se desvían 1e-3 de la altura da la misma cara y el mismo marco una vez que los límites son las
esquinas de la coronación, y el enjambre encuentra superficies. Sin límites no cambia nada. Sin el cambio fallan
los cuatro. Los 825 tests de las búsquedas que leen la cara y los 255 que usan el enjambre siguen en verde.
