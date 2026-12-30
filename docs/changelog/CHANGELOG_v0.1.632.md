# v0.1.632 — «(Ninguno — quitar la asignación)» la quita, y el panel de asignar no se queda abierto sin hacer nada

Los dos defectos del *Panel de asignar materiales* que la v0.1.631 dejó apuntados.

## Qué se encontró

- **La fila «(Ninguno — quitar la asignación)» nunca quitó nada.** La ventana guardaba lo mismo para esa fila que para «no hay
  panel abierto», y el clic en una región contestaba «Elige primero un material».
- **Quitar la asignación no es borrar el clic que pintó la región.** Si el modelo se dividió después de pintarlo, ese clic
  también da material a las regiones vecinas, y borrarlo se lo quitaría a ellas. Y al revés: una región puede tener el suyo por
  un clic que está dentro de otra, y entonces dentro de ella no hay nada que borrar.
- **Una región sin asignar no sale del núcleo sin material.** `resolve_regions` le pone el identificador del primero de la
  lista, igual que a una pintada con él. La primera versión del arreglo buscaba un vacío que no existe, y sus tests también.
- **Tras Esc, el panel seguía diciendo «Activo: Arcilla» y el clic no hacía nada.** Lo mismo al cambiar a *Desplazar* o a
  cualquier otra herramienta. Volver a pedir el panel en el menú solo lo traía delante.

## Qué cambia

- Con esa fila elegida, el clic deja la región sin material propio y **ninguna otra región cambia**. Es un solo paso de
  deshacer. La barra de estado dice con qué se queda: «Asignación quitada: toma «Arcilla», el primero de la lista». Si no
  tenía ninguno, lo dice y no deja paso.
- También sirve para una región que apuntaba a un material borrado.
- El panel dice si el clic pinta o no. Al salir con Esc, o al coger otra herramienta, pone «En pausa: haz clic en un material
  para seguir pintando».
- Se sigue pintando con un clic en un material del panel, también en el que ya estaba marcado, o con Intro. También desde el
  menú, con *Panel de asignar materiales* o con *Asignar material con clic*: los dos siguen con el material marcado.

La regla está en `ogr_api/region_unassign.py`, sin Qt. No calcula por su cuenta de qué clic hereda cada región: se lo pregunta
al núcleo después de cada cambio.

## Queda fuera

- **La lista del panel no se actualiza mientras está abierto.** Un material definido después no aparece, tampoco al volver a
  pedir el panel en el menú, y al abrir otro proyecto siguen los materiales del anterior. Hay que cerrarlo y abrirlo. Es
  anterior a esta versión, y está comprobado.
- El agente no tiene una herramienta para quitar la asignación: `material_assign` solo pinta.

## Tests

- `tests/test_assign_panel_none_and_pause_v1632.py`, 9 casos: cinco de la regla sin ventana (dos clics en la misma región, el
  clic que alimenta a una vecina, el que está en la vecina, una lente y un material borrado) y cuatro con el menú, el panel y
  clics de verdad.

Los cuatro de la ventana fallan con el código de la v0.1.631. De los cinco de la regla, tres fallan con el arreglo ingenuo, el
que solo borra los clics de dentro de la región: los de las vecinas y la lente.
