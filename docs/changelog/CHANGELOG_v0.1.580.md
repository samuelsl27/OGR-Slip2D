# OGR Slip2D v0.1.580

**Un soporte que corta la superficie justo en el límite entre dos dovelas carga la dovela que contiene la barra
del lado de la masa que desliza (D547).** Hasta v0.1.579 cargaba siempre la de la izquierda, la primera que
encontraba un intervalo cerrado. En los dos casos del banco es la misma dovela, así que ningún número del banco
se mueve. La regla cambia solo cuando el extremo de la barra dentro de la masa queda a la derecha del corte.

## 0. Lo que se encontró

- **La causa del 111 no estaba donde decía la ficha.** La ficha suponía una diferencia en cómo entra la fuerza
  en el equilibrio. No la hay. El ancla helicoidal corta la superficie no circular justo en su vértice
  (11; 7,5), que es un límite entre dos dovelas. El archivo de resultados de la referencia carga la fuerza en la
  dovela de la DERECHA: α 71,6°, Fx, Fy = 23,25 y 69,76, la tangente de esa dovela, y N = −193 kN en ella. OGR
  la cargaba en la de la IZQUIERDA (α 35,5°). Con la dovela de la referencia, OGR da 2,7443 frente a 2,74601
  (−0,06 %); un Bishop hecho a mano sobre las 50 dovelas de la referencia da 2,7456. La formulación es la
  misma; solo cambia la dovela elegida.
- **La referencia no tiene regla en el empate.** El A/B en los 21 problemas del banco con soporte, sobre la
  superficie de la referencia (96 factores), encontró otro empate: el 030. Allí un geosintético corta el
  círculo justo en un límite que puso un contacto. La configuración es la misma que en el 111: barra
  horizontal, cabeza a la izquierda, rotura de derecha a izquierda. Pero la referencia carga la dovela de la
  IZQUIERDA, y OGR cuadraba exacto (1,65871 frente a 1,65875). La regla «a la derecha» lo subía a +7,4 % (030-1)
  y +6,2 % (030-2). Lo que la distingue es el redondeo: en el 030 su vértice está en y = 4,99999999999999 y en el
  111 en 7,5 exacto.
- **El criterio que se adopta: el límite desde el lado de la masa.** La fuerza de un soporte es una carga en el
  corte y la lleva la base de UNA dovela (ayuda de la referencia, «Overview of support implementation»). La
  barra entrega su fuerza a la masa por el tramo que queda dentro de ella, y ese tramo acaba en la columna de
  una dovela concreta. Esa es la dovela que carga. El factor en el límite es así el límite del factor cuando el
  corte se acerca desde el lado de la masa. No depende del redondeo ni del sentido de rotura.
- **Por qué este criterio y no la dovela de la referencia en el 111.** Con la dovela de la derecha, los métodos
  dejan de coincidir entre sí: Bishop 2,744, Spencer 2,036, GLE 2,029, Janbu corregido 3,335 y Corps #1 1,601.
  Con la de la izquierda coinciden dentro de un 4 %: Bishop 1,651, Spencer 1,701, GLE 1,702, Lowe-Karafiath
  1,719 y Corps #1 1,719. Una fuerza que los métodos de equilibrio completo apenas notan no debe doblar el factor
  de Bishop. El 2,746 de la referencia descansa en N = −193 kN en una dovela de 0,1 m: Bishop simplificado no
  tiene fuerzas entre dovelas que repartan la componente vertical de 69,8 kN.
- **D547 queda explicada, no reproducida.** El 111 sigue a −39,9 % de la referencia. Su criterio de cierre
  admite «la causa escrita con su fuente», y es esta. Decisión de la propietaria (2026-12-18): «la mejor
  solución a partir de la teoría, la documentación y el criterio geotécnico».

## 1. Cambios

- `ogr_slip2d/support_integration.py`:
  - `_slice_index_at_x`, la búsqueda de la dovela de un corte. En un límite interior (a 1e-9 del ancho del
    modelo) devuelve la dovela del lado del extremo de la barra que queda en la masa.
  - `_mass_end_x` determina ese extremo con `_side_of_slip`, a la pendiente media de las dos cuerdas.
  - El interruptor de módulo `SUPPORT_TIE_TO_MASS_SIDE` para el A/B.
  - `_slip_tangent_at_x` sigue tomando la izquierda en el límite. Solo dice de qué lado de la superficie queda
    el extremo de una barra, y para una barra que la corta lo dice cualquiera de las dos cuerdas.

## 2. Tests

`tests/test_support_slice_tie_v1580.py` (6 casos, < 1 s): una superficie con quiebro (14° contra 77°, la forma
del 111) y dos barras que pasan por el vértice, una con el extremo de la masa a cada lado.

- **Identidad:** el factor en el empate es, al dígito, el del corte desplazado 1e-5 m hacia la columna de la
  masa, y se separa más de un 2 % del desplazado al otro lado. Se comprueba en Bishop, Fellenius y Spencer.
- **Regla 7:** con el interruptor apagado, la barra con el extremo a la derecha vuelve a la dovela izquierda y
  el factor se mueve. La barra con el extremo a la izquierda (los dos casos del banco) no se mueve.

## 3. Verificación

- `support` y `anchor` con `--jobs 4`: 503 de 503.
- Banco: el validador de originales sobre los 21 problemas con soporte (030 … 111), antes y después:
  - los 96 factores sin cambio (`_auditoria/P11d/d547_validar_antes.json` y `_despues.json`);
  - con la regla «a la derecha», la que se probó y se descartó, se movían el 030-1, el 030-2 y el 111.
