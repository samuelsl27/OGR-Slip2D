# OGR Slip2D v0.1.581

**Surface Altering: con «Solo superficies convexas», el paso B proyecta lo que propone sobre una superficie
convexa en lugar de ver cómo se rechaza (D557).** El docstring que decía que todas las propuestas eran convexas
se corrige. Con un ángulo cóncavo máximo de varios grados (los 2° de los originales del banco), el paso B
propone lo mismo que antes. Esos giros cóncavos los permite el techo, y B los necesita.

## 0. Lo que se encontró

- **De dónde salen los giros cóncavos.** Del paso B, sus dos movimientos:
  - los extremos se mueven alrededor de un par interior fijo (`stretch_about_pivots`);
  - el par se desliza por su propia recta (`slide_pair`).

  Los dos son afines a trozos y se quiebran en el par j, k, y nada acota el giro que dejan ahí. Una superficie
  que viene de un círculo tiene muchas cuerdas cortas, con giros de una fracción de grado, así que basta mover
  un poco un extremo para que el giro en j o en k salga cóncavo.

  Otros pasos:
  - El paso C sí es convexo (su cota dinámica, ec. 2).
  - El paso A también: es una transformación afín de determinante positivo.
  - El paso D (capas débiles) tampoco tiene cota, pero no actúa en 103 ni en 105.

  En `d540_escalones_105.log`, las 27 propuestas que rechazó el techo cóncavo eran todas del paso B.
- **El primer arreglo, proyectar SIEMPRE lo que propone B, se midió y se descartó.** Proyectar con la regla del
  propio documento de Surface Altering (p. 5: si un punto sale de su cota dinámica se recoloca en ella) dejó
  intacto el 103, pero:
  - llevó el 074 de +1,60 % de la referencia (Spencer) a +39,95 %, y su Bishop de +6,41 % a +53 %;
  - llevó el Spencer del 109 de 1,7336 a 1,8049.

  Con un techo de 2°, el paso B necesita esos giros cóncavos: son superficies que el techo admite.
- **Con «Solo convexas» (techo en `CONVEX_NOISE_DEG`), la proyección sí tiene sentido.** Allí el techo
  rechazaba enteras las propuestas de B, y B, el paso que más baja el factor, no hacía nada. Proyectadas, B
  trabaja dentro de la restricción. 105, con «Solo convexas», antes → después (% de la referencia, Bishop /
  Janbu / Spencer / GLE):
  - UMO: +2,81 / +3,60 / +3,60 / +0,66 → +2,47 / +3,06 / +3,71 / +1,29;
  - MMO: +0,57 / +0,66 / +1,77 / −0,01 → +0,44 / +0,56 / +1,97 / −0,17.

  Es un cambio mixto, de unas décimas a cada lado. No devuelve al UMO a donde estaba sin la casilla (+1,31 /
  +1,21 / +2,73 / +0,63).
- **El hueco que queda no es de convexidad, es de alcance de la optimización.** Las superficies críticas de la
  referencia para el 105 son convexas: su mayor giro cóncavo es 0,0000°. Sobre la UMO, OGR da Bishop 0,9735
  (+0,54 %). Su optimización con la casilla se queda en 0,9922, también convexa. Existe una superficie convexa
  más baja y la optimización no llega a ella. Es de la familia de D540, y va a una ficha nueva del banco.
- **Se anota sin cambiarlo (regla 6).** Mafi et al. (2020) dan α = 0,3 para el alcance de los extremos. OGR
  usa 0,5 (`_END_REACH`) desde D259.

## 1. Cambios

- `ogr_slip2d/surface_altering.py`:
  - `convex_projection(pts)`: `curvature_map` sin desplazamiento, de izquierda a derecha y sin tocar las x.
  - `_convex_b(pts, ceiling)`: proyecta solo con el techo al nivel del ruido.
  - El interruptor de módulo `CONVEX_STEP_B`.
  - `_step_b` pasa sus dos movimientos por `_convex_b` con el techo de la corrida.
  - El docstring del módulo ya no dice que todas las propuestas son convexas.
- `ogr_slip2d/optimize.py`: el comentario de `CONVEX_NOISE_DEG` dice qué pasos son convexos.

## 2. Tests

`tests/test_surface_altering_convex_v1581.py` (6 casos, < 1 s): 800 propuestas de B sobre arcos de círculo de
8 a 25 puntos, dentro de las cotas de `_step_b`.

- Sin proyectar, alguna sale cóncava: es la guarda de que el muestreo ve el defecto.
- Proyectadas, ninguna supera `CONVEX_NOISE_DEG`.
- La proyección conserva las x y los extremos, y devuelve igual una superficie convexa.
- Con un techo de 2°, B no se toca.
- Regla 7: el interruptor cambia lo que B entrega.

## 3. Verificación

- Banco, por la puerta del programa (`run_analysis`), con y sin la proyección (`_auditoria/P11d/d557_ab.py` y
  `.out`):
  - el 074, el 103 UMO y el 109 dan los mismos factores, dígito a dígito, con la versión final;
  - el 105 UMO y el MMO, los de arriba.
