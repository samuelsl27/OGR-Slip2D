# OGR Slip2D usa las piezas de interfaz de `ogr-gui`

> Del 2027-01-01, sobre la 0.1.653 (`0f89b1fd`) y `ogr-gui` v0.2.12 (`efd161e`). **Aprobada por la
> propietaria el 2027-01-01, con las recomendaciones de P1 a P6. Paso 1 hecho en la 0.1.654, paso 2 en la 0.1.655, paso 3 en la 0.1.656, paso 4 en la 0.1.657 y
> paso 5 en la 0.1.658, los dos últimos con la v0.2.13 de `ogr-gui`; la 0.1.659 fija la v0.2.14.** El encargo lo escribió la sesión de OGR-GUI; lo que aquí se afirma se ha vuelto a medir.

## Qué hace

OGR Slip2D deja de llevar su copia de las piezas de interfaz comunes y usa las del paquete `ogr_ui`, fijado a una
etiqueta como el núcleo. Ningún factor de seguridad ni ningún otro resultado cambia.

## Por qué

- `ogr_ui` nació como copia de estas piezas (0.1.486) y desde entonces cada lado arregla lo suyo. Los defectos del campo
  constante, del motivo cortado y de las tablas que pierden cifras hubo que arreglarlos dos veces.
- Las mejoras hechas allí (bordes que se ven, paletas, mensajes de la entrada X,Y) no llegan a quien usa Slip2D.

## Lo que notará el usuario

Medido con la plataforma de Windows, en español y en los dos temas, comparando la 0.1.653 con un ensayo.

| Dónde | Hoy | Después |
|---|---|---|
| Bordes de botones y campos | tenues | más oscuros en el tema claro y más claros en el oscuro. La pestaña activa lleva una línea arriba, y los botones de texto fuera de una barra, borde |
| Fila elegida de una lista o tabla | casi sin fondo en Windows 11 | fondo azul y una marca a la izquierda |
| *Definir materiales*, material elegido | su nombre va en el color del material | su nombre va en negro o blanco; los no elegidos conservan el color, y la muestra *Color* sigue al lado |
| Palancas apagadas (SNAP, GRID…) | contraste de 4,08 (claro) y 4,04 (oscuro) | 8,02 y 6,80 |
| *Opciones de contorno* | una columna, 467 × 656 | dos columnas, 712 × 678: cinco paletas más, el intervalo por su tamaño y una tabla de colores propia |
| Entrada X,Y | `x, y`, `x y` o `x;y`; lo que no vale se ignora en silencio | `x, y` o `x y`; **`x;y` deja de valer**; lo rechazado dice por qué y se queda seleccionado |
| Entrada X,Y al dibujar | solo puntos absolutos | también `@dx, dy` y `@distancia<ángulo` desde el último vértice |
| Diálogos de archivo | la última carpeta se olvida al cerrar | se recuerda entre sesiones (nuevo; el encargo no lo avisaba) |

Las ventanas principal, *Definir materiales* y *Ajustes del proyecto* miden lo mismo antes y después. La leyenda «Arcoíris (24 bandas)» de
0 a 6, los menús, los atajos y los iconos no cambian: las siete paletas comunes dan el mismo color en 998 valores cada una,
y las 78 claves de iconos son iguales.

**La coma en las tablas no es un cambio visible.** `cell_number` la rechaza en vez de leerla como punto, pero en las cinco
pantallas que lo usan la celda ya no deja escribirla.

## Decisiones que se piden

El OK a esta spec acepta la recomendación de cada fila, salvo que se diga otra cosa.

| # | Pregunta | Recomendación |
|---|---|---|
| P1 | ¿Se adopta entera la apariencia de la tabla de arriba, con la fila elegida? | **Sí.** Cambia el aspecto, no un rasgo de la tabla de identidad |
| P2 | En una corrida de Ky o de Newmark, *0 a 6* sale hoy en gris con su motivo. El diálogo de `ogr_ui` no sabe deshabilitar un botón de rango | **Pedírselo a OGR-GUI y adoptar los contornos cuando esté.** La alternativa es adoptarlos ya sin ese botón en esas corridas, contra «deshabilitar con su porqué, nunca ocultar» |
| P3 | Seis mensajes del núcleo tienen otro español en `ogr_ui` | **Se quedan los seis de Slip2D**: dos nombran su botón «Adoptar esta forma» y cuatro escriben «nombre» en vez de 'nombre'. Las comillas se proponen a OGR-GUI |
| P4 | ¿Se recuerda la última carpeta entre sesiones? | **Sí.** Se guarda con el idioma y el tema, en este equipo |
| P5 | ¿Se activan los puntos relativos y polares al dibujar? | **Sí**, desde el último vértice puesto |
| P6 | Buscador de órdenes (Ctrl+K), columnas que se leen enteras y colocación de la ventana de un proyecto nuevo | **Fuera de esta spec**: son funciones nuevas |

## Qué se adopta y qué se queda

| Pieza | Destino |
|---|---|
| `themes`, `resources/icons`, `button_floor`, `wheel_guard`, `gc_guard`, `qt_catalog` | `ogr_ui`; la copia se borra |
| `i18n` | el mecanismo, `ogr_ui`; `ogr_gui/i18n` conserva el español de Slip2D y lo registra |
| `dialog_size`, `disabled_reasons`, `file_folders`, diálogo de progreso | `ogr_ui`; `clear_layout` se queda en Slip2D |
| `background` | `ogr_ui`; la escritura del archivo de resultados se queda |
| `user_prefs` | `ogr_ui`; quién firma los proyectos nuevos se queda |
| `status_bar`, `number_box`, `snap_engine`, `snap_dialog` | `ogr_ui`; la conversión de contornos a formas de enganche es de Slip2D |
| `DataTipMode` | `ogr_ui.data_tip_mode`. El encargo no lo nombra: el diálogo de enganche devuelve ese tipo, y con dos copias la comparación daría siempre falso |
| `nice_step` | de `ogr_core.numbers`, sin pasar por `snap_engine`, que en `ogr_ui` no lo tiene |
| `contours` y su diálogo | `ogr_ui`, cuando OGR-GUI conteste (P2); los campos y sus valores son de Slip2D |
| `legend`, `xy_chart` | `ogr_ui`, cuando OGR-GUI publique lo que les falta |
| Diálogo de preferencias, `number_item` | **se quedan**: el primero pide el autor y la empresa; el segundo no tiene gemela |

## Criterios de aceptación

### En todas las versiones

- [ ] Ningún archivo de `ogr_slip2d/`, `validacion/` ni `tests/test_reference_validation_*` cambia, salvo el número de versión.
- [ ] Suite entera (`--jobs 4`) en verde, comparada test a test con la anterior: cada test que cambia, falta o sobra, explicado.
- [ ] Ninguna copia adoptada sigue en `ogr_gui`, y un test falla si vuelve.
- [ ] Solo `ogr_gui` importa `ogr_ui`; un test lo comprueba en el código y al importar `ogr_slip2d`, `ogr_api`, `ogr_cli` y `ogr_mcp`.

### Paso 1 — dependencia, idioma, temas, iconos y guardas

- [ ] `pyproject.toml` fija `ogr-gui` v0.2.12, y la suite se niega a correr con otra, como con el núcleo.
- [ ] `ogr_gui.i18n.tr` **es** `ogr_ui.i18n.tr`: cambiar el idioma por cualquiera de los dos lados lo cambia en los dos.
- [ ] `add_translations()` cambia exactamente los seis textos de P3, y un test fija la lista. Ninguna clave con el mismo español está en los dos diccionarios.
- [ ] El idioma y el tema guardados con la 0.1.653 se conservan.
- [ ] *Acerca de* dice también la versión de `ogr-gui`, con su español.
- [ ] El programa congelado pasa `--self-test`, y el aviso de terceros nombra `ogr-gui` y las cinco paletas de otros autores, con sus licencias.

### Paso 2 — diálogos, preferencias, carpetas y tareas

- [ ] *Cancelar* para una búsqueda y una optimización de verdad, y el diálogo de progreso dice «Optimizando la superficie crítica…».
- [ ] Un segundo arranque abre los diálogos de archivo en la última carpeta; si ya no existe, en la del proyecto o en Documentos.
- [ ] El autor y la empresa guardados siguen firmando los proyectos nuevos.

### Paso 3 — barra de estado, enganche y números

- [ ] El enganche da el mismo punto y el mismo tipo que hoy en una batería de posiciones, también tras mover un vértice.
- [ ] Mover el ratón sobre un modelo de 20 000 vértices no cuesta más que hoy. Convirtiendo en cada movimiento cuesta 20 ms en vez de 2; guardando las formas, 1,8.
- [ ] `@5, 0` y `@5<90` ponen el vértice donde deben; `1.5;2.5` dice por qué no vale.
- [ ] Abrir y aceptar cada tabla de números sin tocarla no cambia ninguno (D559).

### Paso 4 — contornos (cuando OGR-GUI conteste)

- [ ] El factor, el Ky, el Newmark y los campos del agua salen con los colores y el rango de hoy, píxel a píxel.
- [ ] Los modos con líneas y *0 a 6* siguen en gris con su motivo donde no valen.
- [ ] El diálogo cabe en 1366 × 728 en español y en los dos temas.

### Paso 5 — leyenda y gráficas (cuando OGR-GUI las publique)

- [ ] La leyenda en cada esquina, con y sin fondo, y la impresa son iguales que hoy, píxel a píxel.

## Validación numérica

No hay cálculo nuevo. La referencia es una identidad: el motor no se toca, así que los casos de validación publicados dan lo mismo. En
las piezas que convierten o escalan, la referencia es la versión anterior solo para detectar cambios; lo que fija si un punto
polar es correcto es la trigonometría.

## Interfaz

Principios: D-2 (una sola apariencia), D-4 (en gris con su porqué), D-7 (entradas que dicen qué falta), D-10 (contraste y tamaño) y D-11
(tolerancias en píxeles). Ningún rasgo de la tabla de identidad cambia. De la «Deuda conocida» se cierran las palancas apagadas; lo
demás se vuelve a medir. Cada paso cierra con la lista de la guía.

## Fuera de alcance

- Cualquier cambio en OGR-GUI: lo que falte se pide por escrito.
- Las funciones de P6.
- Los siete mensajes `seepage_time.*` del núcleo que `ogr_ui` no traduce: Slip2D no los enseña.
- Reescribir changelogs o specs viejas que nombran las piezas en `ogr_gui`.
