# OGR Slip2D v0.1.576

**Con Slope Limits declarados, la cara del talud que leen las búsquedas tiene el pie dentro de las
ventanas (D548).** `failure_direction.steepest_face_index` tomaba el tramo de terreno más empinado de
entre los que se solapan con el conjunto de las ventanas (D491). Ahora, además, el pie de la cara (su
extremo bajo) tiene que caer dentro de ese conjunto. La ayuda de la referencia (Path Search) arranca los
caminos en la ventana más cercana al pie del talud: con una sola ventana, en su mitad; con dos, en la que
queda más cerca del pie. Una cara con el pie fuera de todas las ventanas no es el talud que se busca.
Interruptor `FACE_TOE_IN_LIMITS` para el A/B.

## 0. Lo que se encontró

- **En el 042 la búsqueda por caminos leía la cara de la presa que no era.** El original declara dos
  ventanas: 99,7–143,2 en la coronación y 204,3–265 en el pie derecho. La superficie de la referencia entra en
  116,7 y sale en 262,1. La cara izquierda, (0; 0)–(110; 54), se solapa con el conjunto de las ventanas
  por sus 10 m de arriba y es más empinada que la derecha (0,49 frente a 0,40), así que se tomaba esa.
  Medido con una sonda (banco, `_auditoria/P11c/d548_sonda.*`):
  - los caminos arrancaban en la ventana de la coronación como si fuera la del pie;
  - dirigían el giro hacia x = 112,75, otra vez la coronación;
  - de 2127 caminos que salían al terreno, 169 llegaban a la ventana de salida.

  La búsqueda se quedaba en 2,1485 (+14,5 % de 1,87667), con 300 caminos y con 3000.
- **Con la cara derecha** (`_auditoria/P11c/d548_caminos.log`, `modelo_path.ogr`, Spencer):

  | Caminos | Antes | Ahora |
  |---|---|---|
  | 300 (los del modelo del banco) | 2,1485 (+14,5 %) | 1,9093 (+1,74 %) |
  | 1000 | — | 1,8912 (+0,77 %) |
  | 3000 y 5000 | 2,1485 con 3000 | **1,8864 (+0,52 %)** |

  Con 300 caminos, el modelo del banco sigue fuera del ±1 %. La convergencia con más caminos dice que eso
  es de la muestra y no de la cara. El original trae `samples: 0` en su búsqueda por caminos, y el modelo
  convertido no genera ninguno: es del conversor y se anota en D495.
- **Censo del banco entero** (`_auditoria/P11c/d548_censo_cara.*`, 539 modelos con contorno). Una copia de
  la elección de la cara, con un control que coincide con el motor en todos ellos. Con la regla del pie
  la cara cambia en **tres** modelos, todos búsquedas por caminos con dos ventanas:
  - los dos del 042, el adoptado y el original convertido;
  - el 046-stage3.

  El 046-stage3 no da ninguna superficie válida ni antes ni ahora: el conversor deja sus dos arcillas,
  de resistencia de tipo 13, como Mohr-Coulomb con c = 0 y φ = 0, y la validación del banco ya lo
  anotaba. Se suma a D495.
- **Visto de paso, y es D555 (sin corregir, regla 6): OGR no descarta las superficies que deslizan contra
  el sentido declarado.** La referencia las descarta con su código −107, motor negativo: «ocurre si se
  especifica mal el sentido de rotura» (ayuda, resumen de códigos de error). En OGR, cada superficie toma
  su sentido de su propia geometría. Sin Slope Limits, el 042 encontraba 1,7842 en la cara izquierda
  deslizando hacia la izquierda, con el sentido declarado de izquierda a derecha. Exigir que la cara baje
  en el sentido declarado cambiaría la cara de 21 modelos del banco: es otra regla y se mide aparte.

## 1. Qué cambia

- **`ogr_slip2d/failure_direction.py`:** `FACE_TOE_IN_LIMITS = True`, con su porqué. En
  `steepest_face_index`, tras el filtro de D491, se aplica el filtro del pie dentro del conjunto de las
  ventanas, con una banda de 1e-6 del ancho del terreno. Si ningún tramo lo cumple, quedan las caras de
  antes.

## 2. Pruebas

- **`tests/test_face_toe_in_limits_v1576.py`** (nuevo, 4 casos, unos 4 s):
  - con las dos ventanas del 042, la cara es la derecha, y con el interruptor apagado vuelve la izquierda;
  - con una ventana sobre todo el terreno, o sin límites, la cara no cambia;
  - una búsqueda por caminos sobre esa presa arranca en la ventana de la coronación y sale en la del pie;
  - encendido, el factor baja más de un 3 % respecto a apagado (regla 7).

  Sin el filtro fallan el de la cara y el del factor. El de las ventanas es un invariante que ya se
  cumplía.
- **Los 925 tests de cara, caminos, bloques, recocido y talud:** en verde.
- **Suite entera con `--jobs 4`:** 8093 casos, Failed 0, Skipped 2, sin fugas ni tramos muertos. La
  última serie en verde fue hace 60 commits. El aviso `SLOW` nombra
  `test_surface_altering_respread_v1573.py` (191 s) y `test_sarma_sweep_v1487.py` (109 s);
  `tests/_slow.txt` se deja como está, por decisión de la propietaria del 2026-12-16.
