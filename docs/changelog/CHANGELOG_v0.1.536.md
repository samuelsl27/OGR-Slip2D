# OGR Slip2D v0.1.536

**D465 cerrada: Lowe-Karafiath inclina la fuerza de un contacto con la media de las pendientes de sus dos dovelas,
no con la media de sus ángulos.** La base del contacto tiene la inclinación α_k = atan(½(tan α_a + tan α_b)), el
tope β_k la misma fórmula sobre el terreno, y el contacto θ_k = ½(α_k + β_k). En el Ej_2, los 24 contactos interiores
quedan a ≤ 4·10⁻⁴° de la tabla que publica la referencia; con la media de los ángulos (D222), el contacto 24 se iba
1,749°. **Corps of Engineers #2 se queda con la media de los ángulos**, por decisión de la propietaria: junto a una
cara vertical seca del terreno dentro de una dovela, la media de las pendientes lo dispara. El hueco de 3,1 kPa de
σ′ junto a la coronación **no** vive en el ángulo y se cierra como documental.

## 0. Lo que se encontró

- **La ficha se reprodujo al dígito en 0.1.534**: F 0,706731, un hueco de 3,233 kPa en la dovela 24 y −1,7494° en
  el contacto 24. Los contactos 2 a 21 quedaban a ≤ 0,033°.
- **Las fuentes no dicen cómo leer un vértice del terreno dentro de una dovela.**
  - EM 1110-2-1902 §C-4a y Duncan, Wright y Brandon (2014, tabla 6.1 y fig. 6.14) ponen la inclinación «en cada
    contacto vertical entre dovelas», y nada más.
  - La documentación en línea de la referencia solo da la lista de métodos.
  - Así que la regla sale de la tabla publicada, que es la referencia externa (regla 1), y el código lo dice.
- **Las candidatas que se midieron en la PARADA 1** (`02/_tools/theta_coronacion_d465.py`, con parches sobre 0.1.534):

  | candidata | peor contacto frente a la tabla |
  |---|---|
  | el tramo del terreno que ocupa más ancho de la dovela | +0,6255° |
  | la tangente del terreno en el centro de la dovela | −1,0419° |
  | la pendiente en el propio contacto | −12,29°, en el 24 |
  | la cuerda sobre las dos dovelas (`cuerda_doble`) | contactos 2 a 25 a ≤ 4·10⁻⁴°, salvo el 20 (0,012°) |

  La cuerda fue la elegida en la PARADA 1 (decisión delegada por la propietaria).
- **Camino equivocado 1: la cuerda pondera cada pendiente por el ancho de su dovela, y la tabla no.**
  - Al pasar la regla al motor, el contacto 20 seguía a 0,012°. Es justo donde las dovelas pasan de 1,047 a 1,0152
    de ancho.
  - La media de las tangentes **sin ponderar** lo deja en 0,0000°, y deja los 24 contactos a ≤ 4·10⁻⁴°.
  - Con anchos iguales las dos reglas dan el mismo número, así que la medida de la PARADA 1 no podía distinguirlas.
  - El test conserva el caso, para que nadie «simplifique» una regla en la otra.
- **Camino equivocado 2: la regla iba también a Corps #2.** Lo encontró la revisión adversaria (regla 6).
  - El rebanador solo corta en las caras verticales con agua (D468). Una cara seca puede caer dentro de una dovela,
    cuyo tope lee entonces unos 79°.
  - La media de las tangentes lleva sus dos contactos a unos 70°; la media de los ángulos los dejaba en 40–51°.
  - Se midió en un talud con un escalón seco de 3 m: en un círculo, Corps #2 pasaba de 2,310 a **4,796**, y otro
    círculo (3,070) se perdía contra el techo de 5,0 de su rejilla de F. Lowe-Karafiath, que toma la mitad de la
    base, se movió +1,2 % y +0,3 %.
  - Corps #2 no tiene ángulos publicados con los que decidir. **Decisión de la propietaria (2026-12-03): la regla
    solo para Lowe-Karafiath.** El corte en las caras secas queda abierto como **D474**.
- **El hueco de σ′ no vive en el ángulo.**
  - Con la regla nueva, el máximo sigue en 3,096 kPa, en la dovela 22. En las dovelas 20 a 24 da 0,79 / 1,76 / 3,10
    / −2,39 / −2,95 kPa.
  - Son las dovelas en las que la propia tabla publicada no cierra el equilibrio (D201).
  - F pasa de 0,706731 a 0,706737; el publicado es 0,703504.
- **Las anclas de D222 aguantan:**

  | ancla | publicado | media de los ángulos | media de las pendientes |
  |---|---|---|---|
  | 027, Corps #2 − Corps #1 | +0,003 | +0,0023 | +0,0023 |
  | 027, Lowe-Karafiath − Corps #1 | 0,000 | −0,0005 | −0,0004 |
  | 055, Lowe-Karafiath, totales | 1,32 (programa de Wright) | 1,32040 | 1,32047 |
  | 055, Lowe-Karafiath, efectivas | — | 1,25665 | 1,25669 |

- **La revisión adversaria vio dos cosas más, y las dos están corregidas:**
  - una frase del comentario de la regla decía lo contrario de lo que hace la media de las tangentes, que da más peso
    al lado empinado;
  - el test de las razones publicadas de D222 comparaba el motor consigo mismo. Ahora reconstruye la regla desde las
    coordenadas de las dovelas.

## 1. Lo que cambia

- `ogr_slip2d/methods/modified_swedish.py`:
  - interruptor `THETA_FROM_SLOPE_AVERAGE`. Actúa solo con `THETA_AT_BOUNDARY` encendido; apagado, se vuelve a la
    media de los ángulos de 0.1.535;
  - la función `slope_average_angles`;
  - el método `PrescribedInclinationMethod._boundary_inclinations`. Por defecto da la `boundary_theta` de siempre.
    Lo leen el recorrido, las fuerzas de base y las razones publicadas, así que las tres ven una sola regla (D220);
  - la clase `SliceTheta`: la lista de θ por dovela con las inclinaciones de contacto ya orientadas pegadas. Gracias a
    ella `_march` y `_base_forces` no cambian de firma, y una lista simple (la del ejemplo G-9 de los tests) conserva
    la media de D222.
- `ogr_slip2d/methods/lowe_karafiath.py`: `_boundary_inclinations` devuelve ½(α_k + β_k).
- Corps #1 (θ constante) y Corps #2 no cambian, bit a bit.

## 2. Medido con la versión

- **A/B del banco** (`_tools/ab_theta_d465.py` de la raíz, `_auditoria/D465_theta/ab_0.1.536.md`): las 13 búsquedas
  con Lowe-Karafiath o Corps #2, con la regla encendida / apagada / encendida, en serie dentro de cada proceso.
  - **Ningún crítico cambia de superficie**, y las corridas de control salen idénticas;
  - Lowe-Karafiath sube entre +0,0001 % y +0,066 % (040, que no publica Lowe-Karafiath). Frente a lo publicado, el
    057 (1,414) pasa de 1,42350 a 1,42366 y el 055 (1,318) de 1,31758 a 1,31763;
  - en el 055 hay 2 superficies válidas menos de 84 845.
- La primera corrida del A/B se cortó con la sesión, en el modelo 12 de 13, sin escribir el JSON
  (`ab_cortado_sin_096.log`). Se relanzó con un proceso por modelo. El interruptor se pone dentro de cada proceso, así
  que el reparto no cambia la medida (D375).
- El 096, el único con Corps #2, se corrió con el código que todavía aplicaba la regla también a Corps #2 (+1·10⁻⁸).
  Se repitió aparte con el código final (`ab_0.1.536_solo.md`).

## 3. Tests

- **`tests/test_theta_slope_average_v1536.py`**, 7 casos:
  - los contactos 2 a 25 del Ej_2, a menos de 10⁻³° de la tabla publicada;
  - con el interruptor apagado, el 24 se va más de 1,7° y el 25 más de 0,2° (regla 7);
  - la cuerda ponderada falla el contacto 20, y la regla no;
  - F se mueve, pero menos de 10⁻⁴ en relativo;
  - Corps #2 sale bit a bit igual con la regla encendida y apagada, en el Ej_2 y en el escalón seco;
  - en el escalón seco, Lowe-Karafiath se mueve menos de un 3 %.

  Con la regla de Lowe-Karafiath quitada, fallan 5 casos de este archivo y del de D222.
- **Dos tests ajustados**, con su razón escrita en el código:
  - `test_interslice_thrust_v1222.test_the_old_ratios_part_from_the_method`: que las dos publicaciones son «la misma
    lista» solo vale para la media de los ángulos, así que se comprueba con el interruptor apagado;
  - `test_prescribed_theta_boundary_v1223.test_the_published_ratios_are_the_boundary_inclinations`: Corps #2 con
    `boundary_theta`, como antes, y Lowe-Karafiath con la media de las pendientes, reconstruida desde las coordenadas.
- El resto de los 56 archivos que usan Lowe-Karafiath o Corps #2 pasa sin tocarlos. Entre ellos están la validación
  del Ej_1 y el Ej_2, el ejemplo G-9 del EM, la simetría y el segundo orden de D222, y la premisa de Corps #2 de
  `test_report_user_surface_v1448`, que vuelve a su 1,4150.

**Suite entera con `--jobs 4`:** 7836 casos, 7834 pasan, 0 fallan, 2 saltados, sin fugas ni tramos muertos. La última
serie en verde fue hace 92 commits (7aff40b): todavía no toca.

Versión en siete sitios.

## 4. Cierre de D465 y de la tanda P2, 2026-12-03

- **`d465()` en el `verificar_cierres.py` del 02: CUBIERTO POR TEST.**
  - En vivo: Lowe-Karafiath en el círculo de Ej_2 tiene sus 24 contactos a ≤ 4·10⁻⁴°, el peor el 24. Con el
    interruptor apagado, el 24 se va −1,749°. Corps #2 sale igual bit a bit.
  - El A/B archivado no mueve ningún crítico, y el 096 repetido con el código final da Corps #2 igual.
  - Contra el árbol de 0.1.535 (worktree de ac62e68) sale **NO SE SOSTIENE**.
- **D474 abierta** (P10, detrás de D469, sin versión): el rebanador no corta en una cara vertical seca.
- **Los dos `verificar_cierres` enteros**, que cierran la tanda:
  - **La raíz**: no escribe exactamente las 38 de D471, que ya estaban, y ninguna más.
  - **El 02, en seco**: bajan 35 comprobaciones, y 31 vienen de antes. Son las que leen `ogr_core` dentro del
    repositorio (se fue a OGR-Core), las que piden censos medidos en la ruta del PC viejo, D69 y D261 (ya dichas) y
    D251, que baja igual con el árbol de 0.1.534.
  - **Cuatro eran de esta tanda, y están arregladas en el banco:**
    - D146 y D153: sus testigos (059 con D145 apagado) ahora cierran con el reintento de 0.1.535. El `_apagado` de
      `d146` y `_interruptores` de `suelo_horquilla_d153.py` apagan también `LAMBDA_UNCLOSED_REFINE`, como `_pair_off`
      en los tests del motor, con `getattr` para los árboles anteriores;
    - D175, en cascada de esas dos; ahora solo le queda la ruta vieja de su equivalencia;
    - D222: pedía que `_boundary_ratios` llamase a `boundary_theta`, y desde 0.1.536 la lee por
      `_boundary_inclinations`. Cuenta igual, porque lo que piden D220 y D222 es que las tres funciones lean una sola
      regla.
- **Pasos del banco:**
  1. instantánea 0.1.536 del 02;
  2. `retirar_cerrados.py --escribir D465`;
  3. `PAQUETES` de P2 queda en D473 y el de P10 gana D474, con las cadenas tachadas;
  4. `generar_prompts.py`: 18 prompts y 4 FALTA (D469 y D470, anteriores; D473 y D474, nuevas);
  5. `auditoria_invariantes.py`: 0 ERROR en la raíz y en el 02;
  6. `instantanea.py 0.1.536 --forzar` del 02.
