# OGR Slip2D v0.1.546

**D474 (paquete P10).** Una cara vertical **seca** del terreno dentro de la masa pasa a ser una frontera de dovela
obligada, igual que ya lo era la mojada desde D468. Ninguna dovela lee ya esa cara como si fuera la pendiente de su
tope. Se eligió la salida A, por decisión de la propietaria (2026-12-05). Mueve el banco en los 24 modelos con cara
interior; el A/B se aceptó el 2026-12-06.

## 0. Lo que se encontró

- **La ficha se reproduce con 0.1.545**, salvo dos cifras que D469 dejó caducadas:
  - en el escalón seco, la dovela que contiene la cara x = 26 tiene un tope de 79,38° en (28; 16) R 13 con 37 dovelas
    y de 72,18° en (34; 22) R 19 con 25. El tramo no vertical más empinado del terreno tiene 31,0°;
  - Corps #2 con la media de las pendientes pasa de 2,309856 a 4,796064, y el segundo círculo se queda sin
    horquilla;
  - **la primera cifra caducada:** el bloque de D469 ya suma 0 kN/m de agua libre con 97 dovelas (la ficha decía
    196,2). A ya no aportaba nada por el lado del agua;
  - **la segunda:** el 059 da 0,559204 con Spencer, no los 0,559260 de la ficha. El criterio 4 estaba escrito con
    0.1.541.
- **Las fuentes.**
  - **Duncan, Wright y Brandon (2014), §14.5.2 y fig. 14.18** (p. 242, leída): «boundaries are usually placed
    wherever there is a break in the slope profile». Una cara vertical son dos quiebros en la misma abscisa.
  - **La documentación de la referencia** solo habla de cortar en la intersección con el nivel freático.
  - **El EM 1110-2-1902** (F-11) solo recomienda una frontera donde el agua exterior toca el talud.
  - Ninguna de las tres habla de caras verticales. Las figuras de solución del 059 y del 087 no dibujan dovelas.
- **El testigo de λ del 059 desaparece con el corte.** Con el muro x = 0 como corte, Spencer cierra λ en el
  círculo publicado aunque se apaguen las aceptaciones de D145 (0,5589158434021988 a 5e-5, válido y convergido).
  - Los 20 tests de D145/D146/D153 (`test_lambda_closure_v1180.py` y `test_lambda_floor_v1184.py`) no caían por
    una cifra: el estado patológico que vigilan deja de existir con ese rebanado. Re-anclar números no servía.
  - **Decisión de la propietaria:** sus *helpers* rebanan con el interruptor apagado (`_wall_inside_a_slice`), y
    la nota dice por qué. Vigilan la maquinaria de λ, y el testigo es ese estado, no el 059 en sí. No se cambió
    ninguna cifra.
  - `test_lambda_unclosed_refine_v1535.py` usa el mismo testigo, y también lo fija.
- **Las superficies del A/B que cambian (10 de 83) no son un fallo de la búsqueda.** El 087 con Spencer parecía
  uno: evaluado suelto con el rebanado de 0.1.545, el círculo nuevo daba 1,060617, por debajo del crítico de
  1,073709 que devolvió la búsqueda del lado A.
  - La sonda en serie (`sonda_087_spencer.py`) lo explica: la búsqueda lo evaluaba, pero lo descartaba por
    **inadmisible**, con la línea de empuje fuera.
  - Con la cara dentro de una dovela, el empuje se juzgaba contra la cuerda de su tope, que sube 3 m en 0,12 m.
    Con el corte, el mismo círculo es admisible y gana.
  - El mismo mecanismo actúa en los dos sentidos: en el 090, el crítico de antes pasa a inadmisible con el corte.
  - Detalle en el §6.

## 1. Qué cambia

- **`slicer.DRY_FACE_CUTS`, interruptor nuevo** (encendido), leído en cada llamada como los de D468 y D469.
  - `_slice_boundaries` suma a los cortes obligados las caras **sin** agua delante, el complemento de las de D468.
    Así cada interruptor gobierna sus propias caras: con `INTERIOR_FACE_PONDED_WATER` apagado se sigue quitando
    solo el corte y el empuje de las mojadas.
  - **El empuje no cambia:** `_apply_interior_face_water` sigue recorriendo solo las caras mojadas, y una cara seca
    no empuja.
- **`_wet_faces` se parte en dos.**
  - `_ground_faces` devuelve toda cara vertical interior, mojada o seca; es el bucle de antes sin el agua.
  - `_face_is_wet` lee el agua delante de la cara.
  - `_wet_faces` filtra con las dos y devuelve lo mismo que antes.
- **Un modelo sin cara vertical interior se rebana como antes, al bit.** Pasa por construcción, porque solo se añaden
  cortes donde hay cara, y el censo lo confirma: en los 230 modelos vivos del banco, las caras que ve el motor
  coinciden con las del censo.
- **Ninguna regla de los métodos cambia.** Corps #2 conserva la media de los ángulos de D222. Su comentario y su
  *docstring* ya no citan D474 como abierta y dan las cifras nuevas.

## 2. Los tests

- **Nuevo, `tests/test_dry_face_slicing_v1546.py`** (7 casos, menos de 1 s). Todo se contrasta con la geometría del
  propio terreno:
  - en el escalón con los dos círculos, x = 26 es frontera y ninguna dovela la cruza;
  - ningún tope supera los 31,0° del tramo más empinado;
  - Corps #2 con las dos reglas de contacto da resultados válidos y a menos del 5 % (medido: +0,02 %);
  - una cara seca no lleva agua;
  - **el control:** el mismo talud con el escalón tendido a 45°, sin cara vertical, sale igual al bit con el
    interruptor encendido y apagado;
  - **la regla 7:** con el interruptor apagado, el tope vuelve a 79,38° y Corps #2 por las pendientes más que se
    duplica.
- **Reescritos a propósito, y dicho en cada uno:**
  - `test_lambda_closure_v1180.py`, `test_lambda_floor_v1184.py` y `test_lambda_unclosed_refine_v1535.py`: fijan su
    rebanado testigo (§0). Ninguna cifra cambia;
  - `test_ponded_real_ground_d469_v1545.py::test_the_switch_moves_the_factor`: su bloque tiene ahora la cara como
    corte, y `PONDED_WATER_ON_REAL_GROUND` ya no tiene ahí nada que mover (2,3277 en los dos estados). Se mide con
    `DRY_FACE_CUTS` apagado, el rebanado en el que D469 lo midió. Su testigo con el rebanado actual sigue vivo: la
    esquina (−10, 0) de la dovela 28 del 059, en el test de al lado;
  - `test_interior_face_ponded_d468_v1519.py`: los dos casos de cara seca (`:148` y `:156`) pasan sin tocarlos. Los
    dos estados del interruptor de D468 cortan ahora la cara seca. Solo se corrigen los *docstrings*, que decían
    «sin corte».
- `test_support_failure_v1161.py::TestNothingMoved`: la guarda al bit del 091 se re-ancla (§5).
- `test_theta_slope_average_v1536.py` pasa sin tocarlo. Ej_2 no tiene caras, y los casos del escalón comparan
  `THETA_FROM_SLOPE_AVERAGE` encendido y apagado sobre el mismo rebanado.

## 3. El coste

No hay trabajo nuevo que medir. Antes, cada rebanado recorría los vértices del terreno buscando caras mojadas, y
ahora recorre los mismos vértices y lee el agua de cada cara, igual que antes. Un modelo con cara interior gana un
corte por cara, sin dovelas de más: el número de dovelas lo sigue fijando el usuario.

## 4. Lo que se dice y no se arregla (regla 6)

- **Duncan §14.5.2 pide cortar en todo quiebro del perfil del terreno**, no solo en las caras verticales. OGR no
  corta en los vértices no verticales: D469 trató solo el agua sobre ellos. Cambiaría los casos de validación. Se
  propone como ficha y no se abre.
- **La comprobación de la línea de empuje es sensible a dónde caen las fronteras en los escalones.** En 7 de los 10
  cambios de superficie del A/B decide qué círculo gana, y en los dos sentidos. Con el corte se juzga contra la
  geometría real, que es lo correcto, pero en el 090 un círculo de 0,896 pasó a inadmisible por 0,003 de F. Leído,
  no medido más allá del A/B.
- **Paso 3 de la ficha, medido y sin adoptar** (`corps2_reglas_d474.py`). Corps #2 con la media de las pendientes
  frente a la de los ángulos:
  - el escalón: +0,02 % en los dos círculos;
  - Ej_2: −0,006 %;
  - los críticos de Lowe-Karafiath del 027 (cuatro modelos), 055 y 056: de 0 a +0,004 %. Ninguno archiva Corps #2.

  Con el corte, la diferencia entre las dos reglas es despreciable en todos los casos. Corps #2 conserva la de D222
  mientras la propietaria no decida otra cosa.

## 5. La suite

- **Por áreas, antes de la entera:** validaciones `reference_validation`, λ (`lambda_closure`, `lambda_floor`,
  `lambda_unclosed_refine`, `branch_cycle`, `lambda_state_cache`, `partner_retry`), caras y agua libre, inclinación
  prescrita y Corps. Todo en verde tras los cambios del §2.
- **Primera corrida entera con `--jobs 4`:** 7910 casos, **1 fallo**, en `test_support_failure_v1161.py`, la guarda
  al bit del círculo publicado del 091. Las tres caras de ese muro escalonado (x = 6,0, 7,2 y 8,4) caían dentro de
  dovelas de ese círculo:
  - Bishop pasa de 0,9829608966855081 a 0,9816872489432314 (−0,130 %);
  - Spencer, de 0,9636226555792213 a 0,9624869176529467 (−0,118 %);
  - con el interruptor apagado salen las cifras de antes, al bit.

  Se re-anclaron las dos cifras, con el comentario de la historia, como hizo ese archivo en 0.1.172, 0.1.178 y
  0.1.179. La guarda vigila el camino por defecto en un modelo del banco, no un estado patológico, y la propietaria
  aceptó que los muros escalonados del banco se movieran.
- **Segunda corrida entera con `--jobs 4`**, contra la etiqueta instalada (`shared: ogr_core 0.2.21 … (installed,
  no git tree)`): 7910 casos, 7908 pasan, **0 fallos**, 2 saltados, sin fugas ni tramos muertos. README: 7901 → 7908.
- La última serie en verde fue hace 19 commits (`6316ce1`).

## 6. El banco (2026-12-06)

- **Las medidas de la ficha, re-tomadas** en `_auditoria/P10_D474/`.
  - `medir_d474_0.1.546.log`: los números de la ficha con `DRY_FACE_CUTS` apagado, y la variante A con él
    encendido. Coinciden al dígito con la variante que la ficha inyectaba sustituyendo `_wet_faces`. El script lee
    ahora el interruptor si existe.
  - `censo_caras_d474_0.1.546.log`: hay 25 modelos con cara interior y 50 críticos archivados que la cruzan, y se
    mueven los 50. En los 230 modelos, las caras del motor (`_ground_faces`) coinciden con las del censo, así que
    los otros 205 se rebanan como antes, al bit.
- **El A/B de búsquedas en disco**, nuevo, `ab_d474.py`. Para cada modelo corre la búsqueda dos veces: el lado A con
  el árbol de 0.1.545 (un *worktree* de f35bc88) y el lado B con una copia del árbol nuevo, cada uno por
  `PYTHONPATH` y con `__file__` impreso. La copia del lado B se hizo antes de subir la versión y su log dice
  0.1.545: es el árbol de `DRY_FACE_CUTS`.
  - **Los 24 modelos del 02 con cara**: el 005 del manual 05 es solo de filtración y no entra.
  - **83 críticos:** 32 no se mueven, 41 mueven F en su propia superficie (de −0,58 % a +0,33 %) y **10 cambian de
    superficie**.
  - **Por qué cambian, círculo a círculo** (`sonda_cambios_d474_0.1.546.log`, evaluando cada círculo en el mismo
    proceso con el interruptor apagado y encendido):
    - siete por la admisibilidad de la línea de empuje, que con la cara dentro de una dovela se juzgaba contra la
      cuerda de su tope. Son, con Spencer, el 087 (−1,20 %), el 090 (+0,11 %), el 090 sin conexión (+0,35 %), el
      093 (+0,43 %), el 093 sin conexión (+0,12 %) y el 094 (−1,53 %); y, con GLE, el 090 sin conexión (−0,23 %);
    - dos empates de radio de Bishop: el 087 y el 091 sin conexión, R 11,501 → 11,521, +0,10 %;
    - uno de GLE en el 092 sin conexión, cuyo círculo no convergía con la cara dentro de la dovela (−0,25 %).

    La búsqueda en serie del 087 (`sonda_087_spencer.py`) confirma el primer mecanismo desde dentro: el círculo se
    evaluaba con F = 1,060617, válido e inadmisible. Los 087–094 son NO REPRODUCIBLE (geometría a ojo), así que
    ninguna referencia publicada decide entre los dos lados.
  - **La propietaria aceptó el A/B el 2026-12-06.**
- **El paso 3 de la ficha**, en `corps2_reglas_d474_0.1.546.log` (§4).
- **Los verificadores.**
  - El de la raíz, entero: 226 comprobaciones, ninguna baja. `d474()`, nueva, da **CUBIERTO POR TEST**, con los
    10 cambios aceptados exigidos uno a uno. `d469()` y `d468()` siguen en CUBIERTO POR TEST: el 059 de `d469()`
    se mide con el `_evaluate` del test, que fija el rebanado testigo.
  - El del 02, entero y en seco, bajaba seis:
    - **D145, D146 y D153:** su testigo de λ, el 059 y la rama 0,365133 del 091, deja de producir su estado con
      el corte, igual que en los tests. Se miden con el rebanado de 0.1.545 (`_en_rebanado_testigo`, que envuelve
      el evaluador de cada medidor), por la misma decisión de la propietaria. Vuelven a CUBIERTO POR TEST;
    - **D175 y D475:** bajaban en cascada de las tres anteriores. Vuelven a cerrar, y D152, que comparte medidor
      con D145, da lo mismo en cualquier orden;
    - **D72:** sigue bajando, pero es la de D469, pendiente de la re-corrida de los 13 problemas del 02. No es de
      esta versión.
- **El cierre de la ficha:**
  - D474 queda retirada de `ERRORES_Y_DISCREPANCIAS.md`, con su historia en `Evaluaciones/0.1.546/` de la raíz y la
    instantánea rehecha con `--forzar`;
  - podada de `PAQUETES` y tachada en la cadena: **P10 queda vacío**;
  - `PROMPTS_RESOLUCION.md`: 0 prompts, 0 FALTA. **No queda ninguna ficha abierta en el banco**;
  - las auditorías de la raíz y del 02 dan 0 ERROR.
