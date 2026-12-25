# v0.1.613 — El motivo de una entrada de menú en gris se lee entero con cualquier ancho de ventana (D519)

La barra de estado corta con «…» el motivo de una entrada en gris donde empiezan sus indicadores. Con la ventana a
1366 px, el de *Añadir línea de desembalse* acababa en «Ajustes de proy…». La barra guarda el texto entero en su ayuda
emergente, pero el mensaje se borra en cuanto el ratón sale del menú para ir a leerla. No había forma de leerlo.

## Qué cambia

Al dejar el ratón quieto sobre una entrada en gris, su motivo sale entero en una ayuda emergente junto a ella. Vale para
todas las entradas en gris de la ventana principal y de Interpretar, submenús incluidos. La barra sigue igual.

## Un camino que se descartó

La ficha proponía `QMenu.setToolTipsVisible(True)` y copiar el motivo en el `toolTip` de cada acción. Eso habría sacado
también las ayudas de las entradas **activas**, que hoy no salen en ningún menú, y habría dejado el motivo escrito en dos
sitios. Lo hace el filtro que ya ponía el motivo en la barra (`DisabledReasonFilter`), que lee el mismo `statusTip`.

El texto va como texto enriquecido porque Qt no parte las líneas de una ayuda en texto plano: con un motivo largo la
ayuda saldría en una sola línea, más ancha que la pantalla.

**Gemela en ogr_ui:** `disabled_reasons`. Allí el filtro es el mismo y tiene el mismo defecto.

## Tests

`tests/test_disabled_reason_whole_v1613.py`, a 1366 y a 1024 px, sobre las 23 entradas en gris de un proyecto nuevo, con
el control de que una entrada activa no enseña nada.
