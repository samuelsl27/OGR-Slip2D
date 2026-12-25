# v0.1.616 — El resultado del retroanálisis se puede releer, y dice su unidad (D527)

## Qué se encontró

*Análisis → Retroanálisis de la fuerza de soporte* enseñaba lo que había
calculado en un solo sitio: la barra de estado, durante 15 segundos. Pasado ese
tiempo no quedaba en ninguna parte de la interfaz. Las **notas** del cálculo sí
se guardaban desde v0.1.363 (D340), así que la barra decía «[2 nota(s) en
Análisis → Notas del análisis]» y allí estaban los avisos de un resultado que ya
no se veía. Para releer el número había que volver a calcularlo.

Al compararlo con el retroanálisis de **Interpretar** apareció el otro defecto:
allí las fuerzas salían «activa: 97.33 / pasiva: 145.99», sin unidad y siempre
en SI. En un proyecto imperial eran kN/m presentados como si fueran lbs/ft, un
factor de 68,5. La ventana principal lo tenía corregido desde v0.1.369 (D343);
Interpretar no, porque la conversión era un método privado de la otra ventana.

## Qué cambia

- El resultado es la **primera nota** de la sección «Retroanálisis de la fuerza
  de soporte», con el mismo texto que la barra. El número de notas que anuncia
  la barra lo cuenta.
- Si el cálculo no encuentra fuerza, no se añade: se sigue diciendo por qué en
  su ventana, como antes.
- `ogr_gui.labels.force_per_length(project)` sustituye a
  `MainWindow._force_per_length`, y la usan las dos ventanas.
- Interpretar enseña la activa y la pasiva en las unidades del proyecto y con la
  unidad.

Ningún número calculado cambia.

## Tests

`tests/test_back_analysis_kept_v1616.py`. La conversión se comprueba con la
definición de la libra-fuerza y del pie, no con la tabla del programa.

Se han actualizado cuatro archivos que fijaban el texto anterior, y es un cambio
a propósito: `test_task_notes_v1363` (el resultado cuenta como nota; un cálculo
sin avisos ya no deja el panel vacío) y `test_interpret_back_analysis_v1440`,
`test_back_analysis_rules_v1441` y `test_windows_user_surfaces_v1443` (la unidad
detrás de cada fuerza). Las capturas de aquellas versiones no se tocan: el test
les añade la unidad, así que los números siguen siendo los medidos entonces.
