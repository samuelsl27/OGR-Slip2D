# OGR Slip2D v0.1.529

**D264 cerrada (decisión de la propietaria: opción (a)).** El paseo de Monte Carlo de *Optimize Surfaces* mueve
ahora, por defecto, los dos extremos de la superficie, y cada uno se desliza por el terreno según la regla de D244.
Hasta ahora `OptimizeSettings.move_endpoints` valía `False` sin que ninguna fuente lo dijera. El interruptor de
módulo `ENDPOINTS_SLIDE_ON_GROUND` devuelve el motor anterior para la A/B.

El límite cóncavo de 5° no cambia, también por decisión de la propietaria: la A/B dice que con el techo a 0° el
banco empeora.

## 0. Lo que se encontró

- **Las fuentes.**
  - El PDF que la propietaria aportó con el título de Greco (1996) **no es ese artículo**. Es Greco (1988), «Numerical
    methods for locating the critical slip surface in slope stability analysis», *Numerical Methods in
    Geomechanics* (Innsbruck), pp. 1219–1223: compara cinco métodos de programación no lineal, sin Monte Carlo.
    Greco (1996) sigue sin leerse.
  - Lo que sí dicen las del mismo linaje:

    | Fuente | Qué dice de los extremos |
    |---|---|
    | Greco (1988) | «m = 2n−2 are the free variables» (p. 1221), con (x1, y1) y (xn, yn) sobre y = f(x) (fig. 1). Con los extremos fijos serían 2n−4: se deslizan por el terreno. En su fig. 2, la crítica sale del talud por otro punto que la de partida. |
    | Greco (2003), discusión en *Can. Geotech. J.* 40: 221 | Las mismas 2n − 2 variables independientes. |
    | Husein Malkawi, Hassan y Sarma (2001), *J. Geotech. Geoenviron. Eng.* 127(8) | Es la segunda fuente que cita `optimize_surface`. Ec. (7): y_i = g(x_i) para i = 1 y n. Figs. 3–4: la rotación lleva V1 a V1′ por el terreno. |
    | Goshtasbi et al., en persa (un Monte Carlo circular) | Mueve A y B por el terreno. |
    | Guía de búsquedas de la referencia (2016) | Atribuye el optimizador a Greco (1996) y no dice nada de los extremos. |

    Ninguna fija los extremos.
- **El ejemplo 3 de Malkawi et al. (2001) es nuestro problema 15** (Arai y Tagyo 1985). Su tabla 3 da 0,388 para el
  Monte Carlo de Greco (1996). OGR da 0,402431 con los extremos fijos y 0,395909 con los extremos libres; el
  publicado del banco es 0,396.
- **La A/B del banco**, con 0.1.526 y sin escribir en él: `02_…/_auditoria/P5_D264/ab_extremos_d264.py`, el JSON
  con los vértices de cada superficie y `RESUMEN_ab_extremos_0.1.526.md`.
  - **Recuento.** Son 98 filas no circulares, no las 101 de la ficha. Son comparables 92; sin el 109, 91. Quedan
    fuera el 057, porque es compuesta (D164), y el 085 pasivo con Spencer.
  - **Cerca del publicado.**

    | Filas | Extremos fijos | Extremos libres |
    |---|---|---|
    | a ≤ 0,10 % | 6 | 15 |
    | a ≤ 0,25 % | 14 | 29 |
    | a ≤ 0,50 % | 21 | 35 |
    | a ≤ 1,00 % | 41 | 49 |

    La mediana de Δ pasa de +0,487 % a +0,062 %. El 109 pasa de +53,35 % a +0,19 %. Los cuatro números que la ficha
    midió con 0.1.485 salen iguales bit a bit.
  - **No es una mejora fila a fila.** Con los extremos libres el factor baja en 70 filas y **sube en 21**, por
    ejemplo:

    | Fila | Extremos fijos | Extremos libres |
    |---|---|---|
    | 077 caso 2, Spencer | −12,16 % | +3,51 % |
    | 039 arena, GLE | +2,43 % | +3,96 % |
    | 078 1a, Spencer | +2,12 % | +4,21 % |

    Soltar los extremos no empeora el óptimo, pero el paseo es aleatorio: los extremos gastan sorteos y cambian el
    orden de los vértices, así que el paseo es otro y converge en otro sitio.
  - **Siete filas pasan por debajo de −0,5 % solo con los extremos libres.**

    | Fila | Extremos fijos | Extremos libres | Cómo se mueve el pie |
    |---|---|---|---|
    | 078 2b, GLE | +9,21 % | −6,16 % | x 10,97 → 31,42 |
    | 078 2b, Spencer | +9,50 % | −1,28 % | — |
    | 014, Spencer | +1,12 % | −2,11 % | x 16,24 → 17,96 |
    | 074, Spencer | −0,25 % | −1,83 % | — |
    | 075 caso 2, Spencer | +0,34 % | −1,50 % | — |
    | 070 caso 1, GLE | +0,80 % | −0,64 % | — |
    | 052 sup. 4 seca, Ordinario | +0,54 % | −17,19 % | es la V de D111, que no se juzga aquí |

    Varias filas ya estaban por debajo con los extremos fijos: 052, 079 caso 2, 086, 071, 078 1b y 081.
- **El techo cóncavo a 0°**, con los extremos libres (la convexidad estricta de Husein Malkawi et al. 2001 y de Mafi
  et al. 2020): las filas a ≤ 0,5 % pasan de 35 a 29, y la media de |Δ| de 2,317 % a 2,624 %. No acerca el banco. El
  diálogo de la referencia trae dos límites de 5°, uno entre dovelas y otro total, y OGR solo tiene uno: queda
  propuesto como ficha aparte.

## 1. Qué cambia

- **`ogr_slip2d/optimize.py`:**
  - `ENDPOINTS_SLIDE_ON_GROUND = True`, con las fuentes en su comentario;
  - `ends_move(opts)`;
  - `OptimizeSettings.move_endpoints` pasa a `Optional[bool] = None`. None lee el interruptor; True o False es
    decisión del llamante y manda;
  - `from_dict` conserva el None: con `bool(...)`, un «no dicho» se leía como extremos fijos.
- **No es una casilla.** La referencia no la tiene, así que el núcleo no se toca. La ventana, el agente, la línea de
  órdenes y el banco (`OptimizeSettings(seed=SEMILLA)`) sueltan los extremos sin hacer nada.
- **Otros números que se mueven, a propósito:**
  - D260, la junta plana con Path de 50: la optimizada pasa de 1,365531 a 1,344107.
  - D261, la partida plana del talud de ejemplo con el techo a 0: ya no rechaza todos sus intentos, porque un
    extremo libre se desliza y algunos se evalúan. El test de D261 y la sonda del banco fijan los extremos para
    seguir midiendo el caso de la ficha.

## 2. Tests

- **`tests/test_optimize_endpoints_v1529.py`**: 5 tests, unos 12 s. Pasa de los 5 s porque valida contra el
  publicado (regla 1).
  - **El problema 15**, con Janbu simplificado, desde su crítica archivada y con la semilla del banco, queda a ≤ 0,5 %
    de 0,396: da 0,395909.
  - El extremo del pie se desliza por la cara y los dos extremos quedan sobre el terreno.
  - Con el interruptor apagado sale +1,6 %: 0,4024311728387266, el mismo número que 0.1.526.
  - Un valor explícito manda sobre el interruptor, y `from_dict` conserva el None.
- **Mutante:** con el interruptor a False en el código fallan 3 de 5.
- **Cambian a propósito:**
  - `tests/test_focus_optimize_m4_v155.py`: `test_endpoints_are_fixed_by_default` pasa a
    `test_endpoints_stay_when_told_to`, con `move_endpoints=False`.
  - `tests/test_optimize_walk_terminates_v1527.py`: fija los extremos.

## 3. En el banco

- **`d264()`** en el `verificar_cierres.py` del 02, como CERRADO.
  - **Con este árbol:** «los ajustes del banco sueltan los extremos; 015 Janbu simplificado: 0.395909 (−0.023 % de
    0,396)».
  - **Con el de 0.1.526:** NO SE SOSTIENE.
- **`sonda_d261.py`** apaga el interruptor, porque el caso de D261 es el de los extremos fijos.
- **`Documentacion_Guia`:** `INDICE.md` y `Optimizacion_de_superficies/NOTAS.md` registran las cinco fuentes nuevas y
  que el PDF «Greco 1996» es el de 1988. Se renombra solo con el OK de la propietaria.

## 4. Pendiente

- **La re-corrida de las filas no circulares del 02 y la comparativa.** Las archivadas son de 0.1.185 a 0.1.257
  (22 de 34 archivos, de 0.1.185), así que una re-corrida mezcla 270 versiones de motor con este cambio. Lo que
  atribuye D264 fila a fila es la A/B en disco de arriba: misma partida, mismo proceso, solo el interruptor. La
  re-corrida se propone al cerrar la tanda, una vez y con D258.
- La suite entera, al cerrar la tanda P5d.
