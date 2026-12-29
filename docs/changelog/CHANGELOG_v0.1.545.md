# OGR Slip2D v0.1.545

**D469 (paquete P10).** Una dovela cuyo tope contiene un vértice del terreno (un escalón, una esquina) ya no lee
agua libre sobre la **cuerda** de su tope. La integra a lo largo del terreno real, tramo a tramo, con la misma
integración que ya usaban las cuñas de Sarma. Una dovela sin vértice del terreno dentro se carga como antes, al
bit. **Mueve el 059**, por decisión de la propietaria.

## 0. Lo que se encontró

- **La medida de la ficha se reproduce con 0.1.544**, entera. En el bloque (escalón de 10 a 20 en x = 50, freático
  a 5 delante y a 17 detrás, sin agua libre en ningún sitio), con 97 dovelas, la de 49,83 a 50,34 lleva 196,2 kN/m
  y 10,1483 de peso de agua. El barrido de 20 a 120 dovelas da agua en 36 de 101 rebanados. En el círculo publicado
  del 059, la dovela 28 lleva 0,888 lbf/ft y 5,70 que no existen.
- **El sentido del error.** El agua fantasma empuja la masa contra el talud y **sube** el factor: Spencer 2,6128
  con la cuerda frente a 2,3175 sin agua en el bloque con 97 dovelas (+12,7 %). Es el lado inseguro.
- **Una identidad que delató una compensación.** `test_ordinary_ponded_v1217` comprueba que un talud sumergido da el
  factor del mismo talud con pesos sumergidos (Duncan, Wright y Brandon 2014, §14.6). En la poligonal del problema
  70, con 50 dovelas, la brecha pasó de 7e-7 a 1,38e-4 y el test cayó. Medido:
  - con el arreglo, el balance vertical de **todas** las dovelas, W + agua − u·b, es exactamente el W′ del modelo
    sumergido. Con la cuerda no lo era: la dovela de la esquina de coronación (105, 45) llevaba 4,35 lbf/ft de agua
    de más;
  - lo que queda de brecha es discretización de las resultantes horizontales, de segundo orden y de un solo signo.
    En la poligonal con el Ordinario: 1,38e-4, 3,4e-5, 8,6e-6 y 2,2e-6 con 50, 100, 200 y 400 dovelas. Con la
    cuerda era errática: +7e-7, −2,2e-5, −7e-6 y −7,7e-7;
  - el 7e-7 con 50 dovelas, que el test fijaba a 1e-5, era el agua fantasma compensando esa discretización.

  Decisión de la propietaria (2026-12-05): la poligonal pasa al criterio que ya tenía el círculo del mismo archivo,
  brecha bajo 2e-4 con 50 dovelas y menor que un cuarto de esa con 200. La cabecera lo cuenta.
- **El 059 se mueve, y su dinámica de λ no.** A/B en el mismo proceso con el interruptor:
  - el círculo publicado pasa de 0,5592600533686025 a 0,5592039886184872 (−1,0e-4; la emulación E1 de la ficha
    daba …4781). Sigue convergiendo, con λ de 0,5508699 a 0,5508393;
  - la aceptación de D145 admite el atractor en la pasada 27, como antes (0,557124544 → 0,557074964);
  - con D145 apagado, el prematuro entra en la pasada 11 (0,552329138 → 0,552273782), y la salida sigue siendo
    inválida (0,5559372612135651 → 0,555828374949494);
  - lo único distinto es el reparto de los 13 dobles adyacentes con D145 apagado: ahora van los 13 al prematuro. El
    propio test lo documenta como fenómeno de un bit, que en Linux ya era así.
- **Una desviación del plan, a propósito.** El plan leía el nivel de un tramo VERTICAL del tope del lado expuesto de
  la cara. No hace falta y lo complicaba:
  - la cara es de D468, que corta en una cara con agua delante y le pone su empuje cerrado. Con D468 encendido, una
    cara dentro de una dovela no tiene agua delante;
  - contarla aquí habría hecho que, con D468 apagado, la dovela que contiene la cara llevara el empuje, y su test de
    la regla 7 dejaría de distinguir el interruptor.

  Así que el tramo vertical no suma nada en la integración del tope, y el *docstring* lo dice.

## 1. Qué cambia

- **`ogr_slip2d/ponded_top.py`, módulo nuevo.** Recibe, movido al bit desde `sarma/wedges.py`, lo que integraba el
  agua libre del tope de una cuña: `_GL`, `_FIELD_PIECES`, `_segment_hits`, `_stretches`, `_gauss_points`, y el
  bucle por tramo como `segment_ponded_water` y `water_lines`.
  - Gauss–Legendre de dos puntos por tramo donde la profundidad es lineal (Abramowitz y Stegun 1964, 25.4.29).
  - `wedges.py` lo importa: las cuñas no se mueven (los tests de Sarma, en verde).
  - No puede vivir en `slicer.py`, porque `wedges` ya importa el rebanador y la importación sería circular.
- **`slicer._apply_ponded_water`** recibe los vértices del terreno, calculados una vez por superficie.
  - Una bisección por dovela mira si el tope contiene alguno a más de la tolerancia del modelo de sus lados.
  - Si lo contiene, `_ponded_water_on_ground` integra el tope real tramo a tramo. Cada tramo suma su componente
    horizontal en la cota de su propio centroide de presión.
  - La componente vertical sigue en el centro de la dovela, como con la cuerda, porque `water_weight` no tiene brazo
    propio. Es una aproximación de segundo orden, declarada en el *docstring* y no corregida.
  - Si no hay agua que pueda posarse (ni líneas de agua, ni nivel en los dos lados ni en el centro), sale sin
    trabajo.
- **El interruptor `PONDED_WATER_ON_REAL_GROUND`**, leído en el momento de la llamada, sirve para el A/B y para el
  test de la regla 7. Apagado, el rebanado es el de 0.1.544 al bit (medido en el bloque, en el 059 y en el
  sondeo).
- **Los *docstrings*** de `_wet_faces` y `_apply_interior_face_water` ya no describen el defecto como abierto.

## 2. Los tests

- **Nuevo, `tests/test_ponded_real_ground_d469_v1545.py`** (7 casos, unos 2 s). La cabecera cuenta el invariante y
  todo se contrasta con identidades:
  - el bloque sin agua en ninguna dovela, con 20 a 120 dovelas;
  - su Spencer igual al que da el rebanador sin agua libre, al bit;
  - el 059 sin agua en su círculo publicado, por la puerta de la búsqueda, y su dovela 28 como testigo con el
    interruptor apagado;
  - en el problema 70 sumergido, el balance vertical de cada dovela igual a W′;
  - el agua y el empuje de la dovela de la esquina, calculados a mano (γw·∫(75 − y) dx y γw·d̄·Δy);
  - el control: solo cambian las dovelas con un vértice dentro;
  - la regla 7.

  Contra el motor de 0.1.544 caen los 7: cinco por comportamiento y los dos del interruptor porque este no existe.
- **`test_ordinary_ponded_v1217.py`:** la poligonal pasa al criterio del círculo (§0), con la medida en la cabecera.
- **`test_lambda_closure_v1180.py`:** los cuatro números del 059 reescritos con el porqué y su valor anterior.
  `NO_MOVE` sigue en 1e-12. En `test_lambda_floor_v1184.py`, la cita del número.
- **`test_interior_face_ponded_d468_v1519.py`:** la cabecera que daba D469 por abierto.

## 3. El coste

- El A/B en el mismo proceso (300 círculos del 059, encendido, apagado, encendido, apagado, encendido) no resuelve:
  los tres controles encendidos difieren un 10 % entre sí (0,405 a 0,449 s), más que el efecto.
- Manda el razonamiento. Por la vía integrada pasan 220 de 8200 dovelas (2,7 %). Es el peor caso: un freático
  pegado al terreno, con agua en cada esquina. El resto paga una bisección por dovela.
- Del orden del 3 % en ese modelo y nada medible sin agua libre.

## 4. Lo que se dice y no se arregla (regla 6)

- **La cuerda del tope como «terreno» tiene otros tres consumidores.** D474 hace la misma pregunta para la
  pendiente. Leídos, no medidos:
  - la presión intersticial de la base con Ru (`slicer.py`, `ground_surface_y=top_y_mid`, que en el núcleo suma
    `ponded_depth_at` a σv);
  - `excess_at`;
  - el Δσv del desembalse rápido (`rapid_drawdown.py`, `y_ground = s.top_y_mid`).

  Propongo una ficha nueva para los tres.
- **Las cuñas de Sarma leen el nivel de un tramo vertical en su x exacta**, donde el freático quebrado del bloque
  tiene dos valores. Hoy dan 0 en el bloque y 240,345 en el de D468, como piden sus tests. Con la geometría en
  espejo el nivel en x = 50 podría ser el de detrás. Leído, no medido.

## 5. La suite

- **Por áreas, antes de la entera:** agua libre, caras, λ, Sarma, las validaciones `reference_validation`,
  desembalse y rebanador, 495 casos en verde.
- **Entera, con `--jobs 4`**, contra la etiqueta instalada (`shared: ogr_core 0.2.21 … (installed, no git tree)`):
  7903 casos, 7901 pasan, **0 fallos**, 2 saltados, sin fugas ni tramos muertos. README: 7894 → 7901.
- Avisó de dos archivos lentos fuera de `tests/_slow.txt`: `test_sarma_sweep_v1487.py` (166 s) y
  `test_optimize_weak_layer_v1528.py` (113 s). Esta corrida compartió la máquina con el A/B del banco y con el
  verificador del 02. Con 0.1.544, sola, no avisó de ninguno, así que no reescribo la lista.
- La última serie en verde fue hace 17 commits (`6316ce1`).

## 6. El banco (2026-12-05)

- **Las medidas de la ficha, re-tomadas con 0.1.545** en `_auditoria/P10_D469/`:
  - `medir_d469_0.1.545.log`: 0 de agua con 30, 31 y 97 dovelas, 0 de 101 en el barrido, el factor igual con y sin
    `_apply_ponded_water`, y Sarma en 0;
  - `medir_d469_059_0.1.545.log`: el modelo del test da 0,5592039886184872, y el `modelo.ogr`, 0,7563044760198258.
    E1 y E0 coinciden con ellos a 1e-14;
  - `censo_d469_0.1.545.log`: el mismo censo de caras.

  Los dos scripts que anulaban `_apply_ponded_water` con una función de dos argumentos aceptan ahora la firma
  nueva.
- **El A/B en disco** (`ab_d469.py`, con `PYTHONPATH` a cada árbol; `__file__` impreso):
  - el 092, `modelo.ogr` y `modelo_sin_conexion.ogr`: idénticos;
  - el `modelo.ogr` del 059: solo se mueve la crítica del Ordinario, de 0,812209 a 0,812141 en la misma
    superficie.
- **El sondeo de críticas, nuevo** (`sondeo_criticas_d469.py`). Recorre los `resultados*.json` de 02, 03, 06 y 07
  y rebana cada crítica archivada con el interruptor encendido y apagado:
  - 70 modelos con agua posible y 190 críticas; 66 con alguna dovela distinta, todas del 02 (13 problemas);
  - el factor se mueve como mucho +6,0e-4 (el 010), con mediana 5e-7; 26 suben, 8 bajan y 32 no se mueven;
  - ninguna cambia de válida a inválida;
  - con el interruptor apagado, el factor es el archivado en todas.
- **Los verificadores.**
  - El de la raíz, entero: 225 comprobaciones, ninguna baja. `d469()` da **CUBIERTO POR TEST**. Con el interruptor
    apagado da SIGUE ABIERTO con los números de la ficha: 196,2 y 10,1483, 36 de 101 y el 059 viejo. `d468()` y
    `d450()` siguen igual.
  - El del 02, entero y en seco: bajaban D213 y D72, las dos por D469 (con el interruptor apagado se sostienen).
    - **D213:** `d213()` pasa al criterio del círculo, como el test (decisión de la propietaria), y sigue en
      CUBIERTO POR TEST.
    - **D72:** cierre documental del 028. Su `medir_d72` da ahora +1,124 % y −3,724 % frente a los +1,13 % y
      −3,69 % archivados, que también cita el resumen del `referencia.json` del 028. **No se reescribe**, por
      decisión de la propietaria: la fusión conserva el cierre archivado, y se arregla en la **re-corrida de los 13
      problemas del 02** que mueve D469, que queda pendiente.
- **El cierre de la ficha:**
  - D469 queda retirada de `ERRORES_Y_DISCREPANCIAS.md`, con la historia en `Evaluaciones/0.1.545/` de la raíz y
    la instantánea rehecha con `--forzar`;
  - podada de `PAQUETES` y tachada en la cadena: en P10 queda D474;
  - `PROMPTS_RESOLUCION.md`: 1 prompt largo (D474), 0 FALTA;
  - las auditorías de la raíz y del 02 dan 0 ERROR.
