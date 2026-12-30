# v0.1.633 — la lista del panel de asignar materiales es la del modelo

El defecto del *Panel de asignar materiales* que la v0.1.632 dejó apuntado.

## Qué se encontró

- **La lista se escribía una vez, al abrir el panel.** Un material definido después no aparecía, ni siquiera al volver a pedir
  el panel en el menú, y uno renombrado o recoloreado seguía como antes.
- **Al abrir otro proyecto seguían los materiales del anterior.** Pintar con uno de ellos se rechazaba («ya no existe: elige
  otro», desde la v0.1.435), pero la lista no ofrecía ninguno válido: había que cerrar el panel y abrirlo.

## Qué cambia

- Con el panel abierto, sus filas son los materiales que tiene el proyecto en cada momento, los cambie quien los cambie:
  *Definir materiales*, Deshacer y Rehacer, un agente u otro proyecto.
- **Seguir la lista no elige por el usuario.** El material marcado sigue marcado. Si se elimina, no queda ninguno marcado: el
  panel dice «Ningún material seleccionado» y el clic pide otro. Marcar el primero habría hecho que el siguiente clic pintara
  con algo que nadie eligió. Si Deshacer lo devuelve, vuelve a estar marcado.
- Tampoco cambia de herramienta: un panel en pausa sigue en pausa.
- Una edición de otra cosa no toca las filas, así que no se pierde el desplazamiento de la lista.

Un tropiezo que evitar: en una lista sin fila marcada, Qt hace «actual» la primera en cuanto recibe el foco, sin marcarla. El
panel miraba la fila actual y habría dicho «Activo: (Ninguno — quitar la asignación)» con nada elegido. Ahora mira la marcada.

## Queda fuera

- El agente sigue sin una herramienta para quitar la asignación de una región (v0.1.632).

## Tests

- `tests/test_assign_panel_follows_materials_v1633.py`, 8 casos, con el menú, el panel y clics de verdad. Con el código de la
  v0.1.632 fallan seis. Los otros dos vigilan lo que ya iba bien: que la fila «(Ninguno)» siga marcada y que una edición de otra
  cosa no reescriba la lista.
