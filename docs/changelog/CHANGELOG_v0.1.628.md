# v0.1.628 — El repositorio no nombra ningún programa comercial, y un test lo vigila entero (D535)

Solo texto y nombres de archivo: ningún cálculo cambia.

## Qué se encontró

- **La regla solo se comprobaba donde ya se cumplía.** El guardián de v0.1.160 leía el código de cuatro carpetas. Los nombres
  se siguieron acumulando en lo que no miraba: changelogs, auditorías, specs y dos casos de `validacion/`.
- **Tampoco veía todo lo que miraba.** Tres comentarios del motor nombraban un segundo programa que su patrón no conocía, y
  las extensiones de los archivos de la referencia estaban en seis tests.
- **El recuento fue corto tres veces.** La ficha decía 51 archivos en 0.1.549. Con su mismo patrón eran 81 en 0.1.626. El
  guardián nuevo encuentra 219: ve también el nombre suelto en las tablas, las páginas de la ayuda, un tercer programa y el
  nombre de los propios tests de validación, que citaban muchos archivos.
- **La primera limpieza dejó restos**, y los halló la revisión: el tercer programa, una treintena de páginas de la ayuda
  citadas por su nombre, y un patrón que dejaba volver a escribir los nombres que se acababan de quitar.

## Qué cambia

Decisiones de la propietaria (2026-12-29): se limpia todo, changelogs incluidos, y la historia de git no se reescribe.

- **Cada número conserva su procedencia, con un identificador neutro**: «Ej_1, the general run», «manual 02, problema 091»,
  «el programa de S. G. Wright». Qué hay detrás de cada uno está en una tabla junto al banco, fuera del repositorio.
- Las validaciones se llaman `tests/test_reference_validation_*`, y la de la leyenda, `test_reference_legend_v182.py`.
- `test_support_failure_v1161.py`, que abre el banco, encuentra su problema por el número y no por el nombre de la carpeta.
- **`tests/test_no_vendor_names_v1160.py` lee todos los archivos de texto del repositorio**, también los que aún no están en
  git. Única excepción, escrita con su porqué: XSTABL, que es la cita del algoritmo de Path Search.
- `test_screen_scale_v1627.py` falla también si su proceso termina mal después de haber medido.

## Queda fuera

- **Las frases copiadas de la documentación, la otra mitad de la regla.** Al limpiar se resumieron las que nombraban el
  programa, pero hay más: 270 coincidencias de nueve palabras o más en 142 archivos, una cota superior que incluye títulos y
  listas de métodos. Ningún test las ve. Abierta como D575.
- La historia de git, con sus mensajes de commit, sigue como estaba.
- OGR-Core tiene cinco archivos por limpiar. Su código se cambia en su repositorio: pedido hecho.

## Tests

El árbol sintáctico de los `.py` tocados, sin docstrings, es el mismo salvo los nombres renombrados, el guardián, el test de
pantallas y la ruta del banco. En los `.ogr` solo cambian el nombre y el título. Ningún resultado ni valor de referencia
cambia en un changelog: las cifras que desaparecen eran parte del nombre de un producto o de un archivo. El guardián falla con
un nombre escrito en `docs/`, `spec/`, `validacion/` u `ogr_mcp/`.
