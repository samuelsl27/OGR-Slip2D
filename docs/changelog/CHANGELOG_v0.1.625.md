# v0.1.625 — Interpretar, versión B: el factor frente a λ y por método, exportar lo elegido y la leyenda en su sitio (spec 012)

Segunda mitad de la spec 012: RF-7 a RF-9 y RF-11 a RF-13. Sale con la 0.1.626.

## Qué se encontró

- ***Opciones de leyenda* escribía solo en la leyenda.** Una leyenda por bandas pasaba a degradado sobre un dibujo por
  bandas, y el siguiente refresco lo deshacía. Ahora escribe en los ajustes de contorno, que leen las dos.
- **La palabra GRID decía apagado con la rejilla dibujada**, y su primer clic no hacía nada.
- **RF-11 ya estaba hecho**: el combo de método lleva el factor. Solo le faltaba el test.
- La revisión de la ventana entera encontró doce mezclas entre piezas. Las que engañaban: un rótulo puesto sobre una
  consulta de Bishop con Ordinary en pantalla leía el factor de uno con el nombre del otro, y una ventana Interpretar de un
  modelo anterior deshacía los pasos del nuevo.
- La ficha de *Data Tips* se calculaba en cada movimiento del ratón: 0,6 s entre 20 000 superficies. Ahora, cuando Qt la
  pide.

## Qué cambia

- **Factor frente a λ** (RF-7) de la superficie crítica, con el corte de las dos curvas. Resuelve de nuevo **una**
  superficie; la búsqueda no guarda nada más. Si no sale el factor publicado, no hay curva y se dice.
- **Factor crítico por método** (RF-8), en una gráfica.
- **Exportar datos en bruto** (RF-9): todas las superficies, la mínima de cada centro o las que se ven, y qué columnas.
- **Leyenda** (RF-12) en su panel o en cualquier esquina, con o sin fondo, y en el mismo sitio al imprimir.
- **Ver → Restablecer la vista** (RF-13): vuelve a como se abrió. Las consultas, los rótulos y el método se quedan.

## Validación

Las curvas se cruzan en el λ y el factor publicados, y en λ = 0 son Bishop y Janbu simplificados.

Gemelas en `ogr_ui` que cambian: `widgets/legend.py`, `xy_chart.py`.
