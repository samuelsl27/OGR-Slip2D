# OGR Slip2D v0.1.535

**D254 cerrada: una búsqueda de λ que no cierra se resuelve otra vez, una sola, con las dos ramas convergidas cien
veces más finas que la tolerancia.** La aceptación exterior sigue siendo `|F_f − F_m| < tolerancia`. En el Block
Search de Sarma 3, Spencer perdía 133 candidatas por `lambda_not_closed`, y entre ellas la crítica de Bishop. Ahora
las cierra todas y su mínimo baja de 2,224077 a 1,591288, sobre la misma superficie que Bishop.
**D143 se cierra documental**: el recorte de λ en −0,1 (v0.1.106) sostiene el banco, medido en el mismo censo. Sale
una ficha nueva, **D473**: un `min_lambda` por debajo de −1,5 no hace nada.

## 0. Lo que se encontró

- **Las dos fichas se reprodujeron al dígito en 0.1.534**:
  - D143: la poligonal del 70 da lo mismo con −0,1, −1,5 y −3,0, y con −3,0 la rejilla sigue empezando en −1,5;
  - D254: `lambda_not_closed` en la candidata de cuatro vértices («0.0156 at λ = 0.507382, bracket 1.44e-15 after
    56 iterations»). F_m vale 1,839938 y 1,799984 a los dos lados, y converge a 1,80294 con 10⁻⁹ desde los tres
    arranques;
  - `SARMA3_BLOQUE_0.1.534` es idéntico al de 0.1.485.
- **Un censo de todas las evaluaciones de Spencer y GLE del banco**, sobre 0.1.534 y antes de tocar el motor:
  - herramienta `_tools/censo_lambda_d143_d254.py` de la raíz del banco, que solo mide;
  - Spencer: 182 modelos y 1 989 682 evaluaciones; GLE: 141 modelos y 1 483 940;
  - en serie dentro de cada proceso, porque un espía no cruza a los hijos del pool (D375);
  - salidas en `_auditoria/P2_D143_D254/censo_0.1.534.md` y `censo_0.1.534_gle_morgenstern_price.md`.
- **Camino equivocado 1: la primera corrida del censo no midió GLE.** Filtraba los modelos por `"gle"` y el
  identificador es `gle_morgenstern_price`. Se vio porque el `.md` no tenía ni una clave de GLE. Se corrigió y GLE se
  midió aparte, con `--metodo`.
- **D143: el recorte sostiene el banco, y no por el coste.**
  - Con `min_lambda` = −1,5, las superficies encuentran una **segunda raíz con λ negativo**. Hoy pasa como convergida
    y admisible, y casi siempre está más abajo: bajan de F 39 805 de Spencer (39 799 de ellas con λ < −0,1) y
    18 956 de GLE (18 948);
  - el mínimo de las evaluaciones baja en 37 modelos de Spencer y en 23 de GLE, y donde hay referencia publicada se
    aleja de ella:

    | modelo | método | hoy | con −1,5 | publicado |
    |---|---|---|---|---|
    | 079 `modelo_1_path` | Spencer | 1,405 | 0,498 | 1,361 |
    | 079 `modelo_1_path` | GLE | 1,433 | 0,645 | 1,373 |
    | 014 `modelo_path` | Spencer | 1,416 | 0,723 | 1,386 |
    | 103 (c_u2/c_u1 = 1,4) | Spencer | 1,217 | 0,517 | 1,215 |
    | 007 | GLE | 1,282 | 0,479 | 1,246 |
    | 075 `modelo_bloque` | GLE | 1,177 | 0,186 | 1,142 |

  - el coste también sube (pasadas de `solve_branch` +75 % en Spencer y +49 % en GLE; llamadas +59 % y +57 %), pero
    es el argumento menor.

  **Decisión de la propietaria: A.** El recorte se queda y la razón queda escrita aquí. El paso 4 de la ficha (un
  `min_lambda` < −1,5 no hace nada, porque lo recorta `_LAMBDA_SHAPE`, y eso choca con la regla 7) **va a D473**, sin
  versión.
- **D254: dónde está el fallo.**
  - `GLESystem` paraba cada rama en `|F_new − F_old| < tolerancia`, **la misma** tolerancia con la que la búsqueda
    exterior cierra `|g|`;
  - un punto fijo que contrae con razón r para hasta a `tol·r/(1−r)` de su raíz (Isaacson y Keller 1966, §3.1). Con
    r cerca de 1, el error de las ramas es más ancho que la banda que busca el bucle exterior, y de qué lado cae
    depende del arranque;
  - por eso g es discontinua a la tolerancia interna y continua por debajo de ella.
- **Camino equivocado 2: el disparador del plan era el corte en el suelo del double (D153), y la candidata no llega a
  él.** Su horquilla mide 1,44·10⁻¹⁵, unos 13 ulp, y el bucle se queda sin `max_iterations` antes. El censo había
  separado los casos por anchura (< 10⁻¹²), no por ese corte, y había medido el afinado interno en **todas** las
  `lambda_not_closed`. El reintento salta en la salida que responde `lambda_not_closed`, sin constante de anchura.
- **El reintento cierra raíces de verdad, aunque su F dependa de la tolerancia interna.**
  - En unos 100 de los 592 casos estrechos de Spencer, el F recuperado se mueve más de un 0,1 % entre los factores
    ×0,01 y ×0,001, y a veces hasta un 27 %; frente a la raíz con las dos tolerancias a 10⁻⁶, la mediana es del 1 %
    con tolerancia 0,005 y llega al 38 % con 10⁻⁴. Era la objeción contra la opción A.
  - **Identidad de D146 en la candidata**: en la λ que devuelve el reintento, las dos ramas convergidas a 10⁻¹⁰
    difieren entre 8·10⁻⁴ y 2,3·10⁻³ para los factores 0,1, 0,01 y 0,001, todo por debajo de 0,005. Es una raíz.
  - La dispersión de F (1,5735 / 1,5913 / 1,5939, frente a 1,563770 con todo a 10⁻⁶) es la banda que la tolerancia
    exterior permite donde g apenas varía con λ. En el 104 sísmico, ni siquiera 10⁻⁶ y 10⁻⁷ con las dos tolerancias
    coinciden (2,2261 frente a 2,2819). Una superficie que cierra a la primera tiene la misma incertidumbre.
  - **Decisión (delegada por la propietaria): A sin guarda, con factor 0,01.** Una guarda de estabilidad trataría lo
    recuperado con más dureza que lo que converge a la primera. El 0,01 está dos órdenes por debajo de la banda; con
    0,1, 0,01 y 0,001 se cierran casi las mismas (551, 545 y 544 de las 592).
- **El criterio de cierre del prompt de D254 estaba mal planteado.** Pedía F a menos de 5·10⁻³ de 1,563770, y ese
  valor sale de cambiar las dos tolerancias a la vez. Con la tolerancia exterior en 0,005 la candidata da 1,591288.
  El cierre se comprueba con la identidad, no con esa cifra.
- **Un error que encontró su propio test: recursión sin fin.** La primera guarda anti-recursión miraba el **valor**
  del factor (≠ 1). Con `UNCLOSED_REFINE_FACTOR` = 1, el reintento se reintentaba sin fin. Ahora la marca es que el
  factor esté en la instancia, sea cual sea su valor.
- **Un error que encontró el A/B: `Spencer.compute_fos.__wrapped__` se leía al llamar.** Cualquier espía que envuelva
  el atributo de la clase con una función normal (lo hacen todas las herramientas de A/B del banco) lo rompía con
  `AttributeError`. El cuerpo sin decorar se toma una vez al importar (`_UNDECORATED_COMPUTE`), y un test lo
  protege.
- **La revisión adversaria encontró un hueco: el reintento podía publicar por la salida de reserva.**
  - El reintento repite la búsqueda entera, rejilla incluida. Con las ramas más finas puede desaparecer el cambio de
    signo que el primer intento había encontrado con ruido de ramas, y entonces la búsqueda sale por la reserva;
  - allí `converged` es `residual < FALLBACK_RESIDUAL_LIMIT`, es decir 0,02, cuatro veces el 0,005 del caso;
  - en el censo pasaba en 6 superficies de Spencer y 1 de GLE, y en ninguna de Sarma 3;
  - ahora un reintento solo cuenta si cierra por la salida con horquilla. Además, un `ArithmeticError` que solo
    alcanzan las ramas finas devuelve el primer resultado, en vez de convertirlo en `non_physical`.
  - Los otros hallazgos, todos bajos, se quedan como están, y se dicen aquí:
    - en una superficie que no cierra, el coste de los reintentos que fallan se duplica (unos 2000 de Spencer y
      1400 de GLE en el banco);
    - un espía que capture «el sistema» ve dos;
    - el cuerpo del reintento queda fijado al importar;
    - un método compartido entre hilos sería un riesgo, pero no hay ninguno: cada búsqueda construye el suyo.
- **Los testigos de D146 y D153 cierran con el reintento**, que es lo que la refutación de D146 predecía («las
  tolerancias finas cierran cerca de 0,5594»): el círculo de Spencer cierra en 0,559400, sobre una raíz (la
  identidad se cumple en los dos). Esos archivos tratan de la salida que no cierra, así que `_pair_off` apaga también
  el reintento, dicho en su docstring. Sin eso fallaban 16 casos de `test_lambda_closure_v1180` y
  `test_lambda_floor_v1184`.

## 1. Lo que cambia

- `ogr_slip2d/interslice.py`:
  - interruptor `LAMBDA_UNCLOSED_REFINE` (molde de `BRANCH_RESCUE`; apagado, la búsqueda de λ es la de 0.1.534 bit a
    bit);
  - constante `UNCLOSED_REFINE_FACTOR = 0.01`;
  - ayudante compartido `refine_unclosed_lambda`. Si el reintento cierra, lo devuelve con `lambda_refined_tolerance` y
    `lambda_first_attempt_iterations` en `details` (`iterations` y los contadores son los del reintento, el que da el
    factor). Si no cierra, deja intacto el primer resultado.
- `ogr_slip2d/methods/base.py`: `LEMMethod._inner_tolerance_factor = 1.0`, que solo cambia durante un reintento y se
  devuelve al valor de la clase.
- `ogr_slip2d/methods/spencer.py` y `gle.py`:
  - `GLESystem(tolerance=self.tolerance * self._inner_tolerance_factor)`;
  - la salida que responde `lambda_not_closed` pasa por el ayudante;
  - `_UNDECORATED_COMPUTE` al final de cada módulo.
- No se toca la aceptación de D116, `FALLBACK_RESIDUAL_LIMIT`, la estimación `tol·r/(1−r)` (descartada en 0.1.172)
  ni la salida `no_lambda_bracket`, que es otra cosa.

## 2. Medido con la versión

- **Block Search de Sarma 3** (`_auditoria/SARMA3_BLOQUE_0.1.535.*`):

  | | 0.1.534 | 0.1.535 |
  |---|---|---|
  | Spencer: válidas | 2800 | 2933 |
  | Spencer: `lambda_not_closed` | 133 | 0 |
  | Spencer: mínimo | 2,224077 | 1,591288 |
  | ¿pierde la crítica de Bishop? | sí | no |
  | GLE: válidas | 2897 | 2911 |
  | GLE: `lambda_not_closed` | 16 | 2 |
  | GLE: mínimo | 1,323030 | sin cambio |

- **A/B en el mismo proceso** (encendido / apagado / encendido, las 5870 evaluaciones de Spencer y GLE de esa
  búsqueda):
  - ninguna válida con el interruptor apagado cambia de F;
  - 147 recuperadas y 0 perdidas;
  - las dos corridas encendidas, idénticas.
- **En el banco entero** (censo de 0.1.534 con el afinado ×0,01, que reproduce el reintento bit a bit en la
  candidata: 1,5912881296705221):
  - cierran por la salida con horquilla 652 de las 2730 de Spencer y 87 de las 1480 de GLE. Otras 6 y 1 «cerraban»
    solo por la salida de reserva, y se rechazan (véase abajo);
  - ninguna `lambda_not_closed` era crítica;
  - el único mínimo que baja es el del Block Search de Sarma 3 en Spencer.

## 3. Tests

`tests/test_lambda_unclosed_refine_v1535.py`, 12 casos. El modelo de Sarma 3 se reconstruye en literal y
reproduce el `.ogr` del banco bit a bit.

- **La candidata cierra.** Converge, publica la tolerancia del reintento y guarda las 56 iteraciones del primer
  intento.
- **Identidad de D146.** En la λ que devuelve el reintento, las ramas a 10⁻¹⁰ difieren menos que la tolerancia.
  Se comprueba en la candidata y en los testigos de D146 (Spencer) y D153 (GLE).
- **Regla 7.** Apagado vuelve la salida de 0.1.534, y un reintento que no cierra no cambia nada.
- **Robustez.** Un espía sobre la clase no lo rompe, y el factor se devuelve a la clase.
- **Solo cuenta la salida con horquilla**, con stubs: la reserva y el desbordamiento devuelven el primer resultado,
  y hay un control que sí publica.
- **Control.** GLE cierra la misma candidata a la primera y sale idéntica con el interruptor encendido y apagado.

Con el ayudante mutado para devolver siempre el primer resultado fallan 5 de los 8 casos que había entonces. Los 3
que pasan son los de control.

`tests/test_lambda_closure_v1180.py`: `_pair_off` apaga también el reintento (véase la sección 0).

**Suite entera con `--jobs 4`:** 7830 casos, 7828 pasan, 0 fallan, 2 saltados, sin fugas ni tramos muertos. La última
serie en verde fue hace 90 commits (7aff40b): todavía no toca.

Versión en siete sitios.

## 4. Cierre de D143 y D254, 2026-11-29

- **`d143()` y `d254()` en el `verificar_cierres.py` de la raíz**, junto al censo que leen:
  - D143 da **CIERRE DOCUMENTAL**. Lee el resumen del censo (`_auditoria/P2_D143_D254/resumen_0.1.534.json`, de
    `_tools/resumen_censo_d143_d254.py`) y comprueba en vivo que la rejilla empieza en −0,1. Con el árbol de 0.1.534
    sale igual, que es lo que toca a un cierre documental: el motor no cambia;
  - D254 da **CUBIERTO POR TEST**: la candidata del modelo del banco cierra en 1,591288, con las ramas a 10⁻¹⁰ en
    |g| = 2,1·10⁻³ < 0,005; apagado vuelve `lambda_not_closed`; `SARMA3_BLOQUE_0.1.535` está sin
    `lambda_not_closed` en Spencer. Contra el árbol de 0.1.534 (worktree de 14200a7, con el `ogr_slip2d` importado
    de él) sale **SIGUE ABIERTO**.
- **Una corrección a la sección 0:** los mínimos de Spencer que baja −1,5 son **37**, no 38. La primera cuenta
  incluía Sarma 3, que solo se movía con el afinado de D254 (su mínimo con −1,5 es el de hoy).
- **El censo crudo va fuera de la instantánea.** Los `.jsonl` y `.json` (520 MB) pasan a
  `_auditoria/P2_D143_D254_crudo/`, que entra en `FUERA_DE_AUDITORIA` de `_tools/instantanea.py`, por la misma
  razón que `COMPUTO`. El resumen, los `.md` y los registros se quedan en `_auditoria/P2_D143_D254/` y sí se
  copian; el censo y el resumen escriben y leen ya de la carpeta nueva.
- **D473 abierta** (P2, sin versión): un `min_lambda` por debajo de −1,5 no hace nada.
- **Pasos del banco:**
  1. `instantanea.py 0.1.535` de la raíz (2284 archivos, 81,1 MB);
  2. `retirar_cerrados.py --escribir D143 D254`: 2 secciones y 2 renglones en el índice;
  3. `PAQUETES` de P2 podado a D465 y D473, y la cadena tachada;
  4. `generar_prompts.py`: 18 prompts. Hay 3 FALTA: D469 y D470, que son anteriores, y D473, que es nueva y no
     tiene prompt largo;
  5. `auditoria_invariantes.py`: 0 ERROR en la raíz y en el 02;
  6. `instantanea.py 0.1.535 --forzar`.
- **Pendiente de la tanda:** los dos `verificar_cierres.py` enteros en seco se corren al cerrar D465, que es el
  siguiente cambio de motor. Así una sola corrida cubre las dos versiones.
