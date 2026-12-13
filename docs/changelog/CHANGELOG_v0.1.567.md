# OGR Slip2D v0.1.567

**D491: la Slope Search y el enjambre de partículas sortean sus dos puntos dentro de los Slope Limits.**
Sin límites declarados, sortean en todo el terreno. Así describe la referencia su Slope Search. Hasta
0.1.566 los dos puntos salían de dos ventanas medidas sobre el tramo más empinado del terreno (la cara):
desde 0,8 de su anchura más allá del pie hasta 1,5 más allá de la coronación. Solo con un Focus Tangent
se extendían a los límites (D483, 0.1.555). Ahora las dos ventanas conservan el reparto entre lado del
pie y lado de la coronación que marca la cara, y llegan a los límites. Interruptor de módulo para el A/B:
`ogr_slip2d.search.FRAME_SPANS_SLOPE_LIMITS`.

## 0. Lo que se encontró

- **El 105 del banco.** Es un talud en bermas con Slope Limits de x = 0,1 a 699,6. La berma más empinada
  mide 33 m de ancho y fijaba las ventanas en 282…392. La superficie crítica de la referencia aflora en
  x = 77 y 679, y el enjambre no podía dibujarla: daba Spencer 2,64 frente a 1,08. Con el marco sobre
  los límites da Bishop 0,989, Janbu 0,953, Spencer 1,085 y GLE 1,038. La referencia da 0,968, 0,932,
  1,076 y 1,021. Lo que queda (+0,9…+2,2 %) es lo que ya se medía sobre la superficie de la referencia
  por la lectura de la anisotropía, D488. D491 sigue abierta hasta que entre D488, como se decidió.
- **A/B del banco antes del cambio** (sonda con el marco cambiado desde fuera, búsqueda en serie). Se
  midieron los 11 modelos con enjambre:
  - 02: 105 umo y mmo, 103 en tres variantes y 104 en tres;
  - 04: 001, 005 y 005 correlado.

  Solo se mueve el 105. Los demás quedan dentro de ±0,06 %. El que más, el 103 en la variante 1.6, pasa
  de 1,3148 a 1,3150. La Slope Search sin foco no aparece en el banco: su único modelo, el 077, lleva
  Focus Tangent y ya tenía el marco ancho.
- **El precio: el mismo presupuesto en un espacio mayor.** En el talud de `test_block_search_v117`
  (12 m, 31°), el enjambre por defecto (50 × 50) con semilla 1 pasa de 1,1059 a 1,1222 (+1,5 %). Con las
  semillas 2 y 3 se mueve ±0,1 %, y la Slope Search otro tanto. Un enjambre de 8 × 6, como el de un test,
  pasa de 1,121 a 1,284. Donde la crítica es un deslizamiento de la cara, el marco ancho muestrea menos
  cerca de ella. La propietaria lo vio con el A/B y eligió adoptarlo en las dos búsquedas
  (2026-12-13).
- **Tres tests fijaban el marco viejo, y ninguno es de validación.** Los de la Ej. 1, ACADS y los casos
  publicados siguen en verde. Los tres se reescriben con su porqué:
  - `test_face_within_limits_v1554`: el invariante (la cara es la misma con los laterales rectos o
    desviados) se queda en lo que la cara decide, es decir, el reparto, el sentido y el ángulo. Los
    extremos de las ventanas son ahora los límites y difieren en la propia desviación, así que se
    comprueban aparte.
  - `test_focus_all_searches_v1129`: el enjambre no alcanzaba una tangente a y = −5 con tolerancia 2 m.
    Ahora sí la alcanza, y el corte está en 0,5 m. Superficies válidas con tolerancia 0,5 / 1 / 2 / 5:
    antes 0 / 0 / 0 / 56, ahora 0 / 13 / 22 / 25.
  - `test_slice_store_searches_v1410`: contaba que todas las evaluaciones menos una salen al disco. Pero
    una candidata repetida guarda otra vez su resultado (D377, 0.1.426), y con el marco ancho el
    enjambre de ese archivo vuelve cuatro veces a su mejor. Ahora se comprueba que lo que no sale al
    disco es la crítica.

## 1. Qué cambia

- `ogr_slip2d/search.py`:
  - `slope_frame` aplica `SlopeFrame.spanning` a los límites (al terreno sin ellos) cuando
    `FRAME_SPANS_SLOPE_LIMITS` está activado, que es el valor por defecto;
  - la llamada del Focus Tangent en `SlopeSearch._run` se queda: aplicada dos veces da el mismo marco,
    y con el interruptor apagado devuelve 0.1.566.
- `ogr_slip2d/particle_swarm.py` no cambia: lee el mismo `slope_frame`.

## 2. Validación

`tests/test_slope_frame_limits_v1567.py` (6 casos, ~7 s). La referencia es un camino ya validado: la
Grid Search, que no usa el marco, sobre el mismo modelo. El modelo es un talud de arcilla sin drenaje
(φ = 0, c = 150 kPa) con cuatro bermas de 10 m. Los deslizamientos de berma son estables (≈ 3,9) y la
crítica es un círculo profundo por todo el talud: 1,2986 según la rejilla, de x = 2,7 a 147,8.

- Con el marco sobre los límites, la Slope Search llega al mínimo de la rejilla con un error menor del
  0,5 %, y el enjambre de 30 × 20, por debajo del 10 %. Los dos afloran fuera de las ventanas de la
  cara.
- Con el interruptor apagado, los dos se quedan en el deslizamiento de berma (> 2 × el mínimo).
- Las ventanas son el terreno sin límites y los límites con ellos, y el reparto es el de la cara.

Mutante: con `FRAME_SPANS_SLOPE_LIMITS = False`, los cuatro casos que no lo apagan a propósito fallan.

## 3. Visto de paso

- Con el interruptor apagado, la Slope Search con semilla 1 llegó a 1,420 en el modelo del test. Un
  círculo que pasa por dos puntos de las ventanas de la cara puede reaparecer lejos, y su paseo de
  refinamiento encontró uno. Con las semillas 2 y 3 se queda en 3,87. El test usa la semilla 2 y lo dice.
