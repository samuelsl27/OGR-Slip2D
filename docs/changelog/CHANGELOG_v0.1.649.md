# v0.1.649 — los modos de contorno del factor de seguridad hacen lo que dicen

## Qué se encontró

- En *Ver > Opciones de contorno* con el factor de seguridad, tres de los cinco modos no hacían lo que dicen (D572, regla 7). *Líneas* y
  *Relleno (con líneas)* dibujaban lo mismo que *Relleno*, píxel a píxel, y *Desactivado* seguía pintando los centros, en unas bandas de
  color fijas que no eran las de la leyenda.
- *Datos > Contornos suplementarios* es el modo *Relleno (con líneas)* con otro nombre, así que tampoco cambiaba nada. Y su marca no seguía
  al modo elegido en el diálogo.
- Pasaba igual con el Ky y el desplazamiento de Newmark, que se pintan en el mismo mapa.
- Un test, `test_supplemental_contours_switches_the_mode`, daba por bueno el defecto: comprobaba que cambiaba el modo, no el dibujo.

## Qué cambia

- *Desactivado* no pinta ningún centro.
- *Líneas*, *Relleno (con líneas)* y *Contornos suplementarios* salen en gris con su porqué mientras se ve el factor, el Ky o el
  desplazamiento: cada centro es una celda de un solo color y entre ellas no hay isolíneas. Es decisión de la propietaria (2026-12-31);
  la otra opción era interpolar entre centros, que dibuja factores donde no se analizó ninguna superficie.
- Con un campo del agua, los cinco modos siguen como estaban, y *Contornos suplementarios* sale marcado cuando ese es el modo.

La leyenda del factor se queda a la vista con *Desactivado*: las superficies siguen teniendo su factor y la marca del crítico se lee en ella.

Gemela en ogr_ui: `contours` (`has_iso_lines`) y `disabled_reasons` (`no_iso_lines_reason`).

## Un camino equivocado

El plan era borrar las bandas fijas del lienzo, creyendo que solo servían a este defecto. Son las de la **ventana principal**, que pinta los
centros al terminar un cálculo y no tiene opciones de contorno. Se quedan, y quien decide no pintar es Interpretar.

## Tests

- `tests/test_contour_modes_v1649.py`: con el factor, el Ky y Newmark, cada modo que se puede elegir da un dibujo distinto, *Desactivado*
  no deja ninguna celda y los que no se ofrecen tienen motivo; con el agua, los cinco activos y la entrada del menú al día con el diálogo.
- `test_supplemental_contours_switches_the_mode` usa ahora un campo del agua.
