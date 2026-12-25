# v0.1.612 — Asignar «(ninguna)» a una capa débil ya no dice que se ha asignado un material (D516)

Al dibujar una capa débil, el programa pregunta de qué material es, y el diálogo se abre en «(ninguna)». Al aceptarlo
así, la barra decía «Material de la capa débil asignado.» y la capa se quedaba sin material: justo lo que la pregunta
quiere evitar. La validación lo avisaba después (`model.weak_layer_no_material`), pero la barra ya había dicho lo
contrario.

## Qué cambia

- La barra dice lo que ha pasado: asignado, quitado, o que la capa débil no tiene material, que no aporta resistencia
  propia y con qué herramienta se le da uno.
- Una respuesta que no cambia nada no deja un paso de deshacer.
- El mismo defecto estaba en *Asignar material con clic*, que decía «Material asignado.» con «(ninguna)». Las dos
  puertas pasan ahora por el mismo método.

«(ninguna)» sigue siendo la opción con la que se abre el diálogo. Preseleccionar el primer material daría a la capa una
resistencia que nadie ha elegido, y ese error no se vería.

## Tests

`tests/test_weak_layer_no_material_v1612.py`: las dos puertas, los dos idiomas y los pasos de deshacer. Sus cinco casos
fallan con el código anterior.
