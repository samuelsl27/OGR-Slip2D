# OGR Slip2D v0.1.574

**El material de la base de una dovela ya no depende de las unidades del modelo (D549).**
`slicer._base_material` pregunta el material primero un poco por encima del punto medio de la base: el
levantamiento de D48r. Desde v0.1.59 era un 0,01 absoluto. Ahora es `_LIFT_IN_GRID` = 100 celdas de
`_model_grid_tol`, 1e-4 de la diagonal del modelo: el mismo tamaño que la sonda de abajo que D447 hizo
relativa en v0.1.462 por esta misma razón. Un modelo y su copia en otras unidades leen el mismo material.

## 0. Lo que se encontró

- **El 68 del banco daba otro factor en pies que en metros sobre la misma superficie.** Al pasar a SI
  los modelos de los originales imperiales, 58 de los 60 factores que se movieron daban lo mismo con el
  motor de hoy sobre el modelo en pies y sobre el modelo en metros. Los otros dos eran los del 68 (USACE
  2003, un modelo de 35 m): Bishop 1,065139 en pies y 1,047997 en metros (−1,6 %), y Janbu corregido
  1,201946 frente a 1,187060. Pesos, agua, longitudes y ángulos salían iguales dovela a dovela. Lo
  único distinto era el material de las bases 2 y 3, que pasan hasta 1,36 cm por debajo del contacto de
  los suelos 2 y 3: 0,01 ft no llega al contacto y lee el suelo de abajo, y 0,01 m lo cruza y lee el de
  arriba.
- **El tamaño se eligió midiendo el banco entero** (250 modelos y 872 superficies; banco,
  `_auditoria/P11c/censo_d549.*`). El control con el 0,01 absoluto da lo mismo que el motor en las 872.

  | Levantamiento | Superficies que mueve | Modelos |
  |---|---|---|
  | 1 celda (1e-6 de la diagonal) | 8 | 68, 103 y 3 de Sarma |
  | 10 celdas | 8 | los mismos |
  | **100 celdas (1e-4)** | **2** | **solo el 68**, que pasa a dar lo mismo en pies y en metros a 1e-14 |

  Con 1 o 10 celdas se mueven además superficies que alguien o una búsqueda pusieron sobre un
  contacto, unos milímetros por debajo, en modelos de 100 a 300 m:
  - la búsqueda por bloques del 3 de Sarma, con sus líneas dibujadas sobre el contacto
    escombrera/roca: +25 a +65 %;
  - la superficie profunda del 103, tangente al firme: +16 %.

  Dentro de 1e-4 de la diagonal, una base se sigue leyendo del lado de arriba del contacto, como un
  dibujo.
- **Las búsquedas repetidas con cada levantamiento lo confirman** (`_auditoria/P11c/ab_busqueda_d549.*`,
  con el parche instalado también en los procesos de la búsqueda):

  | Modelo | 0,01 absoluto | 1 celda | 100 celdas (este motor) | Referencia |
  |---|---|---|---|---|
  | 68 Bishop / Janbu corregido | 1,0480 / 1,1871 | 1,0639 / 1,1935 | 1,0639 / 1,1935 | 1,241 / 1,385 |
  | 103 (1,6) Spencer | 1,3150 | 1,3154 | 1,3152 | 1,315 |
  | 3 de Sarma, Bishop | 1,2298 | 1,8269 | 1,2298 | 1,19 |

  En el 3 de Sarma, Fellenius baja de 1,0855 a 1,0558 con 100 celdas porque la búsqueda encuentra
  otra superficie. Los demás métodos de ese modelo no se mueven.
- **Un test de D48/D64 dependía del 0,01 absoluto.** `test_the_refusal_holds_where_the_probe_is_deeper_than_the_lift`
  usaba el único modelo, de 10 km, donde la sonda de abajo (0,0141) era más honda que el 0,01, y pedía
  rechazar una superficie desde 0,9 tolerancias bajo el suelo. Con el levantamiento relativo, la
  consulta más honda es siempre el levantamiento. Una base que pase hasta 1e-4 de la diagonal por
  debajo del suelo del modelo encuentra el suelo encima y la superficie se acepta, a cualquier escala.
  Es lo que ya pasaba en cualquier modelo de unos 100 m con el 0,01. Por decisión de la propietaria
  (2026-12-16), el test se reescribe: rechazo más allá del levantamiento y aceptación dentro, en un
  modelo de 100 m y en uno de 10 km. Si el levantamiento debe poder rescatar una base bajo el suelo del
  modelo queda abierto en el banco como D552.

## 1. Qué cambia

- **`ogr_slip2d/slicer.py`:**
  - `_LIFT_IN_GRID = 100.0`, con el porqué de su tamaño;
  - `_base_material` levanta `_LIFT_IN_GRID * grid_tol` en sus dos caminos;
  - `_lift_and_below` recibe el levantamiento como parámetro.
- **`tests/test_material_domain_corner_v1151.py`:** el test de §0 pasa a ser dos,
  `test_the_refusal_holds_beyond_the_lift_at_every_scale` y
  `test_within_the_lift_the_floor_is_the_same_at_every_scale`. `_flat_bottom_model` y dos docstrings
  dicen lo que cambió.
- **`tests/test_base_on_contact_v1462.py`:** la llamada directa a `_lift_and_below` pasa el
  levantamiento.

## 2. Pruebas

- **`tests/test_base_lift_scale_v1574.py`** (nuevo, 2 casos, menos de 1 s):
  - el mismo modelo en metros, en pies, a 1/50 y a 1000×, con una superficie 2 cm (a escala 1) bajo un
    contacto: todas las bases bajo el contacto leen la capa de abajo, y Bishop da el mismo factor a
    1e-9, con longitudes y c escaladas y γ y φ iguales (Bishop 1955);
  - el tamaño de la banda: medio levantamiento bajo el contacto lee la capa de arriba, y dos
    levantamientos la de abajo, a cada escala.

  Con el 0,01 absoluto fallan los dos: la copia a 1/50 lee la capa de arriba.
- **Los tres archivos del material de la base** (`base_lift_scale`, `base_on_contact`,
  `material_domain`): 69 casos, Failed 0.
- **Suite entera con `--jobs 4`:** 8084 casos, Failed 0, Skipped 2, sin fugas ni tramos muertos. Corrió
  a la vez que las suites de OGR FEM2D y OGR SupraBlock. La última serie en verde fue hace 58 commits.
- **`tests/_slow.txt` no se reescribe en esta versión.** La corrida avisa `SLOW, NOT IN tests/_slow.txt`
  de `test_surface_altering_respread_v1573.py`: 187 s con la máquina cargada, por los 7 arranques del
  rediseño de D540. `--write-slow-list` dejaría la lista en 7 archivos en vez de 23. La lista actual se
  midió el 2026-11-18 en el portátil, y en este PC 16 de sus archivos bajan de 45 s. Que entren en
  `--fast` lo decide la propietaria.
