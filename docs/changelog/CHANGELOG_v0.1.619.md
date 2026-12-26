# v0.1.619 — *Definir materiales* guarda la resistencia que enseña (D567)

Con un material de Mohr-Coulomb de c = 5 y φ = 11, cambiar el tipo de resistencia
y volver enseñaba c = 10 y φ = 30, y Aceptar guardaba 5 y 11. Se aceptaban unos
números y se calculaba con otros. Decisión de la propietaria: al volver al tipo
que el material tiene guardado, se enseña lo guardado.

## Qué se encontró

El editor conserva tal cual una resistencia que nadie ha tocado (D217). Para
saberlo compara lo que hay en pantalla con **lo último que se le dio**, y cada
vez que el editor se rehace, lo último que se le dio cambia. Al buscar dónde más
pasaba salieron otros dos casos, y el segundo pierde trabajo del usuario:

- **La función de Snowden** (estratificación o macizo): cambiar la clase de
  función y volver enseñaba la tabla por defecto, y Aceptar devolvía la de antes.
- **El tipo de una *Función discreta* y la entrada o la definición de un
  *Anisótropo generalizado***: si solo se cambiaba eso, la forma nueva se veía y
  **no se guardaba**. Tampoco lo escrito en la tabla antes de cambiarlo. Venía de
  0.1.246 y 0.1.248.

La 0.1.618 había arreglado el primer caso solo para las formas antiguas, que era
donde se vio.

## Corregido

- `_on_strength_changed` enseña la resistencia del material siempre que el tipo
  elegido es el suyo.
- `StrengthFunctionDialog._show_kind`: lo mismo para la clase de función.
- `_rebuild` cuenta como edición: `is_unchanged()` responde que no.

Lo escrito en un tipo se sigue perdiendo al cambiar a otro, y eso no cambia: al
volver se ve lo guardado. Mirar un material sigue sin tocarlo.

## Tests

`tests/test_strength_shown_is_stored_v1619.py`: los 23 tipos de resistencia, ida
y vuelta, con todos los números distintos de los de por defecto; la clase de
función; los tres combos internos. Con el código anterior fallan 7 de 9.
