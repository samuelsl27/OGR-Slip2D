# OGR Slip2D v0.1.556

**D497 (paquete P11).** Cuando dos segmentos empatan en el reparto de las dovelas, la dovela sobrante la decide la
geometría, no el redondeo. El factor de un círculo vuelve a ser continuo en la posición de su centro.

## 0. Lo que se encontró

- **La ficha se reproduce con 0.1.555.** Sobre `modelo.ogr` del 23, el círculo (17,833333333333332; 8,066666666666666)
  R 8,0483 da Fellenius 1,243467 y Bishop 1,229426. Con x + 4e-15, y con cualquier x a menos de 1e-3, da 1,291115
  y 1,276551.
- **Es un pico, no un escalón.** Con ±1e-9, ±1e-5 y ±1e-3 sale siempre el valor alto. Solo el x exacto da el bajo,
  y es el que la búsqueda publicaba como mínimo.
- **No es un vértice ni una dovela de anchura nula.** Las dos particiones tienen 25 dovelas. Solo cambia a qué
  extremo va la dovela sobrante:
  - El círculo corta y = 8 (el terreno al pie a la izquierda y el contacto a la derecha) e y = 4 en puntos
    simétricos respecto a cx. Por eso los dos segmentos extremos, entre esos cortes, miden lo mismo, 1,1027, sea
    cual sea el círculo.
  - `_share_out` reparte por mayor resto con un `max`, así que, con los restos empatados, el redondeo elegía.
  - Con la dovela en el pie salía 1,291115; con la dovela bajo el talud, 1,243467.
- **Ninguno de los dos valores es el malo.** Con 200 dovelas, el círculo converge a 1,2678 (Fellenius) y 1,2536
  (Bishop), entre los dos. Lo que estaba mal era el salto entre ellos.

## 1. El cambio

`ogr_slip2d/slicer.py`:

- `_share_out` y `_apportion_pick`: dos restos a menos de `SHARE_OUT_TIE` = 1e-9 dovelas empatan.
- Un empate se rompe por la altura de la masa sobre el centro de cada segmento, terreno menos superficie
  (`_slice_boundaries`). La dovela va donde hay más suelo que resolver. Es una propiedad del problema y no del
  orden en que se listan los segmentos.
- Si las alturas también empatan, decide el primer segmento, como hacía el `max`.
- La altura solo se calcula si hay empate.
- Las cuñas de Sarma, que llaman a `_share_out` sin clave, solo reciben la tolerancia.
- El interruptor `SHARE_OUT_TIES` reconstruye el reparto anterior para el A/B.

## 2. Medido

- **El círculo de la ficha** da 1,243467 / 1,229426 en x, x ± 4e-15, x ± 1e-5, y 1,24346–1,24347 a ±1e-3. Ahora
  es el valor de todo el entorno.
- **`_tools/medir_d69.py --escalones 23`**: 1,243466 → 1,243466 → 1,243466, convergido. Ya no sube en ningún
  escalón.
- **`correr_todo.py 23 --forzar`**: ningún factor de `resultados.json` se mueve (el mínimo es 1,243466, como antes).
- **Censo de las superficies del 02.** Son 1191: las críticas de cada `resultados*.json` y los círculos
  publicados, evaluados con el interruptor apagado y encendido. Se mueven 27:
  - 088 Bishop crítico: 1,05338 → 1,04364 (el manual da 1,045). Spencer y GLE críticos y Spencer publicado se
    mueven lo mismo, −0,9 a −1,0 %. Es el único movimiento grande, y acerca la fila al manual.
  - 075 publicados: Bishop 1,49562 → 1,49523, Spencer 1,49263 → 1,49225 (manual 1,468 y 1,464). La fila sigue
    REVISAR y se acerca un poco.
  - 087, 089, 090, 092, 093 y 094: de −0,17 % a +0,07 %.
  - 017, 039, 078 3a y 091: por debajo de 1e-4.
  - Las búsquedas de esos modelos se recorren con la versión de D480, que también toca los geotextiles.

## 3. Test

`tests/test_slice_apportion_ties_v1556.py`, sobre la geometría del 23 construida en el test:

- **Continuidad.** El mismo factor y las mismas anchuras en cx, cx ± 4e-15, ± 1e-9 y ± 1e-5.
- **Reflexión.** El modelo reflejado da el mismo factor y las mismas anchuras invertidas. Ya pasaba antes; se
  queda para que una regla que dependa del orden no pase sin verse.
- **La regla.** La dovela sobrante va al segmento bajo el talud, y `_apportion_pick` sigue la clave en un empate,
  pero no ante una diferencia real.
- **El interruptor** (regla 7). Apagado, vuelve el salto: 1,103026 frente a 1,062320 en este modelo.

Con el interruptor apagado fallan la continuidad y la regla. Los 768 tests vecinos (rebanado, Sarma, validación,
capas, contactos, Corps) siguen en verde.
