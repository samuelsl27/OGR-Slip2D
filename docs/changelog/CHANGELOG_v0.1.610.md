# v0.1.610 — Los textos y los tests, listos para OGR Core 0.2.35

OGR Core 0.2.35, aún sin etiquetar, remuestrea el registro sísmico de paso irregular (D515) y nombra los extremos de
contacto que el constructor de regiones prolonga hasta el contorno exterior (D520). Eso cambia dos frases y añade
cinco. Sin su español, la ventana las enseñaría en inglés, y los tests que fijan las frases saldrían en rojo contra ese
núcleo.

Esta versión pone lo que se puede poner antes. **La fijación sigue en 0.2.34 y el programa hace lo mismo que en
0.1.609.** Avisar en la ventana de los extremos prolongados y corregir la ayuda del extremo suelto del DXF van con la
fijación nueva. D515 y D520 siguen abiertas.

## Qué entra

- El español de las siete frases, con los mismos campos. El de las dos que cambian no sustituye al antiguo: están los
  dos hasta que se suba la fijación.
- Las muestras de los tres tests que fijan las frases (`test_edit_messages_v1434`, `test_dxf_messages_v1334`,
  `test_model_notes_v1347`). Cada una cuenta solo si el núcleo que se prueba la trae. Las inglesas salen de llamar a
  ese núcleo con archivos y modelos reales, no de copiar su catálogo.

## Lo que se vio

- Un cuarto test decía lo contrario de la decisión nueva: `test_newmark_v1127` fijaba que un paso irregular «se avisa,
  no se remuestrea». No estaba en la lista del encargo y apareció al correr contra el núcleo nuevo los 53 archivos
  que tocan registros, regiones, limpieza de geometría y DXF. Ahora comprueba a mano la interpolación (1, 2, 2,25,
  2,5, 2,75, 3) cuando el núcleo remuestrea.
- «time step is not constant» estaba congelada como el inglés de 0.1.433, que no se mueve. Aquí se mueve a propósito:
  la muestra antigua se queda como está, y la nueva ocupa su sitio solo con un núcleo que remuestrea.
- El diálogo de registros sísmicos se prueba también con el archivo que el núcleo nuevo rechaza (pasos de 0,00001 s y
  de 40 s: harían falta cuatro millones de muestras). El 0.2.34 lo importa con el primer paso para todos.

## Pruebas

Los cuatro archivos, en verde con el núcleo fijado y con el árbol de OGR Core 0.2.35.dev0 (e64d3af). La suite entera,
con `--jobs 4` y el núcleo fijado: 8331 tests, ninguno fallado, 2 omitidos. La entera contra el núcleo nuevo la corre
la sesión de OGR-Core antes de etiquetar.
