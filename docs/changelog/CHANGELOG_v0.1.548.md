# OGR Slip2D v0.1.548

**La búsqueda en rejilla prueba los mismos radios que la referencia con más de 10 incrementos (D499).** El abanico de
radios de cada centro se recortaba un 5 % fijo por cada extremo. La referencia recorta un 5 % hasta 10 incrementos y
`0,51/incrementos` desde 11, así que con 25, 30 o 60 incrementos (lo habitual en el banco) OGR no generaba los radios
extremos que la referencia sí prueba, y a veces el crítico era uno de ellos. Ficha D499 de la reevaluación de 2026-12.

## 0. Lo que se encontró

- **La regla de v0.1.88 era exacta, pero solo donde se midió.** Se midió con Radius Increment 1 y 10, y el comentario
  de `RADIUS_INSET` concluía de ese par que el recorte «no depende de cuántos círculos se piden». Los dos valores caen
  en el tramo plano de la regla: `min(0,05; 0,51/rinc)` vale 0,05 para todo rinc ≤ 10,2. Con dos puntos del mismo
  tramo no se podía ver la pendiente del otro.
- **Cómo salió a la luz.** En el problema 85 (activo, Bishop), la referencia daba 1,558 y OGR 1,664 con la misma
  rejilla. OGR, evaluado sobre el círculo crítico de la referencia (R 22,5597), da 1,55801: el método estaba bien.
  El círculo quedaba fuera del abanico de OGR en ese centro (8,6254–22,1160, frente a 8,1817–22,5597 en la
  referencia).
- **Medido, no ajustado.** Primero, 13 valores de incrementos entre 1 y 50 en un centro del 85
  (`_auditoria/prueba_085/rejilla_ogr/radios/`): el recorte es 0,05 hasta 10 y 0,51/rinc desde 11, igual por abajo y
  por arriba a 1e-10. Después, para confirmarlo lejos de ese centro, copias de las dos geometrías de
  `00_2026_08_17_Test_Regla_radios` (Ej_1 de izquierda a derecha, Ej_2 de derecha a izquierda), calculadas en la
  referencia con 11, 25 y 60 incrementos (`RS2_Verification Manuals/_auditoria/prueba_d499/`). Leyendo del `.s01` el
  primer y el último radio de los 102 centros:

  | copia | centros | error con la regla nueva | error con la de v0.1.547 |
  |---|---|---|---|
  | Ej_1, rinc 11 | 9 | 5,0e-14 | 7,1e-02 |
  | Ej_1, rinc 25 | 9 | 5,7e-14 | 5,8e-01 |
  | Ej_1, rinc 60 | 9 | 5,0e-14 | 8,1e-01 |
  | Ej_2, rinc 11 | 25 | 5,7e-14 | 1,7e-01 |
  | Ej_2, rinc 25 | 25 | 5,7e-14 | 1,36 |
  | Ej_2, rinc 60 | 25 | 5,0e-14 | 1,90 |

  En todas las copias los radios de cada centro están igualmente espaciados (dispersión del paso ≤ 1,1e-13): solo
  cambian los extremos.
- **Las dos ventanas no cambian.** El muro de D77 (problema 87, dos ventanas de límites), recalculado en la
  referencia con 25 incrementos, sigue coincidiendo con `_radius_bracket_two_windows` a 8,9e-14 en sus 440 centros.
  Sus márgenes (1,001 y 0,999) no dependen de rinc, como ya decía el caso C de `test_grid_radius_two_windows_v1148`
  con 60 incrementos.
- **Un tropiezo de medida, fuera del programa.** El primer guion de comparación estuvo 5 h de CPU sin dar salida: su
  lector del `.s01` tomaba por cabecera de bloque cualquier línea de tres números, y una con tercer número negativo
  (los `-111` del muro) hacía retroceder el índice sin fin. Con el lector corregido, cada copia se mide en menos de
  un segundo. No afecta al programa, pero se apunta porque cinco horas sin salida se habrían podido leer como un
  cálculo largo.

## 1. Lo que cambia

- `ogr_slip2d/search.py`: `GridSearch._radius_inset()` devuelve `min(RADIUS_INSET, RADIUS_INSET_STEPS / rinc)`
  (0,05 y 0,51), y `_radius_bracket` lo usa en vez de la constante. Se corrigen el comentario de `RADIUS_INSET`, que
  afirmaba lo contrario, y la regla del docstring. La rama de dos ventanas no cambia.
- **Qué números se mueven:** solo los de búsquedas en rejilla de una ventana con más de 10 incrementos de radio. Con
  10 o menos (el valor por defecto, y el de los casos de `validacion/`) la población de círculos es la misma, byte a
  byte.

## 2. Tests

- `tests/test_grid_radius_inset_v1548.py` (nuevo, 4 casos): el primer, el del medio y el último radio de 12 centros
  de las copias (Ej_1 y Ej_2, 11/25/60 incrementos), leídos del `.s01` de la referencia, a 1e-9; la regla vale 0,05
  hasta 10 y 0,51/rinc desde 11; y la regla 7: pasar de 10 a 60 incrementos mueve los extremos del abanico más de
  0,5 m en un centro de Ej_1, sin mover su punto medio (mismos `d_min` y `d_max`).
- `test_grid_radius_rule_v188` y `test_grid_radius_two_windows_v1148` pasan sin cambios: usan 1 y 10 incrementos,
  o dos ventanas.
- Suite entera con `--jobs 4`: **7916 pasan, 1 falla, 2 omitidos**, sin fugas; la última serie en verde fue hace 22
  commits. El fallo no es de esta versión: `test_support_failure_v1161` (`TestNothingMoved`) fija los dígitos del
  modelo del banco del problema 91 sobre su círculo publicado, y ese **modelo** cambió el 2026-12-07 (Lote 5 de la
  reevaluación: los modelos del banco salen ahora del archivo original de la referencia, y en este las tres caras del
  muro están en x = 6,3; 7,5 y 8,7 en vez de las 6,2; 7,4 y 8,6 leídas de la figura). El motor de esta versión, sobre
  el modelo archivado de la 0.1.546, da los dígitos antiguos bit a bit, y la rejilla no interviene (es un círculo
  dado). Se actualizan los dos valores con su porqué en el propio test (Bishop 0,98169 → 0,98094, Spencer 0,96249 →
  0,96169), y ese archivo vuelve a pasar entero (16 de 16). La suite entera no se ha vuelto a correr solo por ese
  cambio de dos constantes.

## 3. Lo que queda

- Recorrer en el banco del 02 las filas de rejilla de los 91 modelos con más de 10 incrementos y volver a medir con
  ellas D496 (descartes), los bordes de D69 y el problema 85 (D498). Vive fuera del repositorio, en
  `referencias/Ejemplos/RS2_Verification Manuals/PROGRESO_REEVALUACION_2026-12.md`.
