# v0.1.630 — *Asignar material con clic* llega a las capas débiles (D516, segunda parte)

## Qué se encontró

- **La barra mandaba a una herramienta que no servía.** Desde la v0.1.612, una capa débil que se queda en «(ninguna)» dice
  «Asígnale uno con Propiedades → Asignar material con clic». El lienzo no mandaba ese clic a ningún contorno. Sin material
  elegido en el panel, pedía elegir uno.
- **Con un material elegido en el panel era peor**: el clic pintaba la región de debajo, la barra decía «Región pintada» y la
  capa seguía sin material.
- **La función que lo hacía existía y ningún clic la llamaba.** Desde la v0.1.121 admite capas débiles, y los tests de la
  v0.1.612 la llamaban a mano: por eso salían en verde. Los de ahora hacen clic en el lienzo.
- **La pista de la herramienta tampoco era cierta.** Decía «Pulsa un contorno de material para asignarle el material actual»,
  y lo que se pinta es la región.

## Qué cambia

- **El clic sobre una capa débil, a menos de 8 píxeles, abre *Asignar material* para esa capa**, con el panel abierto o sin él
  (decisión de la propietaria, 2026-12-29). La otra opción era dejar la herramienta igual y que el aviso mandara borrar la capa
  y dibujarla otra vez.
- En el resto del modelo se pintan regiones como hasta ahora. Para pintar una región pegada a la capa hay que acercar el zoom
  o hacer clic algo más lejos.
- La capa se encuentra también cuando va por un contacto o por el terreno. Los dos están a la misma distancia del clic, y
  ganaba el primero de la lista.
- Una capa que no se dibuja (*Opciones de visualización*), o que el filtro de selección deja fuera, no recibe el clic.
- Sin materiales definidos, la barra dice dónde se definen, en vez de abrir un diálogo con «(ninguna)» como única opción.
- La pista dice las dos cosas que hace la herramienta.

## Queda fuera

- La página *Geometry* del manual web, que dice que la herramienta no llega a las capas débiles. Es cierto hasta la v0.1.629, y
  se corrige en la web.

- Dos defectos anteriores, vistos al probarlo a mano en el programa abierto. Siguen igual:
  - *Panel de asignar materiales* se abre diciendo «Activo: Arcilla» (el primer material), pero el clic en una región responde
    «Elige primero un material». El panel anuncia su elección antes de que la ventana lo escuche, y hay que elegirlo a mano.
  - La X naranja que marca el enganche a una línea no se dibuja con PySide6 6.12.0, y la consola da un error: `drawForeground`
    suma un `QPoint` y un `QPointF`.

## Tests

`tests/test_weak_layer_assign_click_v1630.py`, 9 casos con clics de verdad en el lienzo.
Con el código anterior fallan 6; los otros 3 protegen lo que ya funcionaba. Además, cada uno de estos tres errores metidos a
propósito hace fallar el suyo: buscar entre todos los contornos y no solo entre las capas, no mirar si la capa se dibuja, y una
tolerancia en metros.
