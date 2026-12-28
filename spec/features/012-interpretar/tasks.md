# Tareas 012 — Mejoras de la ventana Interpretar

Se marcan al hacerlas. Nada se sube sin el sí de la propietaria.

## Versión A (0.1.624)

- [x] T1 · RF-10 (D528): *Data Tips* en un solo ajuste, ficha del rótulo del factor, momentos en el motor.
- [x] T2 · RF-1: datos completos de la dovela, cada ausencia con su motivo.
- [x] T3 · RF-2: ◀ ▶ entre dovelas, con la marca del lienzo.
- [x] T4 · RF-3: casillas de filas y copiar una fila.
- [x] T5 · RF-4: valores dibujados sobre la superficie.
- [x] T6 · RF-5: anotaciones, tabla de métodos y rótulo anclado (`test_interpret_annotations_v1624.py`).
- [x] T6b · RF-5: ▽ (`test_water_level_symbol_v1624.py`). Con la 0.2.36 fijada su entrada sale deshabilitada y dice por qué; al fijar la 0.2.37 se quitan la condición (`labels.py`, `tool_mode.py`, `main_window.py`, `interpret_window.py`) y los `skip` del test.
- [x] T7 · RF-6: vista previa con escala y cajetín (`test_print_title_block_v1624.py`).
- [ ] T7b · RF-6: «Añadir al informe» *(espera a OGR-Core 0.2.37)*.
- [ ] T8 · Lista de la guía de interfaz, revisión, suite entera, número y changelog.

## Versión B (0.1.625)

- [x] T9 · RF-7: factor frente a λ (`test_lambda_curve_v1625.py`, `test_interpret_comparisons_v1625.py`).
- [x] T10 · RF-8: factor crítico por método (`test_lambda_curve_v1625.py`, `test_interpret_comparisons_v1625.py`).
- [x] T11 · RF-9: elegir superficies y columnas al exportar (`test_lambda_curve_v1625.py`, `test_interpret_comparisons_v1625.py`).
- [x] T12 · RF-11: test del factor en el combo (`test_interpret_comparisons_v1625.py`).
- [x] T13 · RF-12: leyenda en cualquier esquina y con fondo (`test_interpret_view_v1625.py`).
- [x] T14 · RF-13: Ver → Restablecer la vista (`test_interpret_view_v1625.py`).
- [ ] T15 · Lista de la guía de interfaz, revisión, suite entera, número y changelog.
