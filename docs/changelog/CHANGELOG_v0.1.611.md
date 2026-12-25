# v0.1.611 — OGR Core 0.2.35: el registro irregular se remuestrea y los extremos prolongados se dicen (D515, D520)

La fijación sube de `ogr-core` 0.2.34 a **0.2.35**. Con ella se cierran las dos fichas que esperaban al núcleo.

## D515 — un registro de paso irregular dura lo que dura

El lector tomaba el primer intervalo para todos: el registro de la ficha (0; 0,01; 0,03; 0,04 y 0,07 s) duraba 0,04 s
en vez de 0,07 s, y con él cambiaba el desplazamiento de Newmark. El núcleo lo remuestrea ahora al paso común, por
interpolación lineal, y el diálogo de registros lo dice: 5 muestras leídas, 8 generadas, 0,01 s, 0,07 s. Un archivo
que necesitaría más de 200 000 muestras se rechaza («No se importó nada: no hay un paso de tiempo común razonable…»).

## D520 — un contacto que se queda corto se prolonga, y ahora se dice

Un extremo de contacto que está dentro del modelo y no toca otro contorno se prolonga en línea recta hasta el
exterior. Un contacto dibujado 0,6 m corto atraviesa el que tenía delante y parte en dos la capa de detrás, sin avisar.
**Las regiones no cambian** (decisión de la propietaria: decirlo, no mover ninguna). Se dice en cuatro sitios:

- `project_validate` del agente, como aviso: el modelo se puede calcular.
- La barra de estado, al abrir y al dejar de editar la geometría, junto al aviso de los contactos soldados (D449).
- *Limpiar geometría*: la línea del contorno decía «sin problemas» y ahora marca el extremo; al final, dónde está, hasta
  dónde llega y qué contornos cruza, por su número en la lista. `geometry_cleanup` del agente devuelve lo mismo en
  `extended_ends`.
- La ayuda del extremo suelto en los problemas del DXF, que decía que la región no se cerraría. Era falso: se cierra.

## Lo que se vio

- La barra de estado repetía todos los avisos en cuanto aparecía uno nuevo. Con los extremos prolongados se habría
  notado al dibujar un contacto tras otro, así que ahora dice solo el nuevo. También vale para los soldados de D449.
- El aviso es largo y en 1366 px la barra lo corta con «…». Es D519, abierta: el texto entero está en *Limpiar
  geometría* y en `project_validate`.
- En los modelos del banco es raro: de 664 geometrías distintas, una tiene un extremo así.
- La prolongación sigue llegando hasta el contorno exterior y no se detiene en el primer contacto que encuentra.
  Queda fuera por decisión de la propietaria: movería regiones.

## La CI de Linux, en rojo desde v0.1.602 por un test

`test_its_size_does_not_follow_the_zoom` contaba píxeles naranjas por encima de un umbral, y en Linux salían 43 y 71
con el mismo texto al mismo tamaño: al hacer zoom, el texto cae en otra fracción de píxel y cambia el suavizado de sus
bordes. El dibujo estaba bien. En Windows no se veía porque la plataforma sin pantalla no tiene fuentes y Qt pinta
cajas. Ahora se mide la tinta total, en un recuadro donde cabe el texto entero, y un control comprueba que un texto que
sí crece con el zoom se detecta (88d7a3a).

## Tests

- `test_contacts_extended_v1611.py`, nuevo: la premisa con áreas calculadas a mano (160, 240, 240 y 360 m² frente a 240,
  360 y 400 m²), los avisos y el informe en los dos idiomas.
- `test_edit_messages_v1434`: el diálogo de registros, con los tiempos de la ficha D515.
- Los cuatro tests que en 0.1.610 miraban qué núcleo había dejan de hacerlo, y se va el español de las dos frases que el
  núcleo ya no escribe.
