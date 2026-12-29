# Auditoría de la ventana Interpretar frente a la interfaz de referencia (2026-12-08, OGR 0.1.549)

Lote 12 de la reevaluación de diciembre de 2026. Se recorrió la ventana de interpretación de la interfaz de
referencia (con licencia de la propietaria) sobre una **copia** de uno de sus modelos de
ejemplo (dos escenarios, con y sin soporte; anclajes, tres materiales, búsqueda no circular; Bishop 1,312,
Spencer 1,33, GLE 1,33), calculada en una carpeta de trabajo; el original no se tocó. Cada función se abrió y
se usó. Del lado de OGR, la ventana `ogr_gui/interpret_window.py` (4932 líneas) y sus diálogos.

Las capturas (83, de once ejemplos: rotura circular y no circular, capa débil, grieta de tracción y sensibilidad,
filtración por elementos finitos, desembalse rápido, probabilístico, anisotropía, anclajes activos y pasivos, muro de
bloques con geomallas) no están en el repositorio: están en el banco de verificación de `referencias/`, fuera del repositorio, carpeta
`_auditoria/P12_interpretar_referencia/capturas/` (con su `INDICE.md`).

Este documento dice **qué** hace cada función y cómo se comporta, para decidir qué añadir; no copia textos ni
nombra el producto, como pide AGENTS.md.

## 1. Disposición

| | Referencia | OGR | Veredicto |
|---|---|---|---|
| Ventana | MDI: una pestaña por escenario × método y por gráfica, abajo | Una ventana por resultado; gráficas en ventanas sueltas | distinto |
| Panel izquierdo | Árbol del documento (grupo, escenarios, icono «calculado») + Opciones de visualización por pestañas (Estabilidad, Agua, General) + Visor de propiedades del material pulsado | Leyenda acoplada a la izquierda; Resumen y Superficies a la derecha; Datos de dovela abajo | distinto |
| Disposición «clásica» sin panel izquierdo | No es opcional en esta versión (Preferencias no lo ofrece) | — | la propietaria la toma como modelo: sin panel izquierdo fijo |
| Selector de método | Combo en la barra con el FS de cada método («Spencer FS: 1.33») | Combo «Método» en la barra | igual (OGR no pone el FS en el combo) |
| Barra de estado | Coordenadas, SNAP/GRID/ORTHO/OSNAP, modo de *data tips* | Coordenadas, SNAP/GRID/ORTHO/OSNAP, DATA TIPS | igual |

## 2. Función por función

Actualizado el 2026-12-29: las filas que cambió la spec 012 dicen en qué versión. El apartado 3 es el de la fecha de la auditoría.

Leyenda: **=** lo tiene igual · **≈** lo tiene de otra forma · **✗** falta · **+** solo OGR.

### Archivo, Editar, Ver

| Función | Referencia | OGR | |
|---|---|---|---|
| Imprimir con vista previa | Árbol de vistas a imprimir, escala, preajustes, cajetín (proyecto, grupo, escenario, fecha, archivo) | Vista previa con escala y cajetín (v0.1.624) | ≈ |
| Exportar imagen / copiar imagen | Sí (Editar ▸ Copiar, formato de imagen) | Sí | = |
| Exportar datos | Exportar | Exportar datos (CSV) | = |
| Zoom | Submenú | Submenú | = |
| *Data tips* | Ficha del material bajo el cursor (tipo de resistencia, γ, c, φ, agua, Ru, φb, entrada de aire); modos | Ninguno / Máximo / Mínimo, sobre materiales, soportes, cargas y el rótulo del factor (v0.1.624, D528) | = |
| Escala de grises | Sí | No | ✗ |
| Opciones de contorno y de leyenda | Formato científico/decimal, decimales (también para rótulos), mostrar, posición, fondo | Decimales, número de intervalos, notación científica | = (posición y fondo desde v0.1.625) |
| Regla, rejilla, *snap*, coordenadas | Sí | Rejilla y *snap* en la barra; sin regla | ≈ |
| Restablecer opciones de vista | Sí | Sí (v0.1.625) | = |
| Añadir vista al informe / gestionar vistas del informe | Sí, y un generador de informes aparte | Añadir la vista al informe PDF, y elegir allí cuáles y con qué pie (v0.1.624) | ≈ (sin generador aparte) |
| Sincronizar vistas | Sí (zoom y opciones entre escenarios) | — (sin escenarios) | n/a |

### Datos

| Función | Referencia | OGR | |
|---|---|---|---|
| Mínimo global / superficies mínimas / todas | Sí; todas coloreadas por FS con leyenda y centros de rotación coloreados | Sí | = |
| Filtrar superficies | Todas · FS < X · las N menores · FS entre a y b · por código de error | Por FS (mín., máx.) · las N menores · por código de error | = |
| FS a lo largo del talud | Corte izquierdo/derecho, todos los datos o el mínimo por intervalo, nº de intervalos; gráfica, hoja de cálculo, copiar | Igual, y además el factor de sobrediseño | = **+** |
| FS con el tiempo | Sí (transitorio) | Sí | = |
| Gráfica λ–FS (GLE/Spencer) | Sí | Sí (v0.1.625) | = |
| Gráfica de escenarios | FS de cada método por escenario | — (sin escenarios) | n/a; equivalente útil: **FS por método** en una gráfica, hecho en v0.1.625 |
| Exportar datos en bruto | Elige superficies (todas por punto de la rejilla, mínimo por punto, sueltas) y columnas (centro, radio, cortes con el talud, FS); copiar o guardar | Elige superficies y columnas (v0.1.625) | = |
| Diagrama de fuerza en soportes | Fuerza a lo largo de cada soporte con valores; opciones; ángulos | Diagrama y análisis de fuerza de soporte | = |
| Mapa de tensión / presión en soportes | Sí (no aplicable al tutorial) | No | ✗ |
| Retroanálisis | Sí | Sí | = |
| Contornos suplementarios | Sí | Sí | = |
| Exportar datos de dovelas (CSV) | — | Sí | **+** |
| Resumen de superficies inválidas | — | Sí | **+** |

### Consulta

| Función | Referencia | OGR | |
|---|---|---|---|
| Añadir / graficar / borrar consulta | Sí | Sí | = |
| Mostrar dovelas | Sí, con fuerzas de soporte movilizadas rotuladas | Sí | = |
| **Datos de dovela** | Ventana flotante no modal, dovela con ◀ ▶, ~45 filas (fuerzas entre dovelas izquierda y derecha —normal, tangencial, resultante, ángulo—, fuerzas sísmicas, M-alpha, coordenadas de base y techo, resistencia por fricción y por cohesión, succión, presión inicial y de exceso, φb, parámetros de Hoek-Brown…); lista filtrable por casillas; copiar fila, copiar todo, zoom a la dovela; la dovela consultada se marca en el lienzo con sus fuerzas | Panel inferior con ~24 filas (geometría, peso, u, carga, N, empuje, σ, σ′, τ_f, F, τ_m, material, γ, c, φ) | = (completos desde v0.1.624) |
| Línea de empujes | Sí | Sí | = |
| **Valores a lo largo de la superficie** | Diagrama dibujado **sobre la propia superficie**: barras o líneas, mínimo y máximo rotulados o todos, positivos y negativos al mismo lado u opuestos, relleno, trama, colores, tamaño del mayor en px o en unidades del modelo, fuente | Gráfica aparte (valor frente a x) | = (diagrama sobre la superficie desde v0.1.624) |
| Consultar superficies inválidas, texto durante la consulta | Sí | Sí | = |
| Diagrama de cuerpo libre de una dovela | En el lienzo, al consultar | Diálogo propio | = |
| Punto de cruce de superficies | — | Sí | **+** |
| Tabla de resultados ordenable | — | Sí (D522: ordena como texto) | **+** |

### Agua subterránea, Estadística

| Función | Referencia | OGR | |
|---|---|---|---|
| Contornos, leyenda, líneas, consulta, exportar valores nodales, datos de usuario, historial de iteraciones, convergencia | Sí | Sí, y superficie freática, vectores de flujo y líneas de corriente | = **+** |
| Histograma, acumulada, dispersión, convergencia, sensibilidad | Sí | Sí, y tornado | = **+** |
| Gráfica en hoja de cálculo, exportar estadísticas | Sí | Exportar | ≈ |
| Superficies del mínimo global, elegirlas, superficie probabilística crítica | Sí | Sí | = |

### Herramientas y ventanas

| Función | Referencia | OGR | |
|---|---|---|---|
| Anotaciones sobre el resultado | Cuadro de texto (y favoritos), texto con formato, tablas superpuestas, línea, flecha, lápiz, polilínea, polígono, rectángulo, círculo, imagen, cotas (ángulo, longitud, razón, X, Y), nivel de agua, ejes, gráfica de la función del material, copiar herramientas del modelador | Las del modelador, tabla de métodos, rótulo del factor y nivel de agua (v0.1.624) | ≈ (faltan texto con formato y gráfica de la función) |
| Ventanas | Nueva ventana, cascada, mosaico, lista | Mostrar/ocultar los paneles | ≈ |
| Gráficas | Pestañas con menú Gráfica (propiedades, cambiar datos) | Ventanas matplotlib con su barra | ≈ |

## 3. Lo que más pesa, por orden

1. **Datos de dovela completos y navegables**: fuerzas entre dovelas, M-alpha, coordenadas, desglose de la
   resistencia y de las presiones; ◀ ▶, filtro de filas, copiar todo, la dovela marcada en el lienzo. Es lo que
   un revisor mira para fiarse de un número, y el banco de verificación lo pide a menudo (comparación dovela a
   dovela).
2. **Valores a lo largo de la superficie, dibujados sobre ella**: tensión normal, resistencia, presión
   intersticial… con mínimo y máximo rotulados.
3. **Anotaciones sobre el resultado**: texto, flecha, línea, polígono, cotas, ejes; es lo que se lleva a una
   figura de informe.
4. **Imprimir desde Interpretar con cajetín**, y añadir la vista al informe PDF.
5. **Gráfica λ–FS** (GLE y Spencer) y **FS por método** en una gráfica.
6. **Exportar datos en bruto eligiendo superficies y columnas.**
7. Menores: ficha del material al pasar el ratón, posición y fondo de la leyenda, escala de grises, restablecer
   la vista, el FS en el combo de método.

**Disposición**: la propietaria toma como modelo la clásica, sin panel izquierdo fijo, pero con todas las
funciones de la nueva. OGR ya va por ese camino (paneles acoplables que se ocultan desde Ventana); lo que falta
son funciones, no paneles.

**No aplicable**: escenarios, sincronizar vistas y su gráfica: OGR no tiene escenarios (sería otra spec).

## 4. Defectos de OGR que salen al compararlo

**Uno nuevo, D528 (regla 7):** en Interpretar, Ver → *Data Tips* (Ninguno / Máximo / Mínimo) y el botón DATA TIPS
de la barra guardan su estado en `_data_tips_mode` y `_data_tips_enabled`, que nada lee
(`interpret_window.py:1131-1132` y `1196-1203`): cambiarlos no cambia nada, desde la v0.1.59. Ficha y prompt en
el banco de la reevaluación. Los de Interpretar ya abiertos siguen: D503 (cuerpo libre sin flechas), D504
(línea de empuje fuera de la masa), D505 (Interpretar no recibe un Calcular nuevo), D522 (la tabla ordena como
texto).
