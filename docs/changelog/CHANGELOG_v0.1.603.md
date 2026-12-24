# OGR Slip2D v0.1.603

**Exportar imagen y la página impresa salen derechas, y la vista previa de impresión ya no sale en blanco** (fichas D512
y D513). Van juntas porque arreglar solo la segunda habría impreso el talud del revés.

## 0. Lo que se encontró

- **D512.** Las dos salidas pintaban la escena, cuya y crece hacia abajo; quien la endereza es la transformación de la
  vista. La coronación salía abajo.
- **D513.** `printer.DevicePixel` no existe en PySide6 6.12 (está en `QPrinter.Unit`). Qt llama a esa función desde una
  señal, así que la excepción se perdía y la página quedaba en blanco. No hay otro enum leído así en el programa.
- **El recuadro.** `itemsBoundingRect` toma por metros los píxeles de los ítems de tamaño fijo (letras, vértices,
  textos), y dejaba una franja vacía o cortaba el texto que sobresalía.
- **La resolución.** Pintada tal cual a 1200 ppp, una letra de 14 puntos y un vértice de 8 píxeles casi no se ven.
- **Un camino equivocado, que conviene recordar.** Para saber si un ítem es de tamaño fijo se miraba también su padre.
  Con PySide6 6.12, llamar a `parentItem()` sobre un ítem **sin** padre se lo entrega a Python, y al morir el envoltorio
  el ítem sale de la escena: de 353 ítems quedaban 3. La primera versión de esta función vaciaba el lienzo que
  exportaba. Se pregunta ahora a `deviceTransform`, y un test cuenta los ítems antes y después.

## 1. Qué cambia

- `ogr_gui/canvas/figure.py` (nuevo): la figura del modelo sobre papel blanco, derecha, con el recuadro del modelo más
  lo que piden los rótulos. La usan *Exportar imagen* y la impresión.
- La página se compone como imagen a 300 ppp, con los tamaños de una pantalla. Deja de ser vectorial.
- Un fallo al pintar la página se dice en la barra de estado y se escribe en la salida de errores.
- La anchura pedida en el diálogo y los colores sobre papel (D350) no cambian. *Copiar imagen* y la exportación de
  Interpretar capturan la vista y ya salían derechas: no se tocan, y un test lo fija.

## 2. Lo que se vio y no se toca

- **Archivo → Imprimir (Ctrl+P)** no imprime: responde «Impresión prevista para v0.2.0». Hoy se imprime desde el botón
  de la vista previa. La ficha suponía que usaba la misma función.
- **Editar → formato de imagen → Vectorial (SVG)** no hace nada: `act_copy_image` copia siempre un mapa de bits
  (regla 7).

## 3. Pruebas

`tests/test_figure_upright_v1603.py`: el talud, más ancho en la base que en la coronación, dice por sí mismo qué lado es
el de arriba, en el PNG, en un PDF hecho por la función de imprimir, en el portapapeles y en Interpretar. Además: ancho
pedido, sin franja vacía, texto largo sin cortar, cabe en la página y el fallo se dice.
