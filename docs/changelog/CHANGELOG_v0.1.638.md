# v0.1.638 — la opción «Vectorial (SVG)» copia un SVG

## Qué se encontró

- *Editar > Formato de imagen > Vectorial (SVG)* no cambiaba nada (D562). La ventana guardaba la elección, la barra prometía datos
  vectoriales, y *Copiar imagen* ponía el mismo mapa de bits con las dos opciones. Llevaba así desde la 0.1.56, y su test solo miraba
  que la elección se guardara.
- La regla no está en la escena: se pinta aparte, encima de la vista. Un SVG hecho solo con la escena salía sin ella.

## Qué cambia

- Con *Vectorial*, *Copiar imagen* pone en el portapapeles un SVG **y** el mapa de bits. El programa donde se pega coge el que
  entiende, y la barra lo dice. *Mapa de bits* sigue siendo lo de siempre y lo que trae una ventana nueva.
- El SVG es de trazas: los contornos son líneas y los rótulos, texto. No lleva ninguna imagen dentro, salvo las que el usuario haya
  puesto como anotación.
- ***Exportar imagen* ofrece también `.svg`** (decisión de la propietaria, 2026-12-30), con el modelo entero y sobre blanco, como el
  PNG. No pregunta la anchura, porque un dibujo de trazas no tiene píxeles.
- La autocomprobación del ejecutable escribe un SVG: si el instalador perdiera `QtSvg`, se vería ahí.

## Queda fuera

- *Copiar imagen* de Interpretar sigue copiando un mapa de bits: allí no hay *Formato de imagen*.
- Qué programas de Windows pegan el SVG del portapapeles está por probar a mano. Donde no se pueda, sirve el archivo exportado.

## Tests

- `tests/test_svg_figure_v1638.py`: los formatos del portapapeles, las trazas en el texto del SVG y la coronación arriba al leerlo.
