# OGR Slip2D v0.1.590

**Corps of Engineers #2 bajo agua embalsada: la cara superior de la dovela es la superficie libre del agua**
(D544, causa H2). Es un convenio: lo decidió la propietaria el 2026-12-19.

## 0. Lo que se encontró

- **El método.** Corps #2 inclina las fuerzas entre dovelas con «la superficie del terreno sobre la dovela».
- **Lo que pasa bajo un embalse.** Las fuerzas entre dovelas de esta familia son totales por defecto, y bajo
  el agua la fuerza total sobre una cara vertical es sobre todo el empuje del agua, que es horizontal.
  - Inclinarla con el terreno sumergido inventa una componente vertical que tiene que soportar la base.
  - Es el mismo mecanismo que el EM 1110-2-1902 (G-8) señala para el Modified Swedish con fuerzas totales
    inclinadas.
- **Lo que hace la referencia.** Toma como cara superior el máximo del terreno y del nivel del agua.
- **Medido en el 099_3 del banco** (Duncan, Wright y Wong con Corps #2; en la etapa 1 el embalse está a 285 ft,
  sobre casi toda la cara de aguas arriba). Scripts `d544_993*.py` y `d544_h2_ab.py`:
  - con la regla, la resistencia de la etapa 2 de cada dovela es la de la referencia al décimo de kPa, frente a
    una σ'fc errática de una dovela a otra con el terreno;
  - los dos límites que quedan bajo el nivel bajado salen con 0,00° y 3,20°, frente a 0,00° y 3,21° de la
    referencia (con el terreno, 5,22° y 5,81°);
  - la etapa 1 pasa de F = 3,61 a 2,44 (Spencer da 2,66);
  - el factor pasa de −1,12 % (con la 0.1.588) a −0,47 %.
- **A/B en los otros seis casos del banco con mínimo de Corps #2** (027-1 a 027-4, 033 y 051): cambian como
  mucho 1e-5.
- **Sin fuente científica.** Ninguna fuente dice la regla en un sentido ni en otro. Krahn (2004) y Duncan, Wright
  y Brandon (2014, fig. 6.14c) hablan del terreno de un talud seco.
- **La identidad que la sostiene.** Con el talud entero bajo el agua, todos los límites quedan horizontales, y un
  método de equilibrio de fuerzas con fuerzas laterales horizontales es el Janbu simplificado:
  - los dos coinciden (2,35889 frente a 2,35891);
  - con el terreno, el método en totales no encontraba la raíz en ese talud: devolvía 5,0, el techo de su rejilla.
- **De paso, el testigo de D202.** El círculo testigo de D202 (`test_drawdown_stage1_v1212`), en el que Corps #1
  y #2 no acotaban la etapa 1, ahora lo acota Corps #2 (F1 = 1,79). Corps #1 sigue siendo el testigo.

## 1. Qué cambia

`ogr_slip2d/methods/modified_swedish.py`:

- interruptor de módulo `CORPS2_PONDED_TOP`, con la medida;
- `_top_angle` calcula el ángulo de la cara superior con el agua encima;
- la familia guarda el proyecto de la superficie que resuelve (`_solving_project`), igual que guarda su sentido
  desde la 0.1.584.

Un talud seco no cambia ni un bit.

## 2. Pruebas

`tests/test_corps2_ponded_top_v1590.py` (4):

- **la identidad con Janbu simplificado** bajo el agua, y que con el terreno no se acotaba;
- un talud seco no se mueve ni un bit;
- **regla 7:** con el talud medio sumergido el factor se mueve, y los límites sumergidos son horizontales.

`test_drawdown_stage1_v1212`: el testigo pasa a ser solo Corps #1, y se comprueba que Corps #2 ya lo acota.

Los archivos de desembalse, Corps, Modified Swedish, inclinación prescrita, agua embalsada y Janbu pasan (575
casos).
