# OGR Slip2D v0.1.561

**D536, segunda parte.** La base de una dovela en tracción resiste con max(0, c + σ′·tanφ) también en Bishop
simplificado y en los dos Janbu. La primera parte (0.1.560) cubrió Corps #1 y #2 y Lowe-Karafiath. Spencer
y GLE van en la siguiente versión.

## 0. Lo que se encontró

- **En Bishop y en Janbu, el término de cada dovela ya es su resistencia.** `[c·b + (W − u·b)·tanφ] / m_α`
  es exactamente c·l + (N − u·l)·tanφ, con la N del equilibrio vertical de la dovela (en Janbu, la misma
  cantidad dividida por cos α, porque n_α = cos α·m_α). La regla es poner a cero un término negativo, pero
  solo con el denominador positivo: con m_α < 0 el signo del cociente no dice nada del de la resistencia, y
  de esa dovela ya se ocupa la comprobación de m_α.
- **Fellenius no necesita nada, y se deja como está.** Desde D198 (0.1.216) lee la resistencia con la
  normal efectiva recortada en cero, c·l + max(0, N′)·tanφ, que nunca es negativa. Se probó a pasarlo a la
  regla de la referencia, max(0, c·l + N′·tanφ) con N′ con su signo, porque el archivo de resultados de la referencia del problema 12 guarda
  fricción negativa en las bases de Fellenius en tracción. Eso rompía las cinco comprobaciones que D198
  escribió a propósito para el recorte («un soporte que levanta la base no la baja de c·l»), así que es
  una decisión distinta de esta ficha y no se toma aquí. Queda anotada: con una base en tracción, el
  Fellenius de OGR da más resistencia que el de la referencia.
- **D496 y D486: con la regla, H′ deja de contradecirse en Bishop.** La hipótesis H′ de D496 es que la
  fuerza pasiva entra entera en el equilibrio de la dovela y dividida por F solo en las ecuaciones del
  factor. Con el rebanado de la referencia, Bishop sobre su círculo da:

  | problema | antes | ahora |
  |---|---|---|
  | 87 | −1,88 % | −0,09 % |
  | 88 | −0,02 % | −0,02 % |
  | 90 | −0,73 % | +0,10 % |
  | 92 | −1,52 % | −0,09 % |
  | 93 | +0,16 % | +0,16 % |
  | 94 | −1,85 % | −0,09 % |

  Las tres contradicciones de Bishop eran las bases de la coronación de esos muros, que con H′ quedan en
  tracción con resistencia negativa. El 90 también mejora. H′ no entra en esta versión: es D496, y falta comprobarla con Spencer
  y GLE una vez que tengan la regla.
- **El testigo de B̄ = 0,25 (`test_drawdown_bbar_v169`).** Daba un factor negativo, −0,034, que 0.1.152
  dejó como «defecto aparte». Era esto mismo: el exceso de presión intersticial deja bases con resistencia
  negativa, y Bishop las sumaba tal cual. Con la regla salen los tres valores en orden: 1,5710, 0,7482 y
  0,4068, todos por debajo de 2,5809, el del embalse lleno.

## 1. El cambio

- `ogr_slip2d/methods/bishop.py`:
  - `_floored_term` pone a cero el término negativo de una dovela en `x0_resisting_pass`, que es el que
    usan Bishop en un círculo, los dos Janbu y el retroanálisis;
  - el camino general de Bishop hace lo mismo con su Q;
  - `X0Pass.floored` guarda las dovelas recortadas;
  - `base_forces_no_interslice_shear(zero_shear=…)` publica para esas dovelas N = W/cos α (equilibrio
    vertical sin cortante en la base) y una resistencia de 0.
- `ogr_slip2d/methods/janbu.py`: lo mismo, con `details["tension_zero_strength"]` y
  `details["tension_floor"]`, igual que en 0.1.560. Interpretar ya marcha esas dovelas sin cortante.

## 2. Medido

Sobre las superficies de la referencia (validación del banco, con el rebanado de OGR):

| problema | método | antes | ahora |
|---|---|---|---|
| 51 | Bishop / Janbu / Fellenius | +0,03 / +0,00 / +0,03 % | igual (ninguna base recortada) |
| 87 | Bishop | −1,27 % | +1,03 % |
| 90 | Bishop | −0,85 % | +0,03 % |
| 92 | Bishop | −0,95 % | +0,90 % |
| 94 | Bishop | −1,20 % | +1,03 % |
| 88, 91, 93 | Bishop | sin cambio | sin cambio |

87, 92 y 94 pasan al otro lado. Lo que les queda es H′ y el rebanado (D496 y D486), como se ve en la tabla
del §0.

## 3. Test

`tests/test_tension_zero_strength_v1561.py`, sobre un talud con la capa de coronación artesiana (ru = 1,3)
encima de un suelo sin agua, y un círculo que la corta en la coronación:

- **La regla recorta tres dovelas, y no todas.**
- **El factor de Bishop es la suma de Bishop (1955) con la regla**, recalculada aquí a partir de las dovelas
  publicadas (±1e-8).
- **Las dovelas recortadas publican resistencia 0 y N = W/cos α.**
- **El interruptor mueve el factor** (regla 7), y los dos Janbu recortan, publican y suben.
- **En un talud seco nada se mueve, bit a bit.**

## 4. Lo que la regla cambia en otros tests

- **La cuña rígida con anclaje activo, ahora en Janbu** (`test_janbu_wedge_v1142` y `test_f2_ops_v1196`).
  Es la dovela de la coronación de 0.1.560: Janbu se aparta un 1,3 % de la forma cerrada a 35°, y las
  identidades se prueban sin la regla, como Corps #2.
- **Dos tests de equivalencia de la memoria de Bishop** (`test_bishop_general_memo_v1390` y
  `test_x0_memo_v1384`) comparan bit a bit con el código de antes, que no tenía la regla. Se comparan sin
  ella, y el código nuevo aplica la regla en una sola función, compartida por la memoria y el cálculo
  directo.
- **La firma del defecto viejo de `test_support_noncircular_v1140`** se mide sin la regla. Al anular la
  carga del soporte, bases de la polilínea quedan en tracción y la regla encogería la firma.
- `test_drawdown_bbar_v169`: B̄ = 0,25 da factor (§0).

## 5. Visto de paso

`test_report_global_minimums_v1447` era el tercer test que 0.1.556 (D497) dejó en rojo: 0,9239 → 0,9240
por el mismo empate en el reparto de dovelas. Se actualiza con el motivo al lado.
