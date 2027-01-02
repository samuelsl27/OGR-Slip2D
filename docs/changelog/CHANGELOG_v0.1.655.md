# v0.1.655 — los diálogos recuerdan la carpeta, y las tareas son las de `ogr_ui`

Segundo paso de la spec 014. Ningún resultado cambia: no se ha tocado el motor.

## Qué cambia para quien lo usa

- **La última carpeta se recuerda entre sesiones** (decisión P4 de la propietaria). Los diálogos de archivo empiezan, por este orden y si
  existe, en la última carpeta usada en esa ventana, en la del proyecto, en la última de la sesión anterior o en Documentos. Se guarda con el
  idioma y el tema, en este equipo. Cuenta también el proyecto que se abre con doble clic.
- **Tres diálogos que no lo hacían, ahora también:** importar la curva de permeabilidad, el acelerograma y la malla de presiones.

Lo demás se ve igual: 36 diálogos y los cuatro estados del diálogo de progreso, en los dos temas.

## Qué cambia en el código

- Se borran de `ogr_gui` `dialog_size`, `disabled_reasons`, `file_folders`, `background` y los dos diálogos de progreso. Vienen de `ogr_ui`.
- Lo que es solo de este programa se queda, con nombre propio: `clear_layout` en `layouts.py`, la escritura del archivo de resultados en
  `results_writer.py` y `no_iso_lines_reason` en `contours.py`, junto a la regla que explica. Así ningún módulo tiene el nombre de uno de
  `ogr_ui` sin serlo.
- `user_prefs` da un objeto, `PREFERENCES`, y conserva la firma de los proyectos nuevos. El archivo de preferencias es el mismo, con las mismas claves.
- La ventana entrega a `ogr_ui.background` los puntos de control y la fase del núcleo, y el texto «Optimizando la superficie crítica…»
  (`install_progress`): `ogr_ui` no conoce el núcleo.

## Qué se encontró

- **Los tres diálogos que preguntaban a Qt directamente.** La v0.1.418 (D355) dio por cubiertos todos los diálogos de archivo, pero miró
  solo los de las dos ventanas. Estos tres se abren desde otro diálogo y empezaban en la carpeta desde la que se arrancó el programa.
- **Un censo que miraba casi nada.** El test de los títulos sin traducir buscaba `QFileDialog.get*`, y desde la v0.1.418 casi todo pasa por
  `file_folders`: veía 3 llamadas. Al pasar también esas tres habría seguido en verde sin mirar ninguna. Ahora busca los dos nombres y
  exige encontrar al menos 16.
- **Guardar la carpeta la filtra entre tests.** La docstring de `file_folders` avisaba: cada test que elige un archivo deja cambiadas las
  preferencias. El detector de fugas señaló once archivos, y otro test fallaba por lo que dejaban. Cada uno la repone con
  `tests/_last_folder.py`; no va a la lista blanca, porque sí cambia lo que ve el siguiente.
- **Un test sustituía el diálogo donde ya no se buscaba** y abría el de verdad, que sin pantalla espera para siempre. Se vio porque su grupo
  no terminaba.

## Tests

- `test_ogr_ui_tasks_folders_v1655` (nuevo): la carpeta en la sesión siguiente, también si ya no existe o si el proyecto entra por doble
  clic; los tres diálogos; que ninguno pregunte a Qt directamente; y lo que la ventana entrega a `ogr_ui`.
- Quitando `install_progress` fallan dos tests de *Cancelar* que ya estaban, además del nuevo: sin él, una filtración no se puede parar.
- `test_ogr_ui_adopted_v1654`: la lista de piezas por adoptar baja de trece a ocho.
- Los demás se quedan, y ahora prueban la pieza de `ogr_ui` dentro de este programa.

## Comprobado

- Suite entera: 8870 tests, 8868 pasan y 2 se saltan, como siempre en Windows. Comparada test a test con la 0.1.654, solo cambian los siete
  nuevos y dos que cambian de nombre.
- Las capturas de los diálogos, píxel a píxel contra la 0.1.654. Solo difiere el de importar DXF, que también difiere entre dos corridas de la
  0.1.654.
- El programa congelado en Windows pasa su autocomprobación. Los instaladores no se han construido.

## Lo que falta

El paso 3 (barra de estado, enganche y números) no espera nada. Los contornos, la leyenda y las gráficas esperan a OGR-GUI.
