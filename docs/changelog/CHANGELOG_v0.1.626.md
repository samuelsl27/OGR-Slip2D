# v0.1.626 — Interpretar dibuja los contornos del agua, con su propia escala (D570)

Es la versión publicada de las cuatro: 0.1.623 (D529), 0.1.624 y 0.1.625 (spec 012, D528 y D564) salen con ella.

## Qué se encontró

- **El dibujo engañaba.** Con *Presión intersticial* en *Ver → Opciones de contornos*, la leyenda pasaba a presiones y el
  lienzo seguía pintando el mapa de centros: 20 factores de seguridad, de 1,139 a 8,960, con la escala de −81 a 183 kPa.
- ***Agua subterránea → Opciones de contornos* no hacía nada**, desde la 0.1.59: guardaba lo elegido y no lo leía nadie.
- **El agua en reposo tiene una sola altura total, y un cálculo la da con redondeo.** Ajustada la escala a ese ruido, 1e-13
  del valor llenaba la paleta, y con cotas de 1000 m los niveles eran el mismo número y el dibujo fallaba. Se vio al probar
  el arreglo, no antes.

## Qué cambia

- **Manda el campo elegido.** Uno del agua se dibuja sobre la malla, en los colores y niveles de la leyenda, bajo los
  contornos y las superficies; mientras tanto no se pinta el mapa de centros. Decisión de la propietaria.
- La leyenda y las opciones van en las unidades del proyecto, y la leyenda dice cuál.
- La entrada de *Agua subterránea* abre las mismas opciones que la de *Ver*, en un campo del agua, y sin él está en gris con
  su motivo. Hay un solo juego de opciones.
- Un campo recalculado se dibuja en su nueva escala. Si desaparece, vuelve la del resultado.

## Queda fuera

Vistos al hacerlo y abiertos: con el factor de seguridad, los modos *Líneas* y *Relleno (con líneas)* no cambian el dibujo y
*Desactivado* sigue pintando el mapa (D572); y *Definir datos de usuario* calcula un campo que nada dibuja (D573).

## Tests

`tests/test_interpret_water_contours_v1626.py`: el color en un nodo es el de su valor, y cada opción mueve el dibujo. Se
retira `test_groundwater_contours_are_separate`, que asignaba el atributo a mano y comparaba dos objetos: no decía nada de
lo que se ve.

`contours.py` cambia: revisar si tiene gemela en `ogr_ui`.
