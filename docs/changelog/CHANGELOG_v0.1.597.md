# OGR Slip2D v0.1.597

**Revisión de las versiones 0.1.592 a 0.1.596.** Una revisión independiente de los cinco commits encontró nueve cosas;
ocho estaban en lo que esas versiones añadieron o tocaron, y se corrigen aquí.

## 0. Lo que se encontró

**En la casilla numérica (0.1.592 y 0.1.593):**

- **Se podía ver un número y usar otro**, justo lo que D511 venía a quitar. Con un máximo de 100, «150» se quedaba
  escrito y la casilla valía 15, el último texto que había admitido. Con Intro el diálogo se aceptaba sin que se
  viera la corrección. Qt no deja entrar la cifra que sobra; la casilla nueva sí la dejaba.
- Lo mismo con los decimales: «0.0004» en una casilla de tres se enseñaba como «0.000» y valía 0,0004.
- **Una celda ya no se podía vaciar.** En la tabla de caras de Sarma, vacío significa «sin dato», y un ángulo puesto no
  se podía quitar.
- Escribir a mano el número redondeado que ya se veía (9.807 sobre 9,80665) se tomaba por «no tocado».

**Al cargar el resultado nuevo en Interpretar (0.1.594):**

- Las flechas de la dovela elegida en la corrida anterior se quedaban sobre la nueva, y las líneas de dovelas también si
  nada había redibujado el modelo. El orden era el malo: el lienzo se redibujaba antes de vaciar el panel. Al
  cambiar de método pasaba ya antes.
- Las entradas de *Agua subterránea* no se enteraban de un campo recién calculado.
- Un resultado nuevo del **mismo** modelo (*Optimizar superficies*) no se ofrecía en el panel, solo en el menú.

**En la línea de empuje (0.1.596):** el motivo que se daba con Janbu generalizado no era cierto, porque ese método sí
supone dónde actúan las fuerzas.

## 1. Qué cambia

- `NumberBox`: la cifra que saca el número del rango no entra, y un aviso dice el rango; tampoco entran más decimales de
  los que enseña. `PreciseNumberBox` las admite, porque «4.54» puede ser el principio de «4.54e-5», y toma el extremo
  más cercano si se deja así. Intro sobre un número sin terminar lo corrige y deja el diálogo abierto.
- `kept_value` deja de devolver el valor guardado en cuanto se escribe en la casilla.
- Interpretar vacía el panel y el resaltado de la dovela antes de redibujar, y al cargar actualiza el agua.
- Gemela en `ogr_ui`: la casilla. Está en el pedido a OGR-GUI.

## 2. Pruebas

- Casos nuevos en `test_number_box_v1592.py`, `test_settings_keep_values_v1593.py` y
  `test_interpret_latest_run_v1594.py`.
- `test_thrust_outside_v1596.py` usaba la ventana guardada por otro archivo de tests, y el guardián de v0.1.378 lo
  detectó: ahora tiene la suya. El resultado de Sarma que lee `test_free_body_chart_v1595.py` va a la lista permitida,
  porque solo se lee.
