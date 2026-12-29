# Spec 012 — Mejoras de la ventana Interpretar

> Estado: **implementada** (2026-12-29), publicada con v0.1.626. Se hizo en **dos versiones** (decisión de la propietaria):
> la **A** con RF-1 a RF-6 y RF-10 (datos de dovela, valores sobre la superficie, anotaciones, impresión con
> cajetín, *data tips*), la **B** con RF-7 a RF-9 y RF-11 a RF-13. El prompt para resolverla es la ficha **D530**
> del banco de la reevaluación (`_auditoria/doc/prompts_largos/D530.md`). Sale del Lote 12 de la reevaluación de
> diciembre de 2026: `docs/audits/AUDITORIA_INTERPRETAR_2026-12-08.md`, la comparación función por función con la
> interfaz de referencia. Modelo de disposición, decisión de la propietaria: la **clásica, sin panel izquierdo
> fijo**, pero con todas las funciones de la nueva.

## Contexto y objetivo

Interpretar ya tiene casi todos los menús de la referencia y varias funciones propias (cuerpo libre, punto de
cruce, tabla ordenable, tornado, superficies inválidas, vectores y líneas de corriente). Lo que le falta es lo
que un revisor usa para **fiarse de un número y llevarlo a un informe**: los datos completos de cada dovela,
los valores dibujados sobre la superficie, anotar la figura e imprimirla con su cajetín. Y un ajuste que no hace
nada (D528).

## Usuarios / actores

- Ingeniero que revisa un cálculo propio o ajeno, dovela a dovela.
- Quien prepara las figuras de un informe.
- Quien compara OGR con otro programa o con un caso publicado (el banco de verificación).

## Historias de usuario

- H1: Como revisor quiero ver todos los datos de una dovela, incluidas las fuerzas entre dovelas, y pasar a la
  siguiente sin cerrar nada, para comprobar el equilibrio dovela a dovela.
- H2: Como revisor quiero ver la tensión normal, la resistencia o la presión intersticial dibujadas a lo largo de
  la superficie crítica, con su máximo y su mínimo.
- H3: Como autor de un informe quiero poner textos, flechas, cotas y ejes sobre el resultado e imprimirlo con un
  cajetín.
- H4: Como usuario de GLE o Spencer quiero ver cómo cambia el factor con λ.
- H5: Como usuario quiero que cada opción de la ventana haga algo.

## Requisitos funcionales (EARS)

**Datos de dovela (prioridad 1)**

- **RF-1** (ubicuo): EL SISTEMA mostrará, para la dovela consultada, además de lo que ya muestra: las fuerzas
  entre dovelas a izquierda y derecha (normal, tangencial, resultante y su ángulo), las fuerzas sísmicas
  horizontal y vertical, m-alpha, las coordenadas de la base y del techo, la resistencia separada en su parte
  friccional y su parte cohesiva, la presión intersticial positiva, la succión, el exceso de presión y la
  presión inicial cuando existan, y los parámetros del material que la resistencia use. Cada dato sale con su
  unidad y su nombre en el idioma de la interfaz; el que no aplica al método o al modelo dice «no aplica» y por
  qué, nunca un cero.
- **RF-2** (evento): CUANDO se consulte una dovela, EL SISTEMA la marcará en el lienzo con sus fuerzas, y
  permitirá ir a la anterior y a la siguiente sin volver a pulsar en el lienzo.
- **RF-3** (ubicuo): EL SISTEMA permitirá elegir qué filas se ven (una casilla por dato, todas o ninguna),
  copiar una fila o la tabla entera, y centrar la vista en la dovela.

**Valores sobre la superficie (prioridad 2)**

- **RF-4** (evento): CUANDO se pida «Valores a lo largo de la superficie», EL SISTEMA podrá dibujar el dato
  elegido **sobre la propia superficie**, además de la gráfica actual: barras o línea, con el máximo y el mínimo
  rotulados o todos los valores, los negativos al mismo lado o al contrario, relleno opcional, y el tamaño del
  mayor en píxeles o en unidades del modelo. El dibujo se quita desde el mismo diálogo.

**Anotaciones e impresión (prioridad 3 y 4)**

- **RF-5** (ubicuo): EL SISTEMA ofrecerá en Interpretar **las mismas** herramientas de anotación del modelador
  (las de `ogr_core.annotations`: línea, flecha, polilínea, polígono, rectángulo, círculo, texto, cotas de
  longitud, de ángulo, X e Y, ejes e imagen), que se guardan con el proyecto en la misma capa y no cambian el
  cálculo, **y además**: (a) una **tabla superpuesta** con el factor crítico de cada método calculado, colocable
  en la vista; (b) un **rótulo del factor** que se ancla a una superficie elegida y se mueve con ella;
  (c) **marcar el nivel de agua** (el símbolo ▽ sobre una línea, como en los planos). Las anotaciones
  propias de una vista de Interpretar (a) y (b) solo se ven allí.
- **RF-6** (evento): CUANDO se imprima desde Interpretar, EL SISTEMA mostrará una vista previa con la escala
  elegida y un **cajetín** con: título del proyecto y análisis (del resumen del proyecto), autor y empresa (del
  resumen), número de figura o de plano (editable al imprimir), método y factor crítico, tipo de búsqueda,
  escala, fecha de impresión, archivo del proyecto y versión del programa; y la misma vista se podrá añadir al
  informe PDF. Un campo vacío no se imprime con un valor de relleno (ver D529).

**Gráficas y exportación (prioridad 5 y 6)**

- **RF-7** (evento): CUANDO el método sea GLE/Morgenstern-Price o Spencer, EL SISTEMA ofrecerá la gráfica del
  factor frente a λ (de momentos y de fuerzas), con el punto de corte señalado.
- **RF-8** (evento): CUANDO se calculen varios métodos, EL SISTEMA ofrecerá una gráfica del factor crítico de cada
  método.
- **RF-9** (ubicuo): EL SISTEMA permitirá elegir en «Exportar datos en bruto» qué superficies (todas, el mínimo
  de cada centro de la rejilla, las visibles) y qué columnas se exportan.

**Ajustes que hacen algo (prioridad 1)**

- **RF-10** (ubicuo): EL SISTEMA hará que *Data Tips* (D528) funcione **como en la interfaz de referencia**, que
  se observó el 2026-12-08 con el puntero quieto sobre cada objeto y la vista con el foco:
  - **Máximo**: sobre un material, su ficha (nombre, tipo de resistencia, peso específico, cohesión, φ, superficie
    de agua, Ru, φb, entrada de aire); sobre un soporte, la suya (tipo, aplicación de la fuerza, orientación,
    separación, capacidades, adherencia, longitud); sobre el rótulo del factor de una superficie, factor, centro,
    radio, tipo de búsqueda, momento resistente y motor, momento de los soportes activos, fuerza máxima de un
    soporte y total, área de la masa, ancho y altura media.
  - **Mínimo**: el nombre del material o del soporte; sobre el rótulo del factor, factor, centro y radio.
  - **Ninguno**: nada.
  El botón DATA TIPS de la barra activa y apaga, y el menú elige el modo. Cada modo con su test (regla 7).

**Menores (prioridad 7)**

- **RF-11**: el combo de método muestra el factor de cada método («Spencer — FS 1,330»).
- **RF-12**: la leyenda se puede colocar en cualquier esquina y con fondo, como pide su diálogo.
- **RF-13**: Ver → Restablecer la vista deja las opciones de visualización como al abrir.

## Requisitos no funcionales

- Ningún número cambia: es interfaz. Los datos nuevos de RF-1 se leen de lo que el motor ya calcula; si alguno
  no se guarda hoy en el resultado (por ejemplo las fuerzas entre dovelas de un método que no las resuelve), se
  dice «no aplica» y no se inventa. Las fuerzas entre dovelas se validan contra un caso publicado dovela a dovela
  (EM 1110-2-1902, apéndice G, ya en la suite; regla 1).
- Todo texto nuevo por `tr()` con su español (regla 2); toda acción en un menú (regla 3); cada opción con su
  test que demuestra que mueve algo (regla 7).
- La guía de interfaz (`spec/constitution/guia-de-interfaz.md`) y su lista de comprobación.
- Disposición clásica: sin panel izquierdo fijo nuevo; lo nuevo va en diálogos no modales y en paneles
  acoplables que se ocultan desde Ventana.

## Fuera de alcance

- Escenarios y sincronizar vistas entre escenarios (OGR no tiene escenarios: otra spec).
- Un generador de informes aparte; mapas de tensión y de presión en soportes.
- Escala de grises y regla.

## Decisiones de la propietaria (2026-12-08)

1. Dos versiones (A y B, arriba).
2. *Data tips*: lo mismo que la interfaz de referencia (RF-10, con lo observado).
3. Anotaciones: las mismas del modelador y las extras que se consideren (RF-5: tabla de métodos, rótulo anclado,
   nivel de agua).
4. Cajetín: los campos más relevantes (RF-6).
