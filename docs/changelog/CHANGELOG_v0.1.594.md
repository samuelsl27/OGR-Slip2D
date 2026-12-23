# OGR Slip2D v0.1.594

**Una ventana de Interpretar abierta ofrece cargar el resultado nuevo (D505).** Después de volver a calcular,
seguía diciendo «vuelve a calcular», y la única forma de ver el resultado era cerrarla y abrir otra.

## 0. Lo que se encontró

- El aviso solo distinguía dos casos: el modelo es el de la corrida, o no lo es. Con una corrida más reciente
  pedía un cálculo que ya se había hecho.
- La ventana principal no avisaba a las de Interpretar al terminar un cálculo: el aviso solo se revisaba con la
  siguiente edición.
- **La 0.1.592 se dejó trece casillas** (D511). Los números que se piden con `QInputDialog.getDouble` (radio de una
  superficie, eje de momentos, magnitud de una carga, retroanálisis…) llevan dentro un `QDoubleSpinBox` con el
  idioma del sistema, y el test de esa versión solo buscaba `QDoubleSpinBox(` en el código.

## 1. Qué cambia

- Interpretar distingue tres casos: al día (sin aviso); modelo cambiado sin corrida nueva («vuelve a calcular»,
  como antes); y corrida más reciente, con aviso y botón **Cargar los últimos resultados**. La misma acción está en
  el menú *Datos*, en gris y con su motivo cuando no hay nada que cargar.
- **Nunca se carga sola.** Dejar una ventana en la corrida anterior es como se comparan dos (D419).
- Al cargar se conservan el zoom, las capas, los filtros y el método, si la corrida nueva lo tiene. Se van la
  selección, las consultas y las gráficas abiertas de la corrida anterior, que pasarían por gráficas de la nueva.
- Sirve igual si calcula el agente. A una ventana de otro proyecto no se le ofrece.
- `ask_number` (`ogr_gui/widgets/number_box.py`) sustituye a las trece llamadas: punto decimal en cualquier
  equipo, y la coma no entra y se dice. Gemela en `ogr_ui`: pendiente de pedirla allí.

## 2. Pruebas

- `tests/test_interpret_latest_run_v1594.py`: los tres casos, la carga y que sin pulsar se conserva la corrida
  anterior. En la 0.1.593 fallan ocho de los diez.
- `tests/test_number_box_v1592.py`: dos casos para `ask_number`, y ningún `getDouble` suelto.
- `tests/test_interpret_back_analysis_v1440.py`: la ventana de la corrida anterior sigue marcada y con el
  retroanálisis cerrado; cambia el texto, que es lo que pedía esta ficha.
