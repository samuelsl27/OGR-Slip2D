# OGR Slip2D v0.1.578

**El cruce con el nivel freático deja de ser un corte de dovela obligatorio cuando no caben (D545), y el
docstring de `_base_material` dice por qué su levantamiento no rescata bases bajo el fondo en ningún
análisis (D552).** Las dos son decisiones de la propietaria (2026-12-17) sobre fichas del banco de
verificación.

## 0. Lo que se encontró

- **D545, el problema 96 no daba factor con el desembalse.** Tiene 12 dovelas y once contactos de
  material verticales, que desde 0.1.572 son cortes obligatorios (D541). En la segunda etapa el
  procedimiento rehace el rebanado al nivel desembalsado, y ese nivel cruza la superficie dos veces
  (x = 22,021 y 81,257 m): 13 cortes obligatorios para 12 dovelas, y `slice_surface` devolvía None. La
  referencia lo rebana en sus 12 dovelas, de contacto a contacto, en las dos etapas.
- **Para la referencia el cruce con el freático no es un corte obligatorio.** Medido en el banco
  (`_auditoria/P11c/d545_cortes_freatico.*`) sobre sus propias superficies críticas: pone límite de dovela
  en 535 de 541 cruces con un contorno de material, pero solo en 39 de 95 cruces con el freático, y en
  todos sus originales usa exactamente las dovelas declaradas. Cuándo corta en el freático no se pudo
  deducir (no depende de la familia de superficie ni de que coincida con un contacto o un vértice), así que
  la regla elegida es la mínima: el cruce se suelta **solo** cuando, con él, hay más tramos que dovelas.
- **Un tramo VERTICAL del freático sigue siendo obligatorio**: es la medida de D541 (41 de 41).
- **El −4,07 % que apunté al medir el 96 era sobre la polilínea de las bases de la referencia**, no sobre su
  círculo. El 96 es circular, y sobre el círculo de la referencia OGR da ahora Bishop 1,4658 frente a 1,4434
  (+1,55 %). Lo que queda es de la familia de D544 (desembalse en varias etapas).
- **D552, el levantamiento.** `_base_material` pregunta primero 100 celdas por encima de la base (D549), y
  una base algo por debajo del fondo del modelo encuentra suelo arriba: llamado solo, rescata, y
  `slice_surface` acepta la superficie. Pero ningún análisis deja llegar una así al rebanador: la regla de
  contención del −103 va antes y es mucho más fina que el levantamiento (`polyline_leaves_soil` a 1e-9 del
  tamaño del modelo; `leaves_soil_region` a 1e-6 del círculo; el levantamiento, 1e-4 de la diagonal).
  Medido en el banco (`censo_d552`): de 872 superficies críticas, optimizadas y publicadas de 250 modelos,
  ninguna tiene una base rescatada bajo el contorno exterior. Decisión: dejar la regla y escribirlo.
- **De paso, finales de línea.** `Path.write_text` en Windows escribe CRLF; `slicer.py` salió así de una
  edición y se volvió a LF antes de medir nada.

## 1. Cambios

- `ogr_slip2d/slicer.py`:
  - `WATER_TABLE_CUTS_YIELD = True`, interruptor de módulo para el A/B, con la medida;
  - `_slice_boundaries` pide los cruces del freático aparte de los de material; los que no son de un
    tramo vertical son «blandos», y si los cortes no caben en `num_slices` se vuelve a intentar sin ellos;
  - `_crossing_cuts(..., verticals_only=False)`: con True, solo los cruces de tramos verticales;
  - el docstring de `_base_material`, con la decisión de D552 y su medida.
- Siete sitios de versión a 0.1.578.

## 2. Tests

- `tests/test_water_table_cuts_yield_v1578.py` (8 casos): un bloque con cinco contactos verticales y un
  freático que cruza la superficie dos veces. Con seis dovelas, rebanado en los contactos y no en el agua
  (apagado, rechazado); donde los cortes caben, el mismo rebanado bit a bit con el interruptor encendido y
  apagado (8, 12, 25 y 40 dovelas); un tramo vertical del freático se queda como corte; si ni los
  contactos caben, sigue el rechazo.
- `tests/test_base_under_floor_fenced_v1578.py` (6 casos, a 100 m y a 10 km): `_base_material` rescata
  medio levantamiento bajo el fondo y `slice_surface` lo acepta; `evaluate_surface` y `evaluate_circle`
  descartan la polilínea y el círculo medio levantamiento bajo el fondo; los controles (la polilínea en el
  fondo y un círculo medio levantamiento por encima) se rebanan.
- **Mutantes.** Con `WATER_TABLE_CUTS_YIELD = False` fallan 2 casos; si el tramo vertical del freático se
  trata como blando, falla 1.
- **A/B en el banco** (`_auditoria/P11c/ab_d545.log`): las 872 superficies del censo de D549 dan el mismo
  factor, bit a bit, con el interruptor encendido y apagado. Solo cambian superficies que hasta hoy se
  rechazaban.

- **Suite entera con `--jobs 4`**: 8116 casos, 8114 pasan, 0 fallan, 2 saltados; sin fugas ni tramos muertos.
  Los dos archivos de más de 90 s fuera de `tests/_slow.txt` son los de siempre (`test_sarma_sweep_v1487`,
  `test_surface_altering_respread_v1573`), que la propietaria decidió dejar; esta vez más lentos porque la
  corrida compartió la máquina con las medidas del banco. Última serie completa: hace 62 commits.

## 3. En el banco (fuera del programa)

- D545 y D552 cerradas (`verificar_cierres.py`), instantánea `Evaluaciones/0.1.578`.
- D555: el sentido de rotura estaba mal declarado en cinco modelos construidos desde el PDF (02/077 dos, 03/Sarma
  007, 008 y 009); corregido en sus `construir_modelo.py`, sin que se mueva ningún factor. En 005, 028 `ej5` y 074 la
  regla −107 de la referencia (descartar lo que desliza contra el sentido declarado) acerca o deja igual la crítica
  a la publicada; llevarla al motor queda para decidir.

## 4. Lo que queda

- El +1,55 % del 96 sobre el círculo de la referencia va con D544.
- D555: la decisión de llevar la regla −107 al motor, con la salvedad de no aplicarla cuando el sentido
  declarado contradice la cresta del propio modelo.
