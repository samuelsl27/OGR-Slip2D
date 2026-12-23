# OGR Slip2D v0.1.592

**Un número escrito en un diálogo es el número que se usa, en cualquier máquina (D511).** Con el sistema en
español, «1.2» en Escalar contorno escalaba el talud por 12, y la barra lo contaba como si fuera lo pedido.

## 0. Lo que se encontró

- `QDoubleSpinBox` lee con la configuración regional de la **máquina**, no con el idioma del programa. En es_ES
  el punto es separador de miles («1.2» → 12); en en_US lo es la coma («1,2» → 12). `ogr_gui` no fijaba ninguna.
- **La regla ya estaba decidida para la suite** (2026-11-28, spec 005 de OGR-GUI): el separador decimal es
  siempre el punto y la coma no entra. El prompt de la ficha, que proponía aceptar las dos, es anterior.
- **Esa regla sola no cierra la ficha.** Si la coma se descarta sin más, «1,2» deja escrito «12»: el mismo
  número de D511, ahora a la vista pero sin explicación. La propietaria decide (2026-12-23) que se **avise**.
- **Las tablas de coordenadas tenían un fallo peor.** Sus celdas son texto que se lee con `float`, y la fila que
  no se lee se salta: un vértice escrito «2,5» **desaparecía** del contorno al aceptar, sin una palabra. Pasaba
  en Editar coordenadas, en los puntos del dibujo en curso y en el diagrama de fuerza de un soporte.

## 1. Qué cambia

- `ogr_gui/widgets/number_box.py` (**gemela en ogr_ui**: `NumberBox`):
  - `NumberBox` muestra y lee solo el punto. Una coma tecleada o pegada no entra y sale un aviso junto a la
    casilla: «El separador decimal es el punto: escribe 1.2, no 1,2.»;
  - `PreciseNumberBox` es la `_PreciseSpinBox` del diálogo de materiales, mudada aquí con la misma regla;
  - `number_columns` da a las columnas de una tabla un editor con la misma regla.
- Los 98 campos numéricos de `ogr_gui` (26 archivos) y las 9 tablas de números que se editan los usan.
- No cambian los `.ogr`, las unidades ni la entrada X,Y de la barra de estado.

## 2. Pruebas

`tests/test_number_box_v1592.py`: la casilla y la tabla en máquinas es_ES, en_US y de_DE, el diálogo de escalar
de la ficha, y que ningún archivo de `ogr_gui` construye un `QDoubleSpinBox` suelto.

Pendiente en otra sesión: que OGR-GUI añada el aviso a su `NumberBox`.
