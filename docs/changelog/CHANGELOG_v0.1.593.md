# OGR Slip2D v0.1.593

**Abrir Ajustes del proyecto y aceptar no cambia ningún número (D507).** La tolerancia de Sarma 1e-9 volvía
como 1e-8 sin tocarla, y así se guardaba y salía en el informe.

## 0. Lo que se encontró

- La casilla de esa tolerancia tenía 8 decimales y un mínimo de 1e-8. El valor se recortaba al cargarlo y se
  escribía recortado al aceptar.
- **No era solo Sarma.** El mismo patrón (decimales que redondean, rango que recorta y escritura siempre) estaba
  en todos los números del diálogo menos en dos, que la 0.1.584 ya protegía con `_kept`:
  - la tolerancia general tenía 6 decimales y un mínimo de 1e-6;
  - el peso específico del agua 9,80665 volvía como 9,807;
  - el número de dovelas, por encima de 500, volvía como 500.
- `_kept` comparaba con el valor guardado dentro de medio decimal: no cubría un valor recortado por el rango.

## 1. Qué cambia

- `ogr_gui/widgets/number_box.py`: `keep_value` carga un valor y recuerda el exacto; `kept_value` lo devuelve
  mientras la casilla siga enseñando lo mismo. El rango se ensancha para admitir lo que trae el archivo: se
  enseña lo que hay, no un número recortado que nadie escribió.
- `ogr_gui/dialogs/project_settings_dialog.py`: todas sus casillas numéricas, enteras y decimales, pasan por
  ahí. Sustituye a `_kept`.
- Las dos tolerancias (general y de Sarma) se escriben como están guardadas («1e-09»). Se puede teclear desde
  1e-12; el motor de Sarma pide solo que sea mayor que 0.
- No cambian el formato `.ogr` ni los modelos del banco. En los cinco con 1e-9 el factor es el mismo.

## 2. Pruebas

`tests/test_settings_keep_values_v1593.py`: 25 valores que las casillas redondean o recortan vuelven iguales, lo
que se cambia sí se escribe, y ninguna casilla del diálogo se carga por fuera de la regla.

## 3. Pendiente

Otros diálogos (cargas, soportes, sismo) redondean también a los decimales de sus casillas al aceptar. No se ha
medido cuáles, y no es de esta ficha.
