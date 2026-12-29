# OGR Slip2D v0.1.587

**El tipo que un guion declara para una malla de presiones se queda con sus puntos al editarla.** Y se
explican las dos anomalías que la tanda P11d dejó escritas (changelogs 0.1.584 y 0.1.585).

## 0. Lo que se encontró

- **`declared_type` se perdía al editar la malla.** `WaterPressureGrid(value_type=...)` guarda el tipo que cree
  su constructor. Ese tipo no se escribe nunca en un archivo: el cargador lo convierte en el método de agua.
  El análisis rechaza un modelo cuyo método lo contradice (`check_analysis_settings`, `test_block4_v1202`).
  - `water_grid_set` y el diálogo rehacían la malla sin él.
  - Reproducido: una malla declarada como alturas totales con el método de presión intersticial se rechazaba
    con su motivo. Tras `water_grid_set(interpolation="idw")`, que no toca los puntos, se calculaba sin decir
    nada.
  - El diálogo hacía lo mismo al aceptarlo, aunque no se cambiara nada.
- **El diálogo redondea la malla, sin corregir (regla 6).** La tabla enseña cada valor con `%g` (seis cifras
  significativas) y al aceptar escribe lo que enseña, así que aceptar sin tocar nada redondea los puntos con más
  cifras. Queda para su ficha; aquí la comparación se hace con los valores tal como se enseñan.
- **El VM03, el manual de verificación nº 3 de otra referencia (anomalía de la 0.1.584).** El Fellenius de Turnbull y Hvorslev pasó de 1,4759 en la 0.1.547
  a 1,4797 por la **0.1.565 (D538)**, que integra la sobrecarga sobre el techo de cada dovela.
  - La dovela 24,842–25,833 tiene la carga, que empieza en x = 25, solo sobre 0,833 m.
  - Antes se cargaba entera porque su punto medio quedaba bajo ella: 3,16 kN/m de más.
  - Con `LOAD_BY_STRETCHES` apagado vuelve 1,47588. Es la corrección, no un defecto.
- **El resto de +0,5 % frente al manual no es del corte, como dije en la 0.1.584.** Con los mismos cortes de 1 m
  del manual sigue ahí. Dovela a dovela contra sus tablas 2 y 3, todo coincide al milésimo salvo esto:
  - los bloques 19 y 20 del manual pesan más de lo que cabe sobre su base de cuerda (1,4192 m² en el 20, frente
    a 1,3257 de la cuerda), aunque su α y su l son los de la cuerda;
  - sus presiones de poro están 0,07–0,7 kPa por encima de las de OGR, como si la altura del freático se
    midiera hasta el arco.

  Con esos pesos y presiones en las dovelas de OGR, el resto baja a +0,15 % (Turnbull y Hvorslev) y +0,21 %
  (empujes), que es el redondeo del propio manual. El manual tiene además una errata menor en el α de sus
  bloques 6 y 7. Se corrige la cabecera de `test_ordinary_side_water_v1584`, que decía «a residual of the
  slicing»; sus tolerancias no cambian.

## 1. Qué cambia

- `ogr_api/ops/groundwater.py`: `water_grid_set` conserva el `declared_type` de la malla cuando la llamada no
  trae puntos nuevos. Con puntos nuevos se va, como siempre: el tipo lo da el método de agua.
- `ogr_gui/dialogs/water_pressure_grid_dialog.py`: lo mismo cuando los puntos aceptados son los que había,
  comparados tal como los enseñaba la tabla.

## 2. Pruebas

`tests/test_grid_declared_type_v1587.py` (5):

- la premisa;
- la API conserva el tipo, y con él el rechazo, al cambiar la interpolación y la succión;
- con puntos nuevos lo quita;
- el diálogo aceptado sin cambios lo conserva, y con un punto añadido lo quita.

Suite entera de la 0.1.586 con `--jobs 4`: 8204 casos, 8202 pasan, 0 fallos, 2 saltados, sin fugas.
