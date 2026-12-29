# OGR Slip2D v0.1.555

**D483 (paquete P11).** Con un Focus Tangent, la Slope Search construye sus círculos ya tangentes a la recta. Antes
los sorteaba con el ángulo inicial en el pie y se quedaba con los pocos que caían dentro de la tolerancia del foco.
El 78, casos 1b, 2b y 3b, queda ahora dentro de ±0,1 % de la referencia; antes estaba entre +28 % y +57 %.

## 0. Lo que se encontró

- **La ficha se reproduce con 0.1.554.** En el 78 1b, 2282 de 2810 círculos quedaban eliminados por el foco, 128
  eran válidos y el resultado era 1,458 (referencia 1,1405).
- **La referencia lo documenta** (ayuda de Slope Search, Focus Search y Focus Tangent):
  - con un objeto de foco, la Slope Search *no* usa el Initial Angle at Toe para generar superficies;
  - el Focus Tangent genera círculos tangentes a la recta *infinita* que contiene el segmento dibujado;
  - los dos puntos de la Slope Search se generan dentro de los Slope Limits.
- **Generar tangentes no bastaba.** Con solo la construcción, salían 0 válidas de 5000. El crítico de la referencia en el
  1b aflora en x = 36,8 y 211. El marco de OGR, centrado en la cara, sorteaba el pie en [58, 114] y la coronación
  en [114, 190]. Un círculo tangente a y = 0,1 con el centro por encima de los dos puntos necesita unos 142 m entre
  sus extremos (desde y = 30 hasta y = 80), y en ese marco no cabía ninguno. Con los puntos sorteados en los
  límites, que sin declarar son todo el terreno, cuadra.
- **Visto de paso, sin tocar (regla 6):**
  - **Marco general.** El marco ancho solo se usa con foco tangente, porque la ficha no permite mover las Slope sin
    foco. Pero la referencia documenta los Slope Limits como el lugar donde se generan los puntos en *toda* Slope
    Search. Es la misma causa que aleja el 105 (enjambre) en D491. Candidata a ficha.
  - **Foco de punto (78 1a, 2a y 3a).** Sigue filtrando. Bishop queda en +0,02/+0,05 %, pero Spencer da −2,1 % en
    los tres, con el mismo círculo por el punto, así que no parece un problema de generación. Candidata a ficha.

## 1. El cambio

`ogr_slip2d/search.py`, `SlopeSearch`:

- `_circle_two_points_tangent_line`: el círculo que pasa por dos puntos y es tangente a una recta (problema PPL de
  Apolonio), en forma cerrada. El centre va sobre la mediatriz de la cuerda, `C(t) = M + t u`. La tangencia,
  `a + b t = sqrt(h² + t²)`, se reduce a `(b² − 1) t² + 2ab t + (a² − h²) = 0`. Se conservan las raíces con el
  centro del lado de los puntos y por encima de ambos, y con el punto de contacto sobre el arco entre ellos. Si
  hay dos, la menor.
- Con **un único** Focus Tangent activo:
  - los dos puntos se sortean sobre los límites. El corte entre pie y coronación es el mismo del marco
    (`SlopeFrame.spanning`);
  - el círculo se construye tangente, sin ángulo inicial;
  - el paseo de refinado pone en cada paso el radio igual a la distancia del centro a la recta, para no salirse
    de la restricción.
- Con dos tangentes, o con otro tipo de foco, se mantiene el filtro.
- El interruptor `SLOPE_TANGENT_GENERATES` permite el A/B.

## 2. Medido (78, originales de la referencia, 5000 superficies)

| Caso | Método | 0.1.554 | 0.1.555 | Válidas 0.1.555 | Referencia |
|---|---|---|---|---|---|
| 1b | Bishop | 1,4580 (+27,8 %) | 1,14054 (−0,00 %) | 2635 | 1,14054 |
| 1b | Spencer | 1,4906 (+31,1 %) | 1,13829 (+0,10 %) | 1968 | 1,13718 |
| 2b | Bishop | 1,5444 (+36,7 %) | 1,12975 (−0,00 %) | 2288 | 1,12977 |
| 2b | Spencer | 1,7717 (+57,0 %) | 1,12845 (−0,03 %) | 1978 | 1,12878 |
| 3b | Bishop | 1,5757 (+40,1 %) | 1,12460 (−0,01 %) | 1217 | 1,1247 |
| 3b | Spencer | 1,7445 (+55,3 %) | 1,12265 (−0,08 %) | 1032 | 1,12357 |

En ningún caso quedan superficies para el filtro (0 eliminadas por el foco). Las inválidas son sobre todo pares de
puntos sin círculo tangente admisible: en el 3b la mayoría, porque el talud es más alto. Por eso no se cumple «la
mayoría de las superficies son válidas» del criterio, aunque sí el ±1 %.

## 3. Test

`tests/test_slope_tangent_focus_v1555.py`, con la geometría del 1b:

- identidades geométricas: la construcción pasa por los dos puntos y es tangente a 1e-9·R, y devuelve None cuando
  la recta separa los puntos o cuando los extremos están demasiado juntos;
- cada círculo evaluado por la búsqueda es tangente;
- no queda nada para el filtro;
- de control, una Slope Search sin foco evalúa exactamente los mismos círculos con el interruptor encendido y
  apagado.

Los 170 tests de foco y de Slope Search siguen en verde.
