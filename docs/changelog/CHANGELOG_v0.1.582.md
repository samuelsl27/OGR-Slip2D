# OGR Slip2D v0.1.582

**Una superficie que desliza en contra de la dirección de rotura declarada no es válida: el −107 de la
referencia (D555).** Cada método sigue tomando el sentido de cada superficie de su geometría (`slide_sign`, el
signo de su momento o fuerza motriz). Si ese sentido contradice la declaración, la búsqueda descarta la
superficie, conserva su factor en el resultado y escribe −107 en los datos en bruto. La excepción es un modelo
cuya declaración contradice a su propio terreno: allí la corrida ya da una nota, y la regla dejaría sin
superficies a un talud de una sola cara.

## 0. Lo que se encontró

- **La referencia** descarta una superficie cuyo momento motor (Bishop) o fuerza motriz (Janbu) total es
  negativo en el sentido declarado. Es su código −107, que según su ayuda «ocurre si se especifica mal el sentido
  de rotura, o con cargas grandes contra el sentido esperado». En los 289 originales del banco con resultado,
  su crítica nunca va contra el sentido declarado (`_auditoria/P11c/censo_d555.*`).
- **OGR** usaba la declaración solo para desempatar (D34). En un talud de dos caras publicaba la crítica de la
  cara que el usuario no había pedido:
  - el 005 (una presa) daba 1,670 en la cara derecha, −14 % de los 1,94753 de la referencia;
  - el 028 ej5 daba 1,0419 frente al 1,16 publicado.
- **Las declaraciones mal transcritas** de cinco modelos del banco (02/077 y Sarma 007–009) se corrigieron
  antes, el 2026-12-17, sin mover un factor. Por eso la regla se puede medir.
- **Con la regla en el motor, el banco reproduce dígito a dígito la variante que la medía**
  (`_auditoria/P11d/d555_motor_1.out`, frente a `P11c/d555_regla107.*`):
  - 005: 1,97721 / 1,97722 / 1,97717 / 1,98689 (Bishop, Spencer, GLE, Janbu corregido), en la cara izquierda
    (207,15–315,92). La referencia da 1,94753 (+1,5 %).
  - 028 ej5: 1,16327 (publicado 1,16; +0,28 %).
  - 074: los mismos seis factores, ahora en la cara de la superficie publicada (100,56–189,0).
- **Decisión de la propietaria (2026-12-17 y 2026-12-18): llevar la regla al motor, con excepción.** La
  excepción es la regla de la nota que ya existía (`_failure_direction_note`): los dos extremos del terreno
  difieren más de un 1 % del relieve y la declaración pone la coronación en el bajo. Ahora vive en
  `failure_direction.declared_contradicts_ground`, que también consulta la búsqueda: una sola regla, así que la
  nota dice exactamente cuándo no se aplica, y lo dice.

## 1. Cambios

- `ogr_slip2d/failure_direction.py`:
  - `AGAINST_DIRECTION_INVALID`, interruptor de módulo para la regla 7 y el A/B;
  - `ground_end_elevations`, `declared_contradicts_ground` y `slides_against_declared`;
  - el docstring del módulo dice qué hace ahora la declaración.
- `ogr_slip2d/search.py`: `GridSearch._against_direction`, en la puerta única `_analyse`, así que la ven las siete
  búsquedas, Optimizar y el muestreo probabilístico. Pregunta la excepción una vez por proyecto y marca el
  resultado con `set_error`.
- Mensajes:
  - `messages.AGAINST_FAILURE_DIRECTION`, con su texto en español;
  - `methods.base.REASON_AGAINST_FAILURE_DIRECTION` (en `ALL_REASONS`);
  - `interpretation.ERROR_AGAINST_DIRECTION = -107` en `ERROR_CODES` y en `error_code`.
- `analysis_runner._failure_direction_note` usa la regla compartida. Su texto dice ahora que, mientras la
  declaración contradiga al terreno, no se descartan las superficies que deslizan en contra.

## 2. Tests

`tests/test_failure_direction_rule107_v1582.py` (6 casos), sobre un terraplén simétrico con caras 1:1:

- Identidad: el círculo de una cara y su reflejo dan el mismo factor y sentidos opuestos.
- Con la declaración de izquierda a derecha, la cara izquierda es inválida en Bishop, Spencer, Fellenius, Janbu
  corregido y Corps #1, conserva su factor y da −107; con la otra declaración, al revés.
- En un talud de una cara con la declaración al revés, nada se descarta y la nota lo dice.
- Regla 7: con el interruptor apagado cuentan las dos caras, y la declaración decide en qué cara cae la crítica
  de una rejilla.

Se actualizaron dos tests que fijaban textos:
- `test_model_notes_v1347`: el texto de la nota.
- `test_core_messages_v1333`: la muestra del código nuevo.

## 3. Verificación

- `--fast --jobs 4`: 7724 de 7726. Los dos fallos eran estos dos tests de textos, ya corregidos.
- Las áreas afectadas, de nuevo: 82 de 82.
- Banco: arriba.

## 4. Pendiente (regla 6)

La regla «sent» del censo de la cara (`d548_censo_cara.py`) no se ha vuelto a medir: es la cara que leen la
búsqueda por caminos y la de talud, que podrían seguir arrancando en la cara contraria a la declarada y gastar
superficies que ahora salen −107. Se anota en D555.
