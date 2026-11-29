# OGR Slip2D v0.1.534

**D168 cerrada: Bishop no circular toma el sentido de deslizamiento del giro de su propio balance de momentos.**
En una poligonal con un escarpe casi vertical, el sentido que leía la rama general (el signo de ΣW·sinα, que es la
regla del círculo) se daba la vuelta mientras el bloque seguía girando igual. Entonces el cortante de cada base
empujaba hacia un lado en el equilibrio vertical de la dovela y hacia el otro en el balance de momentos. La ecuación
se quedaba sin raíz positiva y la iteración caía hacia F = 0. A 78° se publicaba 0,002303, convergido y admitido por
el chequeo de m-alpha. Ahora da 0,896173. **D169 se cierra documental**: el paso de parada absoluto se queda a
propósito, medido sobre las poblaciones del banco.

## 0. Lo que se encontró

- **Los dos prompts se reprodujeron bit a bit en 0.1.533**, con ogr-core 0.2.17:
  - las tablas de D168 (0,002303 a 78°, 0,003667 a 77°) y de D169 (2,66e-8 con 1e-8 y 500 iteraciones);
  - el censo de mínimos archivados: 294 archivos, 1310 factores; ninguno por debajo de 0,1, 9 de 0,3 y 33 de 0,5; el
    menor, 0,203075;
  - el Sarma 4 con agua: +0,77 / +2,03 / −0,01 / +1,36 %;
  - las líneas de código citadas siguen donde dicen.
- **El mecanismo de D168 no era «la normal domina el denominador»: eso era el síntoma.**
  - Con φ = 0 la ecuación de Bishop sobre la poligonal tiene solución cerrada, porque `q` no depende de F y la normal
    vale `A − B'/F`. Hasta 76,40° la iteración converge a esa raíz. Desde 76,45°, la única raíz de la ecuación es
    **negativa**.
  - El salto es discontinuo (0,8203 a 76,445° y 0,0044 a 76,45°), y no lo explicaba nada geométrico. Al mirar dovela
    a dovela se vio que cambiaba de signo **el sentido**:
    - ΣW·sinα pasa de −11,5 a +0,9 y `slide_sense` de −1 a +1;
    - `rotation_sense`, con el que `moment_balance` firma el cortante y el sismo, sigue en +1;
    - las 30 dovelas tienen el cortante en sentidos opuestos en las dos ecuaciones.
  - Con el sentido de la rotación, la curva es continua: 0,8203 → 0,8205 a 76,45°, 0,8452 a 77° y 0,8962 a 78°.
  - El 0,0023 ni siquiera es un punto fijo. Las iteraciones decrecen geométricamente hacia el F = 0 espurio (las
    normales van como 1/F), y la iteración paró donde el paso absoluto bajó de 1e-3. Esa es la parte de D169.
- **Dos afirmaciones de los prompts eran falsas**, y se dicen aquí para que no se repitan:
  - la opción A de D169, `tol·max(1,|F|)`, da lo mismo que hoy por debajo de 1 y es más laxa por encima. Lo que el
    prompt describía («igual por encima de 1, más estricto por debajo») es `tol·min(1,|F|)`;
  - «con un criterio relativo, la de 78° convergería a 2,7e-8» tampoco: su paso relativo se queda en 0,268 para
    siempre, así que saldría no convergida. El 2,66e-8 es el criterio absoluto con 1e-8.
- **El banco sí ejerce D168, aunque no en sus mínimos.** Censo de las 43 búsquedas no circulares con Bishop de los
  manuales 02–07 (`_auditoria/D168_normal/poblaciones_0.1.533.json` del 02), en serie y con control sintético:
  - 1001 de las 160 185 evaluaciones tenían los dos sentidos opuestos, en 26 modelos;
  - de esas, 896 no daban factor, 89 daban uno que con la rotación deja de existir y 16 dan uno 1,5–1,7 veces mayor;
  - **ninguna era la crítica y ninguna lo sería con el arreglo**: la más cercana con la rotación queda a 2,49 veces
    la crítica de su modelo (075).
- **D169 en las poblaciones** (`_auditoria/D169_parada/poblaciones_0.1.533.json`), sobre Bishop y los dos Janbu:
  - **ninguna superficie con F < 0,1**;
  - con F < 1 hay 2179 de Bishop, 1951 de Janbu simplificado y 581 de Janbu corregido;
  - simulando el paso `tol·min(1,F)` (re-evaluando con la tolerancia escalada), se mueven más de un 0,05 % 16 de
    Bishop, 22 de Janbu simplificado y 1 de Janbu corregido, como mucho un 0,11 %, todas en el 03 Sarma 005 con
    tolerancia 0,005;
  - ninguna es la crítica.
- **El fixture de James Bay mezclaba dos convenios** (regla 6, aprobado por la propietaria antes de tocarlo).
  - `_positioned_slices` (`tests/test_james_bay_v1158.py`; Duncan, Wright y Brandon 2014, fig. 7.29) colocaba las
    dovelas sobre la superficie reconstruida, pero con el α del libro, que es el signo contrario a su propia cuerda.
    El rebanador escribe siempre el de la cuerda, `atan(dy/dx)`.
  - Con la regla vieja no se veía, porque ΣW·sinα solo lee ángulos. Con la nueva, el sentido sale de la geometría, y
    Bishop pasó de 1,1279 a 1,0148 en ese fixture.
  - Con el ángulo de la cuerda, Bishop da 1,1279 con las dos reglas. Spencer pasa de 1,1751 a 1,1744 (publicado:
    1,17; el test pide 1 %) y GLE de 1,1560 a 1,1561.
  - Lo cazó, de rebote, `test_and_its_share_is_small_but_not_zero`, que lee la cuota de la normal de esa superficie.
- **`TestPastTheCeilingTheRecursionStopsMeaning`** (`tests/test_phi_zero_general_branch_v1190.py`) fijaba el colapso
  de 77–78° a propósito, «para que ninguna versión lo cambie sin decirlo». Esta versión lo cambia y lo dice:
  - `test_the_sweep_has_a_wall_and_it_is_past_the_ceiling` pasa a ser `test_the_sweep_has_no_wall_up_to_the_ceiling`;
  - `test_a_collapsed_factor_is_still_reported_as_converged` pasa a ser
    `test_the_factor_at_78_reproduces_its_own_pass`.

  El prompt de D168 decía que lo que fija ese archivo no se movía; esta clase era la excepción que el propio archivo
  anunciaba.
- **Dicho y no tocado:**
  - `design_actions.sliding_sense`, el sentido con el que los coeficientes parciales deciden qué peso es favorable,
    sigue leyendo ΣW·sinα en toda superficie y para todo método. En una poligonal puede discrepar igual que aquí.
    Queda dicho, sin ficha.
  - Spencer y GLE no dan factor a 78° («all sampled λ diverged»), con sus propios sentidos. No se ha mirado si es el
    mismo mecanismo.

## 1. El cambio

- `ogr_slip2d/methods/bishop.py`:
  - `general_slide_sense(project, surface, slices, kh, kv)` devuelve `-rotation_sense(axis_for(...), s_list, w)`,
    con los mismos pesos (`slice_forces(s, kh, kv).w_total`) y el mismo eje con que se construye el balance. El
    sentido es así exactamente el de ese balance.
  - `compute_fos` lo usa fuera del círculo, antes de resolver los soportes, que dependen del sentido.
  - Interruptor de módulo: `GENERAL_SENSE_FROM_ROTATION = True`.
  - El círculo no cambia: allí las dos lecturas son la misma por geometría (sinα = (x − xc)/R).
  - El retroanálisis de Bishop solo admite círculos, así que no le afecta.
- **D169**: un comentario en el criterio de `_general_moment_fos` y otro en Janbu dicen que el paso es absoluto a
  propósito, por qué y qué deja pasar. El `it > 1` de v0.1.100 sigue igual.
- `tests/test_james_bay_v1158.py`: el ángulo de la cuerda en `_positioned_slices`, con su porqué.
- **Versión** en los siete sitios.

## 2. Tests

- `tests/test_bishop_general_slide_sense_v1534.py` (8 tests, menos de 1 s cada uno):
  - **la identidad**: en todas las dovelas, el cortante del equilibrio vertical y el del balance de momentos tienen
    el mismo sentido, a 60, 76,445, 76,45 y 78°;
  - en el círculo, las dos lecturas del sentido coinciden;
  - no hay salto entre 76,445 y 76,45° (relativo < 1e-3);
  - a 78° no sale el atractor (> 0,5), y apretar la tolerancia a 1e-8 mueve el factor menos de 1e-3;
  - regla 7: con el interruptor apagado vuelve el 0,002303, y donde las lecturas coinciden el factor es igual bit a
    bit con el interruptor encendido y apagado;
  - con el comportamiento de 0.1.533 (interruptor apagado en el módulo) fallan 4 de los 8: los 4 que lo dicen.
- `tests/test_james_bay_v1158.py`, clase nueva `TestThePositionedSlicesUseTheSlicersConvention`: el ángulo es el de
  la cuerda, y Bishop da lo mismo con el interruptor encendido y apagado.

## 3. Banco

- `02/_tools/censo_d168_d169.py`, que solo mide:
  - el barrido fino con los dos sentidos;
  - las poblaciones de D168 y D169;
  - y desde esta versión, `--ab`: cada búsqueda con el interruptor encendido, apagado y encendido otra vez.
- `INTERRUPTORES` de `elegibilidad_critica_d155.py` lleva `GENERAL_SENSE_FROM_ROTATION` (0, 1, 534).
- `d168()` (CUBIERTO POR TEST) y `d169()` (CIERRE DOCUMENTAL) en el `verificar_cierres.py` del 02.

## 4. Interfaz (guía de interfaz)

No aplica: no hay acción, diálogo, mensaje ni control nuevos, y ningún texto nuevo visible. El sentido de
deslizamiento no se enseña en ninguna ventana.

## 5. Cierre de D168 y D169, 2026-11-29

- **El banco**, con 0.1.534 instalado (702c03e, ogr-core 0.2.17):
  - `verificar_cierres.py D168 D169` del 02 da CUBIERTO POR TEST (D168) y CIERRE DOCUMENTAL (D169). Contra el árbol
    de 0.1.533 (un worktree en `PYTHONPATH`), los dos salen NO SE SOSTIENE: discriminan.
  - El 02 entero en seco: 54 veredictos distintos de lo archivado. Los 53 que no son D168 dan el mismo veredicto
    contra 0.1.533, así que ninguno es de esta versión. 26 revientan por código que ya no está en el repositorio
    (spec 010), y entre ellos siguen D261 y D69, ya dichos en 0.1.533.
  - La raíz entera en seco (216 comprobaciones): 39 veredictos distintos de lo archivado. Son las 38 bajadas de D471
    y D389, y las 39 dan lo mismo contra 0.1.533.
    - D389 solo baja dentro de una corrida con las 216 seguidas, que deja 9280 resultados retenidos en el proceso.
      Sola da CUBIERTO POR TEST con los dos árboles: es estado del proceso, no del motor.
    - `discriminar_vc.py` ya no sirve: quita de `sys.path` todo lo que contiene «OGR-Slip2D», y el `.venv`, que trae
      `ogr_core`, vive dentro. Se usó un driver propio que lo conserva, en el scratchpad de la sesión. Queda dicho,
      sin ficha.
  - Los pasos siguientes:
    1. `instantanea.py 0.1.534` del 02;
    2. `retirar_cerrados.py --escribir D168 D169`, que retira 2 secciones y escribe 2 renglones en el índice. Las dos
       llevan delante la medida de 0.1.533 y el mecanismo real;
    3. la poda de `PAQUETES`: P3 queda vacío;
    4. el tachado de D168 y D169 en la cadena de P3;
    5. `generar_prompts.py`: 19 prompts, y las 2 FALTA, D469 y D470, son anteriores.
  - `auditoria_invariantes.py` da 0 ERROR en la raíz y en el 02. Después, `instantanea.py 0.1.534 --forzar` del 02.
