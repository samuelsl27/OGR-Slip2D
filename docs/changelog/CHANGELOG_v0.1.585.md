# OGR Slip2D v0.1.585

**D543: una malla de presiones que crea el usuario toma el nivel freático como dato de presión nula**
(`WaterPressureGrid.water_table_as_data`, OGR-Core 0.2.32). Pasa por el diálogo, la API y el MCP. El motor no
cambia, porque `pore_pressure_at` del núcleo ya aplica la opción. Una malla que se edita conserva su valor, y un
archivo de antes la abre desactivada, que es lo que el núcleo lee sin la clave. Así ninguna malla existente
cambia de número.

## 0. Lo que se encontró

- **El problema 12 del manual de verificación** es el terraplén de Lanester, con una malla de 22 puntos bajo un
  freático en y = 10. Sobre su círculo publicado, con la malla del archivo de la referencia:

  | Método | Referencia | Sin freático | Con freático |
  |---|---|---|---|
  | Bishop | 1,069 | 1,02046 (−4,5 %) | **1,06674 (−0,21 %)** |
  | Spencer | 1,079 | 1,04596 (−3,1 %) | **1,07689 (−0,20 %)** |
  | GLE | 1,077 | 1,04076 (−3,4 %) | **1,07480 (−0,20 %)** |

  La malla del archivo pone los puntos 16 y 21 en x = 26,5, donde la tabla 12.2 imprime 26 (sección 0 del
  changelog 0.2.32 del núcleo). El `construir_modelo.py` del banco usa la tabla. Con la tabla y el freático,
  Bishop da 1,06759: la diferencia entre las dos mallas es pequeña frente a la del freático.
- **El test necesita la tolerancia y el sentido del modelo del banco.** Con la tolerancia por defecto, Spencer
  daba 1,07532 (−0,34 %); con 1e-4, la del banco, 1,07689. El modelo del test lleva las dos cosas que lleva el
  del banco.
- **El lienzo no interpola la malla**: dibuja solo sus puntos con su valor. La indicación del núcleo («si el
  lienzo dibuja la malla con `value_at`, pásale `grid_zero_points_at`») no aplica hoy.
- **Anomalía, sin corregir (regla 6).** El diálogo y `water_grid_set` rehacen la malla con el constructor y no
  pasan su `declared_type`. Editar una malla de un archivo que declara su tipo se lo quita sin decirlo, y con
  él la comprobación de `check_analysis_settings` contra el método de agua. Queda para su ficha.

## 1. Qué cambia

- `ogr_api/ops/groundwater.py`:
  - `NEW_GRID_TAKES_WATER_TABLE = True`, el valor de una malla nueva, que lee también el diálogo;
  - `water_grid_set(water_table_as_data=...)`: explícito, o el de la malla que se edita, o el de una malla
    nueva;
  - el resultado lo devuelve, y con una malla de altura total añade una nota de que ahí no se lee.
- `ogr_mcp/server.py`: el parámetro en `water_grid_set`.
- `ogr_gui/dialogs/water_pressure_grid_dialog.py`: la casilla «Nivel freático como dato de presión nula»,
  marcada en una malla nueva y con el valor de la malla en una que se edita. Con una malla de altura total
  sale atenuada y con su porqué; el valor se conserva, no se borra.
- Castellano de la casilla y de sus dos ayudas.

## 2. Pruebas

`tests/test_grid_water_table_v1584.py` (7):

- el problema 12 por la API, con Bishop, Spencer y GLE a 0,3 % de la referencia;
- desactivada, los tres por debajo del 97,5 % (regla 7);
- la API conserva el valor de la malla que se edita y obedece el explícito;
- con altura total, la nota;
- el diálogo la marca en una malla nueva, conserva el valor de una que se edita y la atenúa con altura total.

Lista de comprobación de la guía de interfaz:

- **Identidad** sin cambios.
- **Acción**: no aplica.
- **Diálogo**:
  - el valor sale de la malla;
  - el test de regla 7;
  - sin `exec()` en lo probado;
  - sin estado global;
  - el ajuste a 1366×728 lo mide la suite.
- **Resultado y lienzo**: no aplica.
