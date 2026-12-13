# OGR Slip2D v0.1.562

**D536, tercera parte: Spencer y GLE.** La base de una dovela en tracción resiste con max(0, c + σ′·tanφ),
nunca con una resistencia negativa. Con esta versión la regla está en los nueve métodos de dovelas
verticales. Fellenius no la necesita (0.1.561, §0), y Sarma, que resuelve cuñas, queda fuera de esta ficha.

## 0. Lo que se encontró

- **Dónde va.** En `interslice.solve_branch`, la marcha de las dos ramas (fuerzas y momentos) de Spencer y
  GLE, en cada pasada. Una dovela cuya resistencia c·l + (N − u·l)·tanφ saldría negativa en esa pasada se
  resuelve con N del equilibrio vertical sin cortante del suelo en la base: (W + ΔX − T·sen α)/cos α. El
  refuerzo se queda. Es una comparación por dovela y pasada en el bucle más caliente del paquete; el resto
  solo se ejecuta si se recorta.
- **No es bit a bit fuera de la tracción, y no puede serlo.** La rama itera F y X a la vez, y una pasada
  temprana puede dejar en tracción una base que la solución no deja. En el talud seco del test, el factor
  se mueve un 8e-9 relativo con una tolerancia de 1e-6. Los otros siete métodos sí son bit a bit.
- **A/B sobre todas las superficies de la referencia del manual 02** (`validar_slide2_ogr.py`, ocho
  métodos, con la regla y sin ella):
  - de las 89 filas que se mueven y quedan a menos del 5 %, 26 se acercan a la referencia, 14 se alejan
    (todas menos de un 0,1 %, salvo el 38-3, de +2,22 % a +2,33 %) y 49 se mueven menos de 0,005 puntos;
  - ninguna superficie deja de dar factor, y ninguna empieza a darlo;
  - las que más se acercan son las de los muros de geotextil y la del 51: 090 GLE de −0,26 % a −0,04 %,
    087 Spencer de −0,60 % a −0,47 %, 088 Spencer de −0,69 % a −0,55 %.
- **D496: H′ con la regla, en los siete métodos.** Con el rebanado de la referencia, en los muros 87–94
  todos los métodos quedan a ≤ 0,8 %, y H′ mejora sobre «como está» en todos menos en el 090 Spencer
  (−0,06 → −0,17 %) y el 093 Spencer (−0,57 → +0,47 %). Ya no queda la contradicción de Spencer en 87 y 94
  (−0,24 % y −0,77 %). Queda una: el GLE del 85 pasivo, que con H′ pasa de −0,07 % a +1,39 %. H′ sigue fuera
  del motor, en D496.

## 1. El cambio

- `ogr_slip2d/interslice.py`:
  - en `solve_branch`, el recorte, leído una vez por llamada de `methods.base.ZERO_STRENGTH_IN_TENSION`;
  - `GLESystem.tension_zero_strength(state)`: las dovelas, en orden de dovela, cuya resistencia del
    estado vale exactamente 0 teniendo resistencia el material.
- `ogr_slip2d/methods/spencer.py` (`_base_forces`, que también usa GLE) publica resistencia y cortante
  movilizado 0 en esas dovelas.
- Spencer y GLE, en sus dos salidas, publican `details["tension_zero_strength"]` y
  `details["tension_floor"]`. Interpretar las marcha sin cortante desde 0.1.560, y la nota de la corrida
  las nombra.

## 2. Test

`tests/test_tension_zero_strength_v1562.py`, sobre la coronación artesiana de
`test_tension_zero_strength_v1561`:

- **Spencer y GLE recortan tres dovelas de la coronación**, con resistencia 0, y el factor sube más de un
  1 % con la regla (regla 7).
- **La marcha de Interpretar reproduce la N de la rama de fuerzas** en esas dovelas y cierra (identidad:
  resuelve las dos ecuaciones de cada dovela a partir de las razones publicadas, sin pasar por la rama).
  Con la lista vaciada no la reproduce.
- **En un talud seco**, ninguna dovela recortada, y el factor queda dentro de la tolerancia.

## 3. Lo que la regla cambia en otros tests

- **Trece archivos que fijan la maquinaria de la rama** (contracción, ciclos, rescate,
  cotas del empuje, λ sin cerrar, reintento con la pareja, rama de fuerzas plana, pareja estancada…). Lo
  hacen sobre fixtures elegidos por su patología: planos y cuñas con anclaje cuyas bases entran hondo en
  tracción en las pasadas previas a la solución. La regla cambia esas pasadas y, con ellas, qué patología
  enseña cada fixture (73 casos en rojo). No cambia para qué está la maquinaria. Esos archivos se prueban
  sin la regla (`_no_tension_floor`, que la restaura al salir), como se escribieron.
- **`test_postprocess_v122`, la superficie degenerada.** No tiene horquilla y publica la muestra de reserva.
  Con la regla esa muestra se mueve (λ de 0,10 a 0,15, F de 0,738 a 0,800), y la rama de fuerzas al factor
  promediado que publica la reserva ya no cierra. Una reserva no es una solución; la reconstrucción se
  comprueba sin la regla.
- **`test_optimize_weak_layer_v1528`**: el factor de la búsqueda, fijado a seis cifras, pasa de 1,393515 a
  1,393513.

## 4. Pendiente

- El ajuste del proyecto para apagar la regla (pedido a OGR-Core en
  `referencias/_traspaso_ogr_core_0.2.22/PEDIDO_resistencia_nula_en_traccion.md`).
- Fellenius: si pasa a la regla de la referencia, max(0, c·l + N′·tanφ) con N′ con su signo, en lugar del
  recorte de D198. Es decisión de la propietaria.
- Sarma (cuñas), sin mirar.
- La corrida del banco con 0.1.559–0.1.562.
