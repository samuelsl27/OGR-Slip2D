# OGR Slip2D v0.1.560

**D536 (nueva) y D485 (paquete P11), el 51.** Una base de dovela en tracción resiste con
max(0, c + σ′·tanφ), nunca con una resistencia negativa. En esta versión el cambio cubre la familia de
inclinación prescrita: Corps of Engineers #1 y #2 y Lowe-Karafiath. Bishop, Janbu, Fellenius, Spencer, GLE
y Sarma vienen en las siguientes.

## 0. Lo que se encontró

- **D485 decía «Corps #2 del 51 a −1,7 % sobre su propia superficie», y no era la regla de inclinación.**
  El archivo de resultados de la referencia guarda, para cada frontera y cada método, la normal y el cortante entre dovelas.
  En Corps #2, X/E coincide en cada frontera con la media de las PENDIENTES de las dos dovelas, que es la
  regla que Lowe-Karafiath usa desde D465: 10,137° y 23,210° en el pie, y 22,216° y 9,001° en la coronación.
  Pero pasar Corps #2 a esa regla solo mueve el 51 de −1,719 % a −1,696 %, y en las tres variantes del 27 con
  grieta lleva F al techo de su rejilla (5,0). Por eso se descartó.
- **La diferencia estaba en tres dovelas.** Se tomó el rebanado y la F de la referencia (1,42211) y se marchó
  con las fuerzas de OGR. Coinciden con las de la referencia a ±0,1 kN en 97 dovelas y se separan 22, 253 y
  118 kN en las tres de la coronación (73–75). Allí la normal de la referencia deja la base en tracción, con
  c + σ′·tanφ < 0. Las columnas «Frictional Strength» y «Cohesive Strength» del archivo de resultados de la referencia valen 0 en esas tres.
  Con la resistencia a cero, el equilibrio de esas dovelas cierra con la N de la referencia (residuo de 0,00
  en horizontal y de 2 kN en vertical, frente a 226 y 123).
- **Es una opción de la referencia, activada por defecto.** Su ayuda dice que, si la resistencia de una base
  en tracción saldría negativa, se pone a cero, y recomienda dejarla siempre activada.
- **La regla exacta se leyó de los archivos de resultados, no de la ayuda.** En los mínimos de la referencia
  de los 290 originales del manual 02 hay 451 bases con σ′ < 0:
  - en las 421 con c + σ′·tanφ > 0, la fricción sale negativa y la cohesión entera, es decir, la cohesión
    NO se pierde solo por estar en tracción;
  - en las 30 con c + σ′·tanφ < 0 (problemas 12, 51, 87, 88, 90–94 y 111), las dos son 0.

  Así que τ = max(0, c + σ′·tanφ). Ojo, la columna «Base Friction Angle» del archivo de resultados de la referencia va en radianes.
- **OGR resolvía con la resistencia negativa.** Solo el informe la recortaba a cero (`base_shear_strength`
  desde 0.1.96). El factor contaba esas bases como si empujaran la masa talud abajo.
- **Problema 12 (auditoría de 2026-09):** «prohibir la tracción (N′ ≥ 0)» se midió y se refutó como regla.
  Esto no es eso: la tracción se sigue permitiendo y la cohesión se conserva mientras la resistencia es
  positiva.

## 1. El cambio

- `ogr_slip2d/methods/base.py`: el interruptor `ZERO_STRENGTH_IN_TENSION` (activado) y
  `strength_is_negative(c, tanφ, N, u, l)`.
- `ogr_slip2d/methods/modified_swedish.py`:
  - en `_march`, una dovela cuya resistencia saldría negativa en el estado de la marcha se resuelve otra vez
    sin cortante del suelo en la base (la fuerza tangencial de un refuerzo se queda);
  - `_base_forces` publica para esas dovelas su N, un cortante movilizado de 0 y una resistencia de 0;
  - `details["tension_zero_strength"]` lleva las dovelas, en orden de dovela, y `details["tension_floor"]`
    dice si la regla estaba activada al resolver.
- `ogr_slip2d/postprocess.py`: la marcha entre dovelas de Interpretar lee
  `details["tension_zero_strength"]` y marcha esas dovelas sin cortante. Así reconstruye el estado que
  resolvió el método.
- La nota `method.tension_zero_strength` dice qué dovelas fueron, con su traducción
  (`analysis_runner.tension_zero_strength_note`).
- **Pendiente:** un ajuste del proyecto para apagarlo, como en la referencia. Va pedido a OGR-Core
  (`referencias/_traspaso_ogr_core_0.2.22/PEDIDO_resistencia_nula_en_traccion.md`).

## 2. Medido

Sobre las superficies de la referencia (validación del banco):

| problema | método | antes | ahora | referencia |
|---|---|---|---|---|
| 51 | Corps #2 | 1,39766 (−1,719 %) | 1,42216 (+0,003 %) | 1,42211 |
| 51 | Lowe-Karafiath | 1,28698 (−0,111 %) | 1,28866 (+0,019 %) | 1,28842 |
| 51 | Corps #1 | 1,26997 | 1,26997 | 1,26988 |
| 27 (las cuatro) | Corps #1, #2, L-K | sin cambio | sin cambio | — |

El 27-4 sigue a −3,3 % en los tres métodos, con la misma diferencia en Corps #1, que no tiene ninguna base en
tracción: es otra causa. El 99 queda como estaba.

## 3. Test

`tests/test_tension_zero_strength_v1560.py`, con el modelo del original de la referencia del problema 51
(Zhu 2003: cuatro capas, grieta seca, nivel freático, kh = 0,1) y su círculo dado, con 100 dovelas:

- **Corps #2 llega a 1,42211 (±0,05 %)**; con el interruptor apagado se queda más de un 1 % por debajo
  (regla 7).
- **Lowe-Karafiath llega a 1,28842**, y sin la regla queda fuera de esa banda.
- **Corps #1 no tiene ninguna base recortada** y da el mismo número bit a bit.
- **Las dovelas recortadas están en la coronación**, con resistencia 0, y la corrida lo dice.
- **La marcha de Interpretar reproduce la N del método** en esas dovelas y cierra. Con la lista vaciada, su
  N se separa más de un 5 %.
- **Un talud seco sin bases en tracción** da lo mismo bit a bit en los tres métodos.

## 4. Lo que la regla cambia en otros tests

- **La raíz espuria de Lowe-Karafiath desaparece.** En el talud sumergido de Duncan y Wright (2005, fig. 6.27)
  y en el testigo del desembalse de `test_drawdown_stage1_v1212`, Lowe-Karafiath convergía a 0,22 y 0,21,
  donde Bishop y Spencer dan 1,6 y 1,85. Esas raíces solo existen mientras las bases de la coronación
  resisten con resistencia negativa: con la regla, en las dovelas 43–49 y 39–49, el método no encuentra
  ninguna raíz y lo dice (`no_force_bracket`). Los tests del diagnóstico de inversión del empuje (0.1.144) y de
  la precondición del desembalse miden sobre esa raíz, así que resuelven sin la regla (`_no_tension_floor`).
- **La cuña rígida con anclaje activo.** La forma cerrada es la de la cuña rígida, donde una base en
  tracción la paga el resto del plano. En la marcha de Corps #2 hay una dovela (la que cruza la coronación)
  con resistencia negativa entre 35° y 50°, y la regla aparta su factor de la forma cerrada entre un 0,3 % y
  un 1,5 %, como corresponde. La identidad del método se prueba sin la regla
  (`test_janbu_wedge_v1142`).

## 5. Visto de paso: dos tests que estaban en rojo desde versiones de esta tanda

- **0.1.556 (D497)** movió dos valores fijados en tests, y no se vio porque solo se corrieron sus vecinos.
  Romper por la geometría un empate en el reparto de dovelas cambia el factor de la polilínea del usuario de
  `test_report_user_surface_v1448` (1,1789 → 1,1790) y el de la superficie admisible de
  `test_surface_ranking_v1419` (1,4134927 → 1,4135271). Con `SHARE_OUT_TIES` apagado vuelven los de antes.
  Se actualizan, con el motivo al lado.
- **0.1.559 (D492)** dejó en rojo una fila de `test_janbu_wedge_v1142`: la cuña con anclaje pasivo a 45°,
  con Spencer. La salida de reserva pierde un λ menos por la comprobación de empuje y se ACERCA a la forma
  cerrada (error de 7,2e-4 a 5,18e-4), pero su residuo baja más todavía (de 1,04e-3 a 5,11e-4) y el test
  acotaba el error por el residuo. Ahora una fila de reserva se acota por su residuo o por la tolerancia, la
  que sea mayor, igual que una raíz.
