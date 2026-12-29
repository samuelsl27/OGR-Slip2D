# Tareas 013 — Tope de profundidad en el apoyo de las hélices

## Núcleo (OGR-Core v0.2.38)

- [x] T1 · RF-1 a RF-5, RF-7 y RF-8: opción, regla, lectura y escritura, documentación y tests. PR 129 de OGR-Core.

## OGR Slip2D (0.1.629)

- [x] T2 · Desplegable «Apoyo de las placas» en la pestaña «Anclaje» de Definir soporte, con su ayuda y su español.
- [x] T3 · RF-6: el aviso, una vez por conjunto de propiedades colocado sin tope.
- [x] T4 · La ayuda de `support_type_set` y `docs/mcp/herramientas.md` nombran la opción y sus dos valores.
- [x] T5 · RF-3, RF-4, RF-5, RF-7 y regla 7 desde el diálogo, los agentes y el motor (`test_helical_plate_bearing_v1629.py`).
- [x] T6 · El modelo publicado pide la fórmula sin tope, con los mismos valores esperados (`test_helical_anchor_v1124.py`).
- [x] T7 · Número, changelog y fijación del núcleo.

## Web

- [x] T8 · Páginas de teoría y de guía, en español e inglés, con la versión publicada (`caf12c4` de OGR-Web).

## Lista de comprobación de la guía de interfaz

**Identidad**
- [x] Nada de la tabla de identidad cambia. Ningún nombre ni marca de un programa comercial.

**Acción**: no aplica, no hay acciones ni menús nuevos; el diálogo es el de siempre, en Propiedades > Definir soporte.

**Diálogo**
- [x] El valor por defecto se lee del modelo (`HelicalAnchor`), no hay literal en el diálogo. Está siempre visible (D-4), y el
      cálculo sin tope lo dice en las notas del análisis.
- [x] El control mueve el número: 73.5309 → 71.8849 kN/m en el modelo publicado, y baja el factor en todos los métodos.
- [x] Cabe en 1366×728 en español y en los dos temas (`test_dialogs_fit_v1315`).
- [x] Sin `exec()` ni `QMessageBox` en los tests; sin pantalla, y con el idioma restaurado.
- [x] Etiqueta y ayuda en el campo. Es un desplegable: sin unidad ni rango. Un valor desconocido se enseña y se conserva.
- [x] Los botones y sus verbos, los de siempre; Cancelar no aplica nada.

**Resultado y lienzo**: no aplica, no cambia la leyenda ni el dibujo. El *data tip* y la tabla de propiedades enseñan la
opción por su nombre, no por su clave.

**Proceso largo**: no aplica.

**Mensaje**
- [x] El aviso dice qué pasa, en qué conjunto y dónde se cambia, una sola vez.

**Suite**
- [x] No toca ninguna pieza con gemela en `ogr_ui`: en `i18n` solo entran textos de este programa.
- [x] Ninguno de los patrones de «Lo que no se hace».
