# OGR Slip2D v0.1.542

**D477 (paquete P1).** Las tres corridas estadísticas ya no publican como «FS determinista» el factor de un
resultado que el motor declara inválido, y dicen por qué. Las corridas con un determinista válido dan lo mismo que
antes, al bit. La puerta del programa no cambia: nunca les pasaba un inválido.

## 0. Lo que se encontró

- **El defecto.** `run_global_minimum`, `run_sensitivity` y `run_overall_slope` reciben un determinista por método y
  copiaban su `fos` sin preguntar `LEMResult.is_valid`, que exige convergido, factor positivo y sin
  `error_message`.
  - Medido con 0.1.541 en el talud de ejemplo: Bishop sobre el círculo (25; 35) R 25, 30 dovelas, la cohesión
    normal al 10 % y Monte Carlo con semilla 7.
  - El mismo resultado, marcado `converged = False` o con `error_message`, salía publicado igual en las tres
    corridas: determinista 2,717554, todas las muestras con factor y ninguna nota.
  - Los scripts y su salida de 0.1.541 están en `_auditoria/P1_D477/` del banco:
    `medida_d477.py` y `medida_overall_d477.py`, con sus `*_0.1.541.json`.
- **Lo que la ficha dejó sin medir, medido.**
  - `run_overall_slope` hace lo mismo: publica 2,717554 sin nota.
  - El censo de llamantes: solo `run_configured_statistics` (`analysis_runner.py`) llama a las tres, y les pasa
    `SearchResult.critical`, que nunca es inválido. La ventana, el API y la línea de órdenes estaban a salvo; el
    riesgo era de quien llama directamente (el banco, un script, `python_exec`).
  - La ventana de estadística escribiría «nan» si le llegara un determinista NaN. No le llega: solo la alimenta esa
    puerta.
- **Por qué no se trata igual en las tres.** Global Minimum y la sensibilidad toman las muestras SOBRE la superficie
  determinista. Overall Slope repite la búsqueda en cada muestra, así que su probabilidad de rotura no depende de
  ese resultado: rechazar el método ahí tiraría una PF válida.

## 1. Qué cambia

**Una sola regla** (decisión de la propietaria del 2026-12-05): `probabilistic._invalid_deterministic(det,
sampled=…)`. Las tres corridas la preguntan, y `sensitivity.py` la importa.

- **Global Minimum y sensibilidad.** El método no se publica. Su nota, `stat.invalid_deterministic`, va en
  `notes[mid]` y en su renglón `<método>: …`, como las demás pérdidas de método.
- **Overall Slope.** El método se publica con sus muestras y `deterministic_fos` = NaN. Lleva un aviso,
  `stat.invalid_deterministic_shown`.
- **El motivo va anidado:**
  - el mensaje del propio motor con su código, para que la ventana lo diga en castellano;
  - si no lo hay, `stat.did_not_converge`;
  - si tampoco, `stat.not_positive`.
- Los cuatro códigos llevan su inglés en `stat_messages.py` y su castellano en `ogr_gui/i18n`. Están en el censo de
  `test_stat_notes_v1353.py` (`_LATER`), y `_invalid_deterministic` está entre las funciones cuyas frases llevan
  código.

Re-medido con 0.1.542 (los `medida_*.json` de `_auditoria/P1_D477/`):

- **El válido, igual que en 0.1.541:** 2,717554, media 2,703794868269216 en Global Minimum y 1,0706542252960902 en
  Overall Slope.
- **Los dos inválidos:**
  - Global Minimum y sensibilidad no publican el método, y lo dicen;
  - Overall Slope publica las mismas 8 muestras, con el determinista NaN y el aviso.

## 2. El test

`tests/test_invalid_deterministic_v1542.py` (11 casos):

- la regla, sola;
- las tres corridas con el determinista válido como control, y con el mismo marcado `converged = False` o con
  `error_message`;
- en Overall Slope, que las muestras son las mismas con el determinista válido y con el inválido.

Con el motor de 0.1.541 fallan 7: los tres de comportamiento, en sus aserciones, y los cuatro de la regla, porque no
existe. Los cuatro controles pasan con los dos motores.

## 3. La suite

- **La primera corrida entera** con `--jobs 4` dio 1 fallo de 7877: `test_terms_spanish_v1323`. La traducción
  nueva «su factor de seguridad, {fos:g}, no es positivo» llevaba en el campo el término retirado «FoS», y el test lo
  busca sin distinguir mayúsculas. El campo pasa a `{value}`.
- **La segunda**, contra `ogr_core 0.2.19` instalado: 7877 casos, 7875 pasan, **0 fallos**, 2 saltados, sin fugas
  ni tramos muertos. El test nuevo tarda 0,8 s. La última serie en verde fue hace 10 commits (`6316ce1`).
- README: 7864 → 7875.

## 4. El banco

- `d477()` del `verificar_cierres.py` de la raíz da **CUBIERTO POR TEST**. Mide en vivo las tres corridas con el
  determinista inválido, el control contra `medida_d477_0.1.541.json` (2,717554 y la media al bit) y que el test
  existe. Con el motor de 0.1.541 da SIGUE ABIERTO.
- Las cinco comprobaciones de la clase B de D476 del 02 (D92, D89, D88, D85 y D248), y la propia D476, siguen
  cerrando: ninguna recibe un inválido.
- **No se re-corrió** `correr_probabilistico_04.py` (manual 04). Con un determinista válido la regla devuelve None y
  el camino es el de 0.1.541 línea a línea; el control de `d477()` y los tests de estadística lo confirman al bit.

## 5. El cierre en el banco (2026-12-05)

D477 retirada de `ERRORES_Y_DISCREPANCIAS.md`. Su historia está en `Evaluaciones/0.1.542/` de la raíz (instantánea
nueva, rehecha con `--forzar` tras retirar).

- Podada de `PAQUETES` y tachada en la cadena: P1 queda vacío.
- `PROMPTS_RESOLUCION.md`: 4 prompts largos, 0 FALTA.
- Las auditorías de la raíz y del 02 dan 0 ERROR.

Quedan abiertas D469, D470, D473 y D474. D473 espera la v0.2.21 de OGR-Core: el pedido está en
`referencias/_traspaso_ogr_core_0.2.21/`.
