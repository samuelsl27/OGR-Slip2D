# v0.1.629 — El apoyo de las placas de un anclaje helicoidal, con tope a 2 diámetros (spec 013)

## Qué se encontró

- **El apoyo de cada placa crecía con la profundidad sin límite.** Frente a los dos grupos de ensayos de arranque en arena con
  el rozamiento conocido, la suma de las placas sale 2,9 veces lo medido (Tsuha y Aoki, 18 ensayos) y 1,9 (Mitsch y Clemence,
  13). En un talud eso queda del lado inseguro. La regla está en OGR-Core v0.2.38, con su cuenta y sus ensayos.
- **Con los 24 ensayos a tamaño real no se puede afirmar tanto**: su rozamiento se estima del SPT, y sale 2,9 o 1,3 según con
  qué correlación. La spec decía «tres grupos, entre 1.9 y 2.9 veces», más rotundo que los datos, y se ha matizado.
- **El programa no enseñaba con qué fórmula calculaba**, porque solo había una. Ahora hay dos, y dos anclajes con los mismos
  datos pueden dar distinto según cuándo se crearon. Por eso lo dicen el diálogo, la tabla de propiedades, el *data tip* y un
  aviso del análisis.
- **Un anclaje colocado sin conjunto de propiedades resuelve a un objeto nuevo cada vez.** El aviso, dicho por objeto, salía
  una vez por anclaje. Se dice una sola vez para todos ellos.

## Qué cambia

- **Definir soporte, pestaña «Anclaje»: «Apoyo de las placas»**, con «Con tope a 2 diámetros» y «Con toda la tensión vertical».
- **Los anclajes nuevos nacen con tope**, desde el diálogo, un agente o un script. El mismo anclaje creado antes y ahora da
  distinto: en el modelo publicado, 71,8849 kN/m con tope y 73,5309 sin él.
- **Un archivo guardado no cambia**: da el mismo factor, y se guarda como estaba. El caso «manual 02, problema 111»
  conserva los suyos, bit a bit en los diez métodos.
- **Calcular con anclajes colocados sin tope lo avisa**, una vez por conjunto, y dice dónde se cambia. No cambia nada solo.
- **Un valor desconocido no se toma por ninguno de los dos**: el soporte queda fuera del cálculo con su motivo, y el diálogo lo
  enseña y lo conserva. El motivo sale en inglés, como los demás que escribe el núcleo.
- La ayuda de `support_type_set` nombra la opción y sus dos valores.
- La fijación del núcleo sube a la v0.2.38.

## Antes de compartir un archivo

**Un archivo con un anclaje con tope no se abre en una versión anterior**: falla con un parámetro que no conoce. Los que no lo
usan se siguen abriendo.

## Queda fuera

- La página de la web, que va con la versión publicada.
- `"plate_bearing": null`, escrito a mano en un archivo. El cálculo lo rechaza con su motivo, pero el diálogo lo toma por «nada
  guardado», enseña la primera opción y Aceptar la escribe. Es la regla de todos los desplegables (D462), y el programa no
  escribe nunca un nulo ahí.

## Tests

`tests/test_helical_plate_bearing_v1629.py`, 26 casos, contra los valores publicados y las cuentas a mano de la spec. Con nueve
errores metidos a propósito (perder la opción al editar, duplicar o por un agente, cruzar las etiquetas, repetir o callar el
aviso…), cada uno hace fallar alguno. El del banco se salta donde el banco no está.

`tests/test_helical_anchor_v1124.py` pide la fórmula sin tope, que es la del modelo publicado, y no cambia ningún valor
esperado. `test_the_published_model_says_nothing` espera el aviso nuevo, y solo ese.
