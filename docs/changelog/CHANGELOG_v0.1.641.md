# v0.1.641 — la imagen del agente dibuja lo que acota la búsqueda

## Qué se encontró

- La imagen que pide un agente (`model_render`) no dibujaba los objetos de foco, los límites del talud, las superficies del usuario,
  la rejilla de búsqueda, los puntos de presión ni el agua embalsada (D565). La ventana sí. Un agente que acababa de acotar una
  búsqueda veía la misma imagen que antes, sin nada que le dijera que faltaba algo.
- Copiar a la imagen las reglas del lienzo habría dejado dos sitios que deciden qué foco se dibuja o dónde hay agua.

## Qué cambia

- `model_render` dibuja las seis cosas, con los colores de la ventana. Un foco desactivado sale gris y a trazos.
- **La respuesta dice qué ha dibujado:** `drawn` cuenta cada clase y `partly_outside` nombra las que no caben enteras. El
  encuadre sigue siendo el del modelo, y la rejilla de búsqueda casi siempre asoma por arriba.
- Solo sale la rejilla **puesta a mano**. La automática no está en el modelo: nadie ha acotado nada.
- Dónde está cada cosa lo dice `ogr_api/model_marks.py`, sin Qt, y el lienzo le pregunta. Lo que dibuja la ventana no cambia: la
  misma vista, con todo a la vez, sale igual píxel a píxel antes y después.
- **Las figuras del informe no cambian.** Son de un resultado, y no piden estas marcas. Un modelo sin nada de esto da el mismo PNG.

## Queda fuera

- Lo que la ventana dibuja y la imagen no: la malla, la zona de la grieta de tracción, las letras W, P y D del agua, los vértices, el
  valor de las cargas y los rayos de Sarma.

## Tests

- `tests/test_model_marks_v1641.py`: cada clase cambia los píxeles de su sitio y no los de otro; un círculo de 5000 m no mueve los
  ejes y sale como cortado; un foco con coordenadas no finitas no se dibuja ni falla.
