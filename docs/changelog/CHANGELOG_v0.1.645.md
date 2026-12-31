# v0.1.645 — un embalse que vuelve a subir moja el talud

Fija `ogr-core` v0.2.41 (antes, v0.2.39). Ningún código de este programa cambia.

## Qué se encontró

- En un análisis transitorio por etapas, un nudo de la cara de rezume que recibía otra condición en una etapa posterior no la tomaba:
  se quedaba a su cota, y la etapa salía como convergida. Pasa cuando un embalse baja y vuelve a subir, o cuando un borde pasa a ser
  impermeable. El fallo era del núcleo y lo encontró OGR-Core.
- **Se veía en el factor de seguridad.** Medido con la presa del manual 02, problema 102, vaciada y vuelta a llenar, en el círculo que
  publica el manual (Spencer):

| | Con la v0.2.39 | Con la v0.2.41 |
|---|---|---|
| Mayor diferencia entre la altura de un nudo del embalse y la impuesta | 16,4 m | 0 |
| Factor 2500 h después de empezar a llenar | 1,7539 | 1,7469 |

El de antes estaba mal, y del lado inseguro.

## Qué cambia

- Los resultados de un transitorio como ese. **Un proyecto con un embalse que baja y vuelve a subir hay que calcularlo de nuevo.**
- Nada más. El vaciado del problema 102, con sus doce instantes, da las mismas alturas en los 644 nudos, bit a bit, y los mismos
  factores. Ningún modelo guardado del banco tiene etapas.

## Queda fuera

- El núcleo admite ahora condiciones que cambian dentro de una etapa siguiendo una tabla. Las pidió OGR FEM2D, y este programa no las
  ofrece. Si algún día lo hace, el agua que carga el talud tendrá que leer el valor de cada instante (`bcs.over(t, t)`).

## Tests

- Los de la corrección están en OGR-Core (`test_transient_released_face_v0241.py`). Aquí no hay ninguno nuevo, porque la regla es suya.
