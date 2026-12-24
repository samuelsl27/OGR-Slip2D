# v0.1.609 — Lo que encontró la revisión de 0.1.601–0.1.608

Dos revisiones adversarias, sin contarles las conclusiones de la tanda. Todo lo de aquí se midió antes de tocarlo.

## La figura (Exportar imagen e imprimir)

- **Un texto largo se cortaba, y el modelo con él, aunque cupiera.** La escala se buscaba en cuatro vueltas que
  quitaban lo que sobresalía. Eso converge al momento para un texto en el extremo derecho del modelo, que es el que
  probaba el test, y casi nada para uno cercano al principio: con el texto anclado al 30 % del ancho quedaba un 24 %
  del error. Ahora se busca por bisección, que vale porque lo cubierto nunca encoge al crecer la escala.
- **La figura de un modelo pequeño salía casi en blanco.** El recuadro sumaba el grosor de los trazos en metros: el
  mismo error de los rótulos, corregido solo para los rótulos. Con un modelo de 1,2 m se perdía casi la mitad del
  ancho; con el de ejemplo, de 50 m, no se notaba.
- **Un objeto de foco muy largo encogía el modelo.** Una línea de foco de -1000 a 1000 dejaba el talud de 50 m en 25
  píxeles. Los objetos de foco se dibujan, pero ya no fijan el recuadro, como en *Ver todo*.
- **Un modelo muy alto pedía una imagen imposible** (1 × 100 m a 1920 px: 132 224 px de alto, 20 s con la ventana
  parada). Hay un tope de 32 767 px por lado y 150 millones en total. Por encima, la figura sale más estrecha y la
  barra lo dice.

## El lienzo

- Una línea de foco horizontal o vertical perdía su dato emergente al alejar el zoom.
- Un objeto de foco con un punto mal escrito en el archivo detenía el dibujo de todo lo que va detrás.
- La magnitud de una carga que empuja hacia +x salía sobre sus propias flechas.
- El rectángulo de esa magnitud se mide por el avance del texto. Sin fuentes (los tests), el que daba Qt caía
  100 000 píxeles a la derecha, y la figura salía en blanco.

## La estadística

- **Interpretar enseñaba la estadística de otro proyecto.** Dejado abierto sobre el proyecto A, tras abrir B y calcular
  su estadística, sus gráficos pintaban la de B, y desde 0.1.608 con un aviso de «modelo anterior» que calcular no
  quitaba. Ahora las entradas quedan en gris.
- El aviso de «modelo anterior» sigue a la vista mientras estén dibujadas la superficie crítica probabilística o las
  mínimas de la estadística. Antes iba en el mensaje de la barra, que dura segundos, y editar el modelo después de
  marcar la entrada no decía nada. Lo lleva también la lista de *Elegir superficies de mínimo global*.

## Tablas y resultados

- En la tabla de soportes, cabeza y cola ordenaban como texto (100 antes que 20): el mismo fallo de D522, en una tabla
  que se había tocado.
- La celda numérica admite números de NumPy; hoy ninguna tabla se los da.
- Una corrida sin ningún método deja vacío el panel; se quedaba el resultado anterior.
- La barra dice «sin superficie crítica» en vez de «ninguna superficie válida»: en una búsqueda de Ky puede haberlas
  válidas y ninguna con Ky.

Dos frases de los changelogs de esta tanda prometían de más. En 0.1.605, lo que no es un número va al final **en orden
ascendente**; en el descendente va al principio. En 0.1.607, el archivo de resultados se escribe siempre que haya
corrida **de Calcular**; un análisis lanzado por un agente sobre la ventana, u *Optimizar superficies*, siguen sin
escribirlo.

## Lo que se deja como está

En la página impresa los rótulos y los vértices conservan su tamaño y los trazos no: uno de 2 píxeles a 300 ppp mide
0,17 mm. Es el grosor normal de un plano, y engordarlos obligaría a tocar el lápiz de cada elemento.

La huella del modelo incluye los datos del resumen del proyecto (el autor, por ejemplo), así que cambiarlos marca como
caducados el resultado y la estadística, aunque ningún análisis los lea. Viene de v0.1.297 y se consulta antes de
tocarlo.

## Pruebas

`tests/test_figure_room_v1609.py`, siete casos, todos en rojo con el código anterior, y casos nuevos en los tests de
0.1.605, 0.1.607 y 0.1.608. Captura de la figura mirada con las fuentes del equipo.
