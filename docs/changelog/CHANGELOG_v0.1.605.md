# OGR Slip2D v0.1.605

**Las tablas ordenan sus números por valor, y la tabla de propiedades ya no mezcla materiales** (ficha D522).

## 0. Lo que se encontró

- **D522.** En la *Tabla de resultados* de Interpretar, #, FS, Área y Dovelas se ordenaban como texto: 0, 1, 10, 100…
  El número estaba en `Qt.UserRole`, donde la comparación de Qt no mira.
- **Un fallo peor, al revisar las demás tablas.** La *Tabla de propiedades* (materiales, soportes e hidráulicas) tenía
  la ordenación encendida **mientras se rellenaba**: al escribir el nombre, la fila se movía, y el resto de sus celdas
  caían en la que ocupaba su sitio. Con cuatro materiales, dos filas salían vacías y «Alluvium», de 9,5 kN/m³, enseñaba
  18. v0.1.201 había corregido lo mismo en la tabla de resultados, y nadie miró esta.
- El modelo, el cálculo y *Copiar al portapapeles* estaban bien: solo mentía la tabla en pantalla. Los tests contaban
  las filas, no lo que decían.

## 1. Qué cambia

- `ogr_gui/widgets/number_item.py` (nuevo): una celda que enseña su texto y se ordena por su número. Lo que no es un
  número va al final. La usan las dos tablas; los decimales no cambian.
- La tabla de resultados se abre ordenada por #, del primero al último. La de propiedades, en el orden del modelo.
- La ordenación se enciende después de rellenar.

El panel de Resultados no es ordenable, así que no le afecta.

## 2. Pruebas

`tests/test_tables_sort_by_number_v1605.py`: las cuatro columnas en los dos sentidos; cada fila de la tabla de
propiedades, con los datos de su material, al abrir y tras ordenar por cada columna; celdas vacías y NaN.
