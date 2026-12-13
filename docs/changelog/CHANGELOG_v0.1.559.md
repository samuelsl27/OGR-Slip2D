# OGR Slip2D v0.1.559

**D492 (paquete P11), el 59.** El criterio de admisibilidad de las fuerzas entre dovelas lee, en las caras que
atraviesa la barra de un soporte, la fuerza del SUELO. Además, cuando la superficie más baja de una corrida es
inadmisible y se publica otra admisible, la corrida lo avisa y conserva las dos.

## 0. Lo que se encontró

- **El 59 tenía dos causas, y ninguna era el cálculo de Bishop.**
  - **El conversor del banco** leía `bt 0 bl 22` (bulbo de 22 ft) como un 22 % de la longitud. Corregido en el
    conversor de originales del banco. Con eso, Fellenius, Bishop y Janbu del 59 quedan a ≤ 0,08 % de la referencia
    sobre su superficie.
  - **Spencer, a +63,8 %.** El círculo de la referencia corta el terreno en dos masas. La que analiza la referencia (x de 0
    a 12,58) da en OGR 0,59595, y sus curvas F_f(λ) y F_m(λ) coinciden con las del archivo de resultados de
    referencia a ±0,05 %. Pero salía **inadmisible**, y `_best_of_masses` (D374) prefería la otra masa admisible
    (x de −41,3 a 0), con 0,9758.
- **Por qué salía inadmisible.**
  - E < 0 en las 18 caras entre la cara del talud (x = 0) y la dovela del anclaje, con un salto de +9932 en esa
    dovela. Margen: −0,42.
  - El motor aplica toda la fuerza del soporte en la dovela cuya base cruza. Es lo mismo que hace la referencia por
    defecto: «Apply Support Forces to Interslice Boundaries» está apagado en los 290 originales del manual 02,
    y entonces «the support force is only applied at the intersection point».
  - Las dovelas entre esa y la placa de la cara cuelgan de ella. La tracción de sus caras la lleva la barra, que
    las atraviesa; no es el suelo separándose.
  - La referencia no rechaza esa masa (su comprobación de tracciones está apagada por defecto).
- **Un camino descartado: dejar fuera esas caras.** El test sin ellas deja pasar raíces espurias de λ: el 085
  activo no circular pasaba de Spencer 1,6586 a 2,2566 (referencia 1,6736). Sumar la fuerza de la barra no las
  deja pasar.

## 1. El cambio

- `ogr_slip2d/support_integration.py`:
  - `SupportTerms.held_boundaries` y `_held_boundaries`: las caras entre dovelas estrictamente entre el cruce y
    la cabeza de cada soporte, con la cabeza del lado de la masa (medido como en `reversed_support_notes`). Para
    cada cara, la fuerza horizontal de la barra contra el deslizamiento.
  - El interruptor `HELD_BY_SUPPORT` permite el A/B.
- `ogr_slip2d/interslice.py`:
  - `GLESystem.thrust_exempt` guarda esas caras en el orden de la marcha.
  - `thrust_is_admissible` y `thrust_margin` suman la fuerza de la barra en ellas (`_interior_thrust`).
  - Spencer y GLE se la pasan.
- `ogr_slip2d/search.py`:
  - `_best_of_masses` guarda en la masa publicada la masa inadmisible más baja que dejó pasar
    (`lower_inadmissible`).
  - `SearchResult.critical_any` es la superficie válida más baja, admisible o no.
  - `SearchResult.lower_inadmissible_critical` es esa misma cuando es inadmisible y queda por debajo de
    `critical`.
- La nota `method.lower_inadmissible` (con su traducción) y `lowest_inadmissible` en el resumen de la búsqueda
  de `ogr_api`.
- **Pendiente: el ajuste para elegir cuál se publica.** Necesita un campo de proyecto en el núcleo. Va pedido a
  OGR-Core (`referencias/_traspaso_ogr_core_0.2.22/PEDIDO_ajuste_minimo_inadmisible.md`); el control de la
  interfaz llega con la fijación.

## 2. Medido

- **La validación del banco sobre las superficies de la referencia (58 59 85 86).** El 59 Spencer pasa de 0,9758 a 0,5959 (referencia 0,5958, +0,02 %).
  58, 85 y 86 no se mueven en ninguna superficie.
- **La validación del banco sobre las superficies de la referencia (30 31 32 87–94).** No se mueve ninguna superficie.
- **A/B del interruptor sobre las 36 corridas del banco con soportes:** véase el §2 bis.

## 2 bis. A/B de `HELD_BY_SUPPORT` sobre la búsqueda del banco

Se hizo en el mismo proceso, con el interruptor apagado y encendido y la búsqueda en serie, sobre las 36 corridas
`resultados*.json` del 02 cuyo modelo lleva soportes. Solo se mueven Spencer y GLE, porque Bishop y los demás no
tienen empuje entre dovelas, y solo en estos problemas:

| corrida | método | apagado | encendido | referencia |
|---|---|---|---|---|
| 059 | Spencer | 0,5668 | 0,5632 | referencia 0,596 |
| 060 | Spencer | 1,1353 | 1,1036 | referencia 1,009 |
| 085 activo | Spencer / GLE | 2,2247 / 2,2159 | 1,7396 / 1,6283 | referencia 1,884 / 1,575; Duncan y Wright 1,51 |
| 085 pasivo | Spencer / GLE | 1,9862 / 1,7935 | 1,4029 / 1,3825 | referencia 1,872 / 1,378; Duncan y Wright 1,32 |
| 085 no circ. activo | Spencer / GLE | 2,3128 / 2,3217 | 1,8178 / 1,7678 | referencia 2,016 / 2,051 |
| 085 no circ. pasivo | Spencer / GLE | 1,9069 / 1,6752 | 1,4337 / 1,4053 | referencia 1,575 / 1,491 |
| 087 (y sin conexión) | Spencer / GLE | 1,0608 / 1,0767 | 1,0103 / 1,0102 | referencia 1,097 / 1,168 (Bishop 1,04) |
| 088 sin conexión | Spencer / GLE | 1,0456 / 1,0449 | 0,8553 / 0,8570 | sin cifra; Bishop de OGR 0,8611 |
| 090 | Spencer / GLE | 1,0407 / 1,0486 | 1,0012 / 1,0012 | referencia 1,002 / 1,004 |
| 090 sin conexión | Spencer / GLE | 0,8993 / 0,9158 | 0,8715 / 0,8767 | sin cifra; Bishop de OGR 0,8453 |
| 093 | Spencer / GLE | 0,9940 / 1,0147 | 0,9888 / 0,9890 | referencia 0,957 / 0,956 |
| 093 sin conexión | Spencer / GLE | 0,9909 / 0,9991 | 0,9881 / 0,9885 | sin cifra |
| 094 | Spencer / GLE | 1,0565 / 1,0738 | 1,0106 / 1,0105 | referencia 1,129 / 1,194 (Bishop 1,04) |
| 094 sin conexión | Spencer / GLE | 1,0624 / 1,1033 | 0,8991 / 0,8993 | sin cifra; Bishop de OGR 0,8942 |

Lo que dice la tabla:

- **Las superficies inadmisibles de los muros de geotextil (87–94) pasan de unas 2000–7000 por corrida a cero.**
  Eran las «descartadas» de D496. Lo que las hacía inadmisibles eran las caras que la lámina retiene, no el suelo.
  Con el criterio nuevo, Spencer y GLE caen sobre Bishop, que es lo que dicen las fuentes de estos muros
  (Leshchinsky y Han 2004: «1,00 Bishop circular»). El 090 queda a +0,08 % y −0,28 % de la referencia.
- **En el 085, los cuatro números se acercan a Duncan y Wright** (1,51 activo y 1,32 pasivo, del lado de
  Bishop): GLE circular pasa de +41 % y +30 % de la referencia a +3,4 % y +0,3 %. Spencer se aleja de la cifra de
  referencia (1,884 y 1,872), que es justo la que la propia referencia deja a un 23 % y un 41 % de su Bishop. Esa
  diferencia de la referencia consigo misma es la de D496, y sigue abierta.
- **El 087 y el 094 se alejan de la referencia** en Spencer y GLE, pero ahí el Bishop de OGR ya queda un 7 % por debajo
  del de la referencia (D486). Lo que se mueve es que Spencer y GLE dejan de quedar por encima del Bishop de OGR.
- **El 059 se mueve un −0,6 %.** Sobre la superficie de la referencia, el criterio da 0,5959 frente a 0,5958 (§2).

**Un arreglo descartado: poner las reservas de λ detrás de las soluciones reales.** Cuatro de los críticos nuevos
del 085 son la salida de reserva de Spencer (sin horquilla, con residuo de 0,004 a 0,020, por debajo de
`FALLBACK_RESIDUAL_LIMIT`). Se probó ordenarlas detrás de las raíces resueltas dentro de `criticality_key`:

- el 085 apenas se mueve (Spencer pasivo 1,4029 → 1,4441, todavía a −23 % de la referencia);
- el 060 se aleja de su referencia (1,1036 → 1,1615, frente a 1,009).

Además, es exactamente la exclusión que ya se midió y se rechazó en 0.1.175 (D120): en el banco salía empate, 8
filas más cerca y 9 más lejos, y siempre del lado inseguro. Se queda como está.

## 3. Test

`tests/test_support_held_faces_v1559.py`, con la geometría del 059 (slope 5), en seco:

- **La masa de la referencia es admisible.** Con el interruptor apagado, vuelve la otra masa, y la inadmisible
  queda en `lower_inadmissible` (regla 7).
- **Las caras retenidas son exactamente las que hay entre el cruce y la cabeza**, cada una con la F_h del
  soporte.
- **Un bulón dibujado hacia el terreno estable no retiene nada.**
- **La identidad del empuje del suelo** (E más la barra) y la de su margen.
- **Sin soporte no cambia nada.**
- **`critical_any`, `lower_inadmissible_critical` y la nota.** La nota da los dos factores, y calla cuando se
  publica el más bajo.

Tres archivos ponen a prueba lo que hace el motor con un empuje inadmisible (`test_lambda_edge_v1182`,
`test_relaxed_thrust_v1130` y `test_thrust_flag_v1185`). Sus modelos eran inadmisibles justo por la fuerza
concentrada de un soporte. Ahora resuelven con el criterio de 0.1.558 (decorador `_criterion_v1558`, que lo
restaura al salir), porque esa maquinaria sigue haciendo falta para los estados que la barra no explica.
`test_method_notes_v1348` añade la muestra de la nota nueva.
