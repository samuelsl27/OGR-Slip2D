# OGR Slip2D v0.1.573

**Surface Altering repone los puntos de control repartidos a lo largo de la superficie al empezar cada
pasada (D540).** Al principio de cada pasada se ofrece un candidato más: la mejor superficie con sus
puntos equiespaciados por longitud de arco, con los mismos extremos y el mismo número de puntos
(`surface_altering.by_arc_length`). Se queda solo si baja el objetivo, por la misma puerta que los demás
candidatos: se cuenta y se guarda en la caché. Interruptor `REDISTRIBUTE_EACH_PASS` para el A/B. Es una
decisión propia, sin fuente: el documento de la técnica no dice cómo mantiene separados los puntos, y
Cheng (2003) sigue sin estar en `referencias/`.

## 0. Lo que se encontró

- **El amontonamiento del 109 viene de la propia superficie de arranque.** La crítica de la búsqueda de
  bloques tiene 4 vértices, y dos de ellos están a 8 cm (x = 18,438 y 18,515). La densificación a 12
  puntos los conserva, y los movimientos proporcionales de los escalones A y B los juntan todavía más.
  Al final, la cuerda mínima es 0,10 m frente a una media de 0,75 m, y el margen dinámico del escalón C
  es cero en la mitad de los puntos. Midiendo escalón a escalón (banco, `_auditoria/P11c/d540_escalones.*`),
  desde la quinta pasada no mejora nada.

  | 109, Bishop (referencia 1,51702) | Sin redistribuir | **Redistribuyendo** |
  |---|---|---|
  | 1000 evaluaciones | 1,5970 (+5,27 %) | 1,5663 (+3,25 %) |
  | 2000 evaluaciones | 1,5864 (+4,58 %) | 1,5307 (+0,90 %) |
  | 4000 (las del proyecto) | 1,5855 (+4,51 %) | **1,5226 (+0,37 %)** |

- **Se compararon cuatro variantes** (`d540_redistribuir.*`): sin cambio, redistribuir solo el
  arranque, redistribuir en cada pasada si mejora, y en cada pasada aceptando una pérdida del 0,1 %. Las
  tres últimas dan lo mismo en el 109 y en el 74. En el 105, redistribuir solo el arranque empeora
  (0,98877 frente a 0,98588). Queda la de cada pasada si mejora: nunca adopta algo peor y cuesta una
  evaluación por pasada.
- **El 74 no es cosa de los puntos: hay una barrera entre la lámina y el mecanismo.** El caso es un
  terraplén de arena (φ = 40°) sobre arcilla sin drenaje. La búsqueda de bloques del modelo pone la
  base de los bloques justo sobre la arcilla (y = 51,8). Sus diez mejores superficies son casi la misma
  (2,182–2,184), y todas acaban en la lámina bajo la cara (1,68). Por el camino recto de esa lámina al
  mecanismo profundo de la referencia (1,09), el factor primero **sube** a 2,17 y luego baja
  (`d540_camino_74.*`). Un método local no cruza esa subida. Queda abierto en D540.
- **Varios arranques ayudarían al 105, pero no se implementan.** Optimizando desde las diez mejores
  superficies de la búsqueda, el 105 llega a 0,98018 (+0,94 %) y el 109 a 1,51216 (−0,32 %)
  (`d540_varios_arranques.*`). Cuesta N veces el presupuesto y cambia lo que significa el ajuste de
  evaluaciones, que es del núcleo. Queda como propuesta en D540.
- **Dos tests de v1260 medían la trayectoria y no la respuesta.** `test_the_surface_checks_bite`, con
  120 evaluaciones (dos pasadas), comparaba el orden de dos factores. Pero ninguna de las dos respuestas
  había llegado aún a 3 m del terreno: estaban a 4,44 m las dos, así que la comprobación de
  profundidad mínima no había actuado, y el orden de los factores dependía solo de la trayectoria. Pasa
  a 1000 evaluaciones y comprueba la profundidad misma: con la comprobación, 3,00–3,02 m; sin ella,
  0,29–1,35 m, con el interruptor apagado y encendido. `test_snap_shallow_surfaces_runs_on_the_answer`
  pasa de 300 a 1000 evaluaciones por la misma razón. En el talud infinito de arena de esos tests, las
  tres variantes llegan a tan φ / tan β = 1,1547 a ±0,1 % con 1000 o más evaluaciones; con 300,
  redistribuir se queda a +1,31 % y sin redistribuir a +0,16 % (`d540_arena.log`).
- **Visto de paso, y es D542 (sin corregir, regla 6).** En los casos de talud infinito sin cohesión
  079 y 081 («inf-s»), Surface Altering puede acabar en una lámina de unos 13 pies de largo y menos de
  0,18 pies de espesor junto al pie, con un factor por debajo de la solución cerrada y de la
  referencia. Las láminas largas, de unos 38 pies, dan el valor de la referencia. Con este cambio el 079
  cae en la corta (−4,06 %) y el 081 sale de ella (−2,77 % → +0,15 %). Sin él, al revés. La
  redistribución no crea el artefacto: decide en cuál de los dos casos aparece (`d540_079.log`).

## 1. Qué cambia

- **`ogr_slip2d/surface_altering.py`:** `REDISTRIBUTE_EACH_PASS = True`, `by_arc_length`, y en `alter`
  un `run.value(by_arc_length(run.best_pts))` antes del escalón A de cada pasada.
- **`tests/test_surface_altering_v1260.py`:** los dos tests de §0, con su porqué en el docstring.

## 2. Pruebas

- **A/B de todas las optimizaciones del banco que usan Surface Altering** (los 86 originales
  convertidos del 02; Bishop o el primer método de la referencia; desde la crítica de la búsqueda del
  proyecto, por la puerta del programa; `_auditoria/P11c/d540_ab_banco.*`). De las 72 comparables:
  - 28 no cambian;
  - 30 se acercan a la referencia y 13 se alejan;
  - las filas fuera de ±1 % pasan de 29 a 27;
  - las que más se mueven: 079 inf-s +0,02 → −4,06 % (D542), 081 inf-s −2,77 → +0,15 %, 094-2
    +1,78 → +3,18 %, 109 malla +1,76 → +0,61 %, 091-2 +3,99 → +3,13 %, 078 +1,40 → +0,60 %.
- **`tests/test_surface_altering_respread_v1573.py`** (nuevo, 5 casos, unos 25 s porque valida contra
  la referencia):
  - el 109, escrito desde el modelo del banco, desde la crítica de su búsqueda de bloques y con los
    ajustes del proyecto, a ±1 % de 1,51702; con el interruptor apagado da +4,51 % y falla;
  - la regla 7 del interruptor;
  - la geometría de la redistribución.
- **Suite entera con `--jobs 4`:** 8080 casos, Failed 0, Skipped 2, sin fugas ni tramos muertos; la última serie en verde, hace 55 commits.
