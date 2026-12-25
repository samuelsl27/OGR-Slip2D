# v0.1.617 — Aceptar una tabla de números sin tocarla no cambia ninguno (D559)

## Qué se encontró

Los diálogos con tabla enseñan cada número recortado y, al aceptar, leían el
modelo **de ese texto**. La ficha D559 lo midió en la rejilla de presiones de agua:
abrir y aceptar sin editar convertía 1/3 en 0,333333. Parecía inofensivo, y con
coordenadas reales no lo es. Medido en 0.1.616, abriendo y aceptando:

| Diálogo | Se muestra con | Antes | Después de Aceptar |
|---|---|---|---|
| Rejilla de presiones de agua | 6 cifras | (654321.25, 4171234.5) | (654321, **4171230**) |
| Etapas del transitorio | 6 cifras | 2678400.5 s | 2678400 s |
| Editar coordenadas | 4 decimales | 1/3 | 0.3333 |
| Definir soporte, tabla | 3 decimales | 1/3 | 0.333 |
| Definir soporte, parámetros | 4 decimales | 0.33333… | 0.3333 |

En una rejilla en coordenadas UTM, cada punto se desplazaba **4,5 m en vertical**
solo por mirar el diálogo.

Al medir los cuatro diálogos salieron cuatro casos más del mismo defecto:

- los **parámetros** de *Definir soporte*, en los nueve tipos, no solo su tabla;
- la **tolerancia** del transitorio: por debajo de 1e-9 se reescribía como 1e-9;
- la **tabla de vértices del dibujo en curso** (botón derecho mientras se
  dibuja): un punto enganchado a un vértice volvía hasta 5e-5 m fuera de él;
- los puntos de la función entre dovelas de *Ajustes del proyecto*, que se
  escribían con doce cifras.

## Qué cambia

- `number_box.number_cell(valor, texto)` hace una celda que enseña el texto y
  guarda el número entero; `cell_number(celda)` lo devuelve mientras nadie
  escriba en ella. Es, para las tablas, la pareja que `keep_value` y
  `kept_value` son para los campos desde v0.1.593 (D507).
- Lo que escribe el usuario es suyo, **también si es el mismo texto que se
  veía**: quien escribe 0.3333 sobre un 1/3 quiere 0.3333. Es la lección de
  v0.1.597, y por eso no basta con comparar textos.
- La celda **se abre con su número entero**, como en una hoja de cálculo. Sin
  eso, corregir una cifra de una elevación mostrada como «4.17123e+06» seguía
  perdiendo las demás. La tabla en reposo se ve igual que antes.
- *Subir* y *Bajar* de *Editar coordenadas* mueven las celdas, no sus textos.
- La rejilla de presiones aceptada sin cambios **no marca el proyecto como
  modificado**. El tipo declarado (v0.1.587) se conserva comparando los puntos
  exactos, no los mostrados.
- El recorte a rangos de la tabla de soportes (v0.1.122) sigue igual.

**Pieza gemela en ogr_ui**: `number_box` lo es de la de OGR-GUI. Si aquella
tiene tablas de números, necesita lo mismo.

Ningún cálculo cambia; cambia lo que llega a él después de abrir un diálogo.

## Tests

`tests/test_exact_cells_v1617.py`: los números se comparan con `==`, sin
tolerancia, en los cinco sitios con tabla y en los nueve tipos de soporte. Un
caso recorre el orden real de llamadas de la vista (abrir, escribir, Intro).

El diálogo de los datos por vértice de Sarma ya guardaba el valor exacto con su
propio mecanismo y no se ha tocado.
