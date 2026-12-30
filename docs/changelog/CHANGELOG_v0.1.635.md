# v0.1.635 — el informe trae las dovelas de las superficies del usuario y de la elegida en Interpretar

Cierra D533. El informe PDF solo traía la tabla de dovelas de la superficie crítica de cada método: la de un círculo publicado, metido
a mano para comprobarlo dovela a dovela, no se podía leer en ningún documento. La tabla la imprime OGR-Core desde la v0.2.39
(`generate_report(surfaces=...)`); aquí se decide qué superficies van y cómo se llaman.

## Qué se encontró

- **Los números de la prueba D205.1 eran de otro modelo.** La receta pedía 17,08 y 12,71 kPa en la fila 13 del problema 44 del manual
  02. Con γ = 19,5 kN/m³, que es lo que imprime la tabla del manual, salen 17,06 y 12,70. El archivo original de la referencia usa 18, y
  el banco usa ese archivo desde el 2026-12-07: la fila es 15,74 y 11,85 kPa. Con 18, Janbu simplificado da 0,921 en el círculo
  publicado, el valor del manual; con 19,5 da 0,910. El manual se contradice con su propio modelo.
- **Una superficie del usuario puede ser ya la crítica.** Entonces su tabla está en el informe, y no se repite.
- **Una consulta de Interpretar sobrevive al cambio de método.** La superficie se guarda con el método que la resolvió, no con el que se
  ve en ese momento.
- **Las dos listas llenas daban un diálogo de 750 px en español**, más que los 728 útiles de una pantalla de 1366×768. Juntas son más
  bajas: 668 px con todos los avisos.
- **La revisión previa a la suite encontró tablas que no decían de qué cálculo eran.** Interpretar puede seguir enseñando el cálculo
  anterior: allí no dejaba guardar la crítica vieja, aunque el informe ya no la imprime. Y una superficie de otro cálculo, marcada a
  mano, salía en el informe sin decirlo. Al revés, Optimizar superficies publica un resultado nuevo con las mismas superficies, y las
  guardadas parecían viejas. Ahora se pregunta por la superficie y no por el cálculo que la contenía.
- **Una superficie del usuario que un método no pudo dividir en dovelas faltaba en silencio.** Lo dicen el diálogo y el agente.
- **El rótulo de un círculo que sigue una capa débil era el de un círculo entero**, y quien lo comprobara a mano obtendría otro factor.

## Qué cambia

- **Generar informe** tiene un grupo nuevo, «Tablas de dovelas», con las superficies del usuario de cada método, marcadas, y las
  guardadas desde Interpretar, que se pueden quitar. Una de un cálculo anterior sale sin marcar, y si se marca su tabla lo dice.
- **Interpretar > Datos > «Añadir tabla de dovelas al informe»** guarda la superficie elegida (la última pulsada o, si no hay, la última
  consulta). Con la crítica no hace falta, y lo dice.
- **El rótulo dice de qué superficie es la tabla**: método, si la definió el usuario, dónde está (el círculo o los dos extremos), si
  sigue una capa débil o la corta el fondo del modelo, el número del cálculo (FS, factor de sobrediseño, Ky o desplazamiento de Newmark)
  y si una comprobación la rechaza. Se escribe en el idioma del momento en que se imprime.
- **`report_generate`** (API y servidor MCP): `user_surfaces`, activado, y `ranks`, los puestos de cada método en `results_get` `top`.
  Responde con `slice_tables`, los rótulos de lo que imprime. Un puesto en el que ningún método tiene superficie sale en `notes`.

Un informe de un modelo con superficies del usuario trae ahora sus tablas sin pedirlo. Con `user_surfaces=False`, o desmarcándolas, sale
el de siempre.

## Tests

- `tests/test_report_surface_tables_v1635.py`. En el círculo publicado del ejemplo 1 de Baker (2003) con envolvente de potencia, el rótulo
  lleva el factor publicado (0,921 ± 0,001) y en cada fila la resistencia es la envolvente en la tensión de esa fila, τ = 1,107·σ^0,86.
  El Ky y el desplazamiento del rótulo, contra la cuña rígida y el pulso rectangular de Newmark (1965). Los 21 cambios
  puestos a propósito en el código nuevo hacen fallar algún caso.
- `test_spanish_paths_v1433.py` y `test_edit_messages_v1434.py` sustituyen el diálogo del informe por un doble: tiene ya lo que la ventana
  le pregunta.
