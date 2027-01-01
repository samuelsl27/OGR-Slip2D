# v0.1.654 — el aspecto, el idioma y las guardas de la ventana son los de `ogr_ui`

Primer paso de la spec 014. Ningún resultado cambia: no se ha tocado el motor.

## Por qué

`ogr_ui` (paquete `ogr-gui`, repositorio OGR-GUI) nació como copia de piezas de este programa. Desde entonces cada lado corregía lo suyo, y
un defecto había que arreglarlo dos veces. Ahora hay una sola, fijada a una etiqueta como el núcleo: **v0.2.12**.

## Qué cambia en la pantalla

- **Bordes.** Los de botones y campos se ven más en los dos temas; los botones de texto fuera de una barra llevan uno, y la pestaña activa,
  una línea arriba.
- **Fila elegida.** En listas y tablas lleva fondo azul y una marca a la izquierda; en Windows 11 casi no se distinguía. En *Definir
  materiales*, el nombre del material elegido va en negro o blanco y no en su color, que sigue en la muestra de al lado.
- **Palancas apagadas** de la barra de estado: contraste de 8,02 en claro y 6,80 en oscuro (eran 4,08 y 4,04).
- **Acerca de** dice también la versión de `ogr-gui`.

El idioma y el tema guardados se conservan.

## Qué cambia en el código

- Se borran de `ogr_gui` los temas, el catálogo de iconos, `button_floor`, `wheel_guard`, `gc_guard` y `qt_catalog`. Quien los usaba los
  importa de `ogr_ui`.
- `ogr_gui/i18n` conserva el español de este programa y lo registra en `ogr_ui.i18n`, cuyas funciones reexporta. Salen 328 textos que
  `ogr_ui` ya dice con las mismas palabras.
- El estilo de la suite (`install_style`) se pone al arrancar, no en la ventana: los tests siguen con el de la plataforma.
- El runner fija y comprueba los dos paquetes: se niega a correr con otra versión de cualquiera.
- El aviso de terceros de los instaladores nombra OGR GUI, lleva las licencias de sus cinco paletas de otros autores y atribuye los iconos
  de Font Awesome, que son CC BY 4.0. **Esto último faltaba**: solo constaba la licencia de las fuentes.

## Qué se encontró

- **Seis textos tienen otro español en `ogr_ui`.** Se queda el de este programa: dos nombran su botón «Adoptar esta forma» y cuatro usan
  comillas españolas. Un test fija la lista.
- **El idioma activo no se puede reexportar.** `from ogr_ui.i18n import _LANG` copiaría el valor del momento, y quien lo leyera aquí vería
  siempre el inglés. No se reexporta, y un test comprueba que no está.
- **Un mismo módulo con dos nombres engaña a los tests.** En el ensayo, hecho con módulos puente, todo funcionaba; pero cambiar una variable
  en el puente no cambiaba la pieza. Por eso se reescriben las importaciones en vez de dejar puentes.
- **Reescribir el diccionario sin su sangrado** habría cambiado 18 000 líneas y borrado la autoría de cada una. Conservándolo son 1188.

## Tests

- `test_ogr_ui_adopted_v1654` (nuevo): una sola copia de cada pieza, con la lista de las que faltan por adoptar, que solo puede menguar;
  solo `ogr_gui` importa `ogr_ui`; un solo idioma; el estilo, al arrancar; y los avisos de licencia.
- `test_runner_wrapper_v1473` y `test_version_consistency_v176` comprueban las dos fijaciones.
- `test_dark_theme_v1316` lleva el color nuevo de las palancas apagadas.
- `test_i18n_coverage_v141` busca traducciones sin hacer solo en el español de este programa.
- Los de la rueda, el recolector, los botones y los temas se quedan, y ahora prueban la pieza de `ogr_ui` dentro de esta ventana.

## Comprobado

- La ventana principal, *Definir materiales* y *Ajustes del proyecto*, en los dos temas, son iguales píxel a píxel a las capturas con las que
  se aprobó la spec.
- El programa congelado en Windows pasa su autocomprobación y lleva los módulos adoptados. Los instaladores no se han construido.
- Suite entera: 8863 tests, 8861 pasan y 2 se saltan, como siempre en Windows. Comparada test a test con la 0.1.653, solo cambian los 17
  nuevos, uno que cambia de nombre y dos que en la corrida de partida se saltaban por no tener el banco al lado.
- La primera corrida dio un fallo: la guarda de las cachés de los tests toma por caché cualquier tabla llamada `_SHARED`, y así se llamaba
  una nueva. Se renombró y se repitió la suite entera.

## Lo que falta

Los pasos 2 y 3 no esperan nada. Los contornos, la leyenda y las gráficas necesitan antes algo de OGR-GUI, ya pedido por escrito.
