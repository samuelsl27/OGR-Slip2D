# OGR Slip2D v0.1.604

**Los objetos de foco se ven en el lienzo, donde recortan la búsqueda** (ficha D514).

## 0. Lo que se encontró

Un punto, una línea, una ventana o una tangente de foco se guardaban, se listaban en su gestor y cambiaban la búsqueda,
pero el lienzo no tenía ningún código que los dibujara.

## 1. Qué cambia

- Se dibuja lo que filtra `FocusObject.accepts_circle`: la ventana, su polígono; la línea, su segmento; el punto, una
  cruz y el círculo de su tolerancia; la tangente, su segmento y la banda de su tolerancia a cada lado.
- **Lo que el dibujo no dice de la tangente:** el filtro usa la recta entera, no solo el segmento dibujado.
- Uno desactivado sale gris y a trazos. El dato emergente dice el tipo, la tolerancia y si está desactivado.
- El interior de una ventana de foco sigue siendo del terreno para el ratón, como el del contorno exterior (D322).
- Un objeto que el motor no lee, o con una coordenada que no es un número, no se dibuja ni rompe el redibujado.
- Interpretar comparte el lienzo, así que también los enseña, y *Exportar imagen* también.

La búsqueda, el gestor y sus textos no cambian.

## 2. Lo que queda fuera

`model_render`, la imagen que pide un agente sin ventana abierta, no los dibuja; tampoco dibuja los límites del talud ni
las superficies del usuario.

## 3. Pruebas

`tests/test_focus_on_canvas_v1604.py`: un ítem por objeto y en su sitio; un círculo por el borde de lo dibujado está
justo en el límite del filtro; desactivado; no válido; alta, desactivación y borrado desde el menú y desde un agente;
Interpretar.
