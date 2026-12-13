# OGR Slip2D v0.1.568

**Tres defectos que encontró una revisión independiente de 0.1.556–0.1.566.** En los tres, un número
dependía de algo de lo que no puede depender:

1. **Spencer y GLE dependían de qué extremo de un geosintético sin anclaje se dibujó primero.**
2. **La comprobación de tracción de Bishop y Janbu juzgaba una normal que el método no usó.**
3. **La sobrepresión intersticial bajo el borde de una carga podía diferir en el último bit entre
   procesos.**

La revisión no encontró errores de signo ni caminos que pierdan el ajuste de D536
(`zero_strength_in_tension`): `build_method` es la única puerta, cada método pasa el argumento y la
búsqueda lo lleva por `pickle` a los trabajadores.

## 0. Lo que se encontró

### 1. El geosintético sin anclaje y las fronteras sujetas (D480 frente a D492)

D480 (0.1.557) hizo que la fuerza de un geosintético con `anchorage == "none"` no dependa del orden en
que se dibujaron sus extremos: no tiene cabeza, y el sentido lo decide el deslizamiento. D492 (0.1.559)
añadió al criterio de empuje de Spencer y GLE la fuerza de la barra en las fronteras entre el cruce y la
cabeza, y para buscar esas fronteras leía `head` en todos los soportes. Una lámina dibujada desde dentro
tenía la «cabeza» en el terreno estable, no sujetaba ninguna frontera, y la masa podía salir
inadmisible.

Medido con la geometría del 059 (`test_support_held_faces_v1559`) y una lámina sin anclaje en lugar del
anclaje, sobre el círculo de la referencia:
- dibujada de la cara hacia dentro: Spencer 0,57433 y GLE 0,57402, admisibles;
- dibujada al revés: la masa de la cara salía inadmisible y se publicaba la otra masa del círculo,
  Spencer 2,17415 y GLE 2,17443.

Ahora, en una lámina sin anclaje hace de cabeza el extremo que queda del lado de la masa, y las dos
formas de dibujarla dan 0,57433 / 0,57402. Los soportes con cabeza no cambian: un bulón dibujado hacia
el terreno estable sigue sin sujetar nada.

En el banco no se mueve nada. Se midieron dibujados al revés, sobre la superficie de la referencia, los
originales con lámina sin anclaje: 030, 031, 032, 039, 107, 108 y 109. Ninguno cambia en ningún método,
ni con el criterio de D492 encendido ni apagado. Los muros de geotextil 87–94 no llevan `anchorage: none`.

### 2. La comprobación de tracción y las bases con resistencia nula (D536)

Bishop y los dos Janbu no publican normales resueltas (`solved_base_normal`), así que la comprobación
de tracción (`checks.base_effective_stresses`) rehace la normal con el equilibrio vertical de la dovela.
Desde D196 (0.1.216) esa normal es la que publica la columna `base_normal_force`.

En una dovela que el método resolvió con resistencia nula (D536, 0.1.561), el método publica
N = W / cos α. La comprobación seguía rehaciéndola con la resistencia completa. Medido en el talud
artesiano de `test_tension_zero_strength_v1561`, dovelas 27, 28 y 29, con σ′ en kPa:

| Dovela | Comprobación | Columna |
|---|---|---|
| 27 | −17,40 | −20,54 |
| 28 | −11,01 | −13,13 |
| 29 | −3,99 | −4,59 |

Ahora lee `details["tension_zero_strength"]` y en esas dovelas toma c = tan φ = 0, que es la normal del
método. La comprobación y la columna vuelven a dar el mismo número en todas las dovelas de Bishop, Janbu
simplificado y Janbu corregido. Spencer, GLE, Corps, Lowe-Karafiath y el Ordinario publican sus normales
resueltas y ya eran coherentes.

### 3. El orden de la suma en `_excess_over_top` (D538)

La sobrepresión intersticial bajo los bordes de las cargas (B̄ · Δσv, Skempton 1954) se sumaba
recorriendo un `set` de identificadores de carga. El orden de un `set` de cadenas depende de la semilla
de hash, y Python la cambia en cada proceso. Medido con nueve cargas que terminan dentro de una dovela:
la semilla 0 da −0x1.645be4cd326adp+2 y la 1, −0x1.645be4cd326afp+2. Un trabajador del pool y la
corrida en serie podían sumar los mismos términos en otro orden. Ahora se suma en el orden de las cargas
del proyecto.

## 1. Qué cambia

- `ogr_slip2d/support_integration.py`: `_held_boundaries` toma, para un soporte de `sense_from_sliding`,
  el extremo del lado de la masa.
- `ogr_slip2d/checks.py`: `_floored_slices` lee las dovelas sin resistencia; el camino de reserva de
  `base_effective_stresses` las resuelve con c = tan φ = 0.
- `ogr_slip2d/slicer.py`: `_excess_over_top` suma en el orden de `project.distributed_loads`.

## 2. Validación

`tests/test_review_fixes_v1568.py` (6 casos, ~3 s, dos de ellos en procesos hijos). Todo son
identidades:
- la lámina sujeta las mismas fronteras, con la misma fuerza salvo redondeo, se dibuje como se dibuje,
  y Spencer da el mismo factor, la misma admisibilidad y la misma masa;
- un bulón al revés sigue sin sujetar nada;
- la tensión efectiva de la comprobación es `base_normal_force / l − u` en todas las dovelas de los tres
  métodos;
- la sobrepresión es la misma, bit a bit, con las semillas de hash 0 y 1 y en el propio proceso.

Mutantes: devolviendo cada uno de los tres archivos a 0.1.567, fallan sus casos y solo los suyos. La
lámina al revés devuelve 2,174 frente a 0,574, la dovela 27 da −17,40 frente a −20,54 y las semillas
dan dos números distintos.

## 3. Medido y sin cambio (decisión aparte)

- **Corps y Lowe-Karafiath anulan la resistencia de una base aunque el denominador sea negativo.**
  Bishop y GLE solo lo hacen con m_α > 0, porque con m_α < 0 el signo del cociente no dice nada. A/B con
  la condición den > 0 en las 40 filas de Corps y L-K de los originales del 02, sobre la superficie de
  la referencia: ninguna se mueve, ni en un bit. La corrida tal cual pasa por bases con den ≤ 0 en las
  iteraciones de F (051: 54 veces, 059: 132), pero ninguna sigue así en la convergencia.
- **En las fronteras sujetas, el soporte pasivo suma su fuerza entera y no T/F.** Las 76 filas con
  soporte pasivo sobre la superficie de la referencia no se mueven aunque el pasivo no sujete nada, que
  es la cota del efecto. En la búsqueda sí:

  | 085 pasivo, rejilla | Spencer | GLE |
  |---|---|---|
  | Tal cual | 1,40289 | 1,38254 |
  | Sin que el pasivo sujete | 1,98620 | 1,79349 |
  | Referencia | 1,872 | 1,378 |

  El 1,40289 de Spencer es la salida de reserva (el aviso dice que ninguna inclinación iguala los dos
  factores) y está un 25 % por debajo de la referencia. Sobre el círculo de la referencia Spencer da
  1,8932 (+1,1 %). Va aparte, para decidir.
- `best.lower_inadmissible` guarda un `LEMResult` completo, con sus dovelas en memoria, fuera del
  almacén de dovelas. Pesa en rejillas grandes con círculos de dos masas.
