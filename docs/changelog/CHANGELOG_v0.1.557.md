# OGR Slip2D v0.1.557

**D480 (paquete P11).** Un geosintético sin ningún extremo anclado da el mismo factor sea cual sea el extremo que
se dibujó primero. El sentido de su fuerza lo decide el deslizamiento, no la cabeza y la cola.

## 0. Lo que se encontró

- **La ficha se reproduce con 0.1.556.** En el 30, con Bishop:
  - círculo B (R 5,24): 1,6587 bien dibujado, 0,8782 al revés, 1,2689 sin refuerzo;
  - círculo A (R 5,74): 1,6917, 1,0487 y 1,3704.

  Al revés, el refuerzo empujaba la masa talud abajo.
- **La capacidad no era el problema.** Con `anchorage == "none"`, `Geosynthetic.force_at` (núcleo) da el mínimo de
  la tracción, del arrancamiento por delante y del arrancamiento por detrás. Al cambiar los extremos, esos dos se
  intercambian y el mínimo no se mueve.
- **Lo que se invertía era el sentido.** `_support_force_angle` apunta `parallel_to_support` (y `bisector`, que
  parte de él) de la cabeza a la cola.
  - Para un bulón es una convención con significado: la placa está en la cabeza y el anclaje en la cola. Lo dice
    el aviso de v0.1.138 (`reversed_support_notes`).
  - Una lámina sin placa ni anclaje no tiene cabeza.
- **La ficha lo apuntaba:** la referencia usa el sentido de deslizamiento para elegir la cabeza en los refuerzos
  de lado a lado.

## 1. El cambio

`ogr_slip2d/support_integration.py`:

- `sense_from_sliding(stype)`: un `geosynthetic` con `anchorage == "none"`.
- `_support_force_angle` recibe el tipo. Para esas láminas, el eje toma el sentido cuya proyección sobre la
  tangente resistente es positiva, la misma idea que `_resisting_perpendicular` usa para el cortante de un pilote.
- `reversed_support_notes` ya no avisa de ellas: no se pueden dibujar al revés.
- Siguen la cabeza y la cola, a propósito: bulones, anclajes, clavos y las láminas ancladas en un extremo o en los
  dos.
- El interruptor `GEOSYNTHETIC_SENSE_FROM_SLIDING` reconstruye el comportamiento anterior para el A/B.

## 2. Medido

- **`rep_D480.py`** (30, Bishop): círculo B, 1,6587 derecho y al revés (referencia 1,65875), 1,2689 sin refuerzo;
  círculo A, 1,6917 y 1,6917.
- **La validación del banco sobre las superficies de la referencia (30 31 87 88 89 90 91 92 93 94)**, frente al JSON de 0.1.547:
  - D480 no mueve ninguno. Todos los geotextiles del banco están dibujados con la cabeza en la cara.
  - El 088 circular sí se mueve, por D497 (0.1.556): Bishop 1,05076 → 1,04112 (referencia 1,04534), Spencer 1,04979 →
    1,03885 (1,04602), GLE 1,04898 → 1,03889 (1,04251). Pasa de +0,4/+0,6 % a −0,4/−0,7 %, dentro de ±1 % en los
    dos casos.
  - 087, 093 y 094 siguen como estaban. Son D486.

## 3. Test

`tests/test_geosynthetic_sense_v1557.py`, con la lámina sobre el talud de `test_supports_all_methods_v164`:

- **Identidad.** Con los extremos cambiados, el mismo factor (1e-9) en Bishop, Spencer y Janbu corregido, con
  `parallel_to_support` y con `bisector`.
- **Signo.** La lámina pasiva sube el factor del talud sin refuerzo, se dibuje como se dibuje.
- **Sin aviso.** Una lámina al revés no da la nota de refuerzo invertido.
- **Lo que no cambia.** Las láminas ancladas no entran en la regla, y un bulón al revés sigue moviendo el factor
  (la convención de v0.1.112).
- **El interruptor** (regla 7). Apagado, la lámina al revés vuelve a bajar el factor por debajo del talud sin
  refuerzo.

Con el interruptor apagado fallan cinco de los seis tests. Los 530 tests vecinos (soportes, geosintéticos,
anclajes, arrancamiento, orientación y notas) siguen en verde.

## 4. Visto de paso, sin tocar (regla 6)

- Con `anchorage == "none"`, `Geosynthetic.force_at` (núcleo) sigue sumando `connection_strength` al
  arrancamiento por la cabeza. Si una lámina sin anclar tiene resistencia de conexión, su capacidad deja de ser
  simétrica y el orden de dibujo vuelve a contar, esta vez por la capacidad. No he comprobado qué hace la
  referencia con la conexión cuando no hay anclaje. Es del núcleo (OGR-Core) y candidata a ficha. En el banco
  ningún geotextil sin anclaje tiene conexión.
