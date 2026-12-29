# OGR Slip2D v0.1.565

**D538: la carga repartida entra en cada dovela integrada sobre su techo, no con la presión de su punto
medio.** Hasta esta versión el rebanador sumaba al peso de una dovela la presión vertical de las cargas en
su abscisa media por su ancho. Una carga que acaba dentro de una dovela iba entera o no iba, según dónde
cayera el punto medio, y el factor saltaba con el número de dovelas.

## 0. Lo que se encontró

- **Cómo salió.** De D492: el problema 9 del banco (sin soporte) quedaba a +1,77 / −1,26 / +1,41 % de la
  referencia en Janbu corregido, Spencer y GLE, sobre su propia superficie y con su mismo rebanado. Las
  N de dovela se separaban en los dos extremos de la masa. Había dos causas.
- **La del banco (conversor, corregida allí).** La referencia lleva «load» al extremo de la izquierda de
  una carga trapecial y «load2» al de la derecha. El 9 guarda la carga de coronación de (80; 40) a
  (70; 40) con 20 → 40, y su archivo de resultados solo cuadra con 20 kPa en x = 70. El conversor la
  ponía al revés.
- **La del motor.** La primera dovela de la superficie de Spencer va de x = 42,22 a 43,92. Tiene 0,78 m
  bajo la franja de 20 kPa que acaba en x = 43, pero su punto medio (43,07) queda fuera, y la dovela no
  recibía nada: 15,7 kN/m. La referencia sí la carga (N = 137,6 frente a 106,5 en esa base).
- **Lo mismo hacía ya el resto del programa.** Las cuñas de Sarma integran esa presión por tramos entre
  los extremos de las cargas desde 0.1.463. La mitad horizontal de estas mismas cargas se integra en el
  solape (`distributed_loads_on`). La mitad vertical de las dovelas verticales era la única que leía el
  punto medio.
- **Con las dos correcciones, el 9 cuadra.**

  | | Janbu corregido | Spencer | GLE |
  |---|---|---|---|
  | antes | +1,77 % | −1,26 % | +1,41 % |
  | solo el conversor | −0,64 % | −2,45 % | −0,50 % |
  | conversor y motor | +0,000 % | −0,054 % | +0,006 % |

- **El factor deja de depender del número de dovelas.** Caso G5 004 del banco, etapa 2, Bishop sobre su círculo:

  | dovelas | 25 | 30 | 50 | 100 | 200 | 800 |
  |---|---|---|---|---|---|---|
  | punto medio | 1,3462 | 1,3401 | 1,3284 | 1,3283 | 1,3324 | 1,3314 |
  | por tramos | 1,3328 | 1,3324 | 1,3320 | 1,3318 | 1,3318 | 1,3318 |

  El punto medio salta ±1 % y converge al valor por tramos. Lo mismo en la etapa 3 y en el G5 002.

- **A/B en todas las superficies guardadas del banco con cargas repartidas:** se mueven 54 de 96.
  - Se acercan: el 9 no circular (de −6,8 / −5,6 / −5,5 % a −4,8 / −3,5 / −3,4 %) y el 37 retroanálisis,
    Bishop sobre el círculo publicado (de −0,80 % a +0,04 %).
  - Se alejan menos de 0,1 punto: 60 Spencer publicado, 93 Bishop y 107.
  - G5 002 Bishop pasa de +0,32 a +0,93 %, y G5 004 etapas 2 y 3 suben algo. Era la suerte del punto
    medio con 50 dovelas: el valor al que converge con 800 es el nuevo.
  - Ninguna fila cambia de estado.

## 1. El cambio

- `ogr_slip2d/slicer.py`:
  - `surface_load_on(project, x_left, x_right)`: por cada carga, la fuerza vertical sobre el techo
    integrada por tramos entre los extremos de las cargas;
  - la presión de cada tramo es la de su punto medio, con la regla del núcleo
    (`ogr_core.loads.overburden._surface_pressures_at`), que es exacta para una presión lineal;
  - interruptor `LOAD_BY_STRETCHES`.
- `Slice.surface_pressure` es ahora la presión media sobre el techo, y `load_parts` lleva lo integrado de
  cada carga, así que la norma de diseño factoriza lo que de verdad lleva la dovela.

## 2. Test

`tests/test_load_by_stretches_v1565.py`, en un talud con una franja uniforme en la coronación y una
trapecial sobre la cara, cuyos extremos caen dentro de dovelas:

- cada dovela lleva, de cada carga, exactamente el trapecio de su presión sobre la parte del techo que
  cubre, escrito a mano desde la definición de la carga. Se comprueba en `load_parts`, en el peso y en
  `surface_pressure`;
- la masa lleva la misma fuerza total con 7, 13, 25 y 31 dovelas;
- con el interruptor apagado no (regla 7);
- una carga que cubre todas las dovelas no se mueve.

Con el cambio quitado del código fallan 2 de los 5.

## 3. El exceso de presión intersticial lee la misma carga

La suite rápida encontró la consecuencia que faltaba (`test_shansep_vsr_v1218`):

- Con B̄ = 1, una carga no drenada debe dejar σ′v donde estaba.
- En la dovela que cruza el borde de la carga, σ′v subía de 220,07 a 220,31. El peso ya llevaba la media
  de la carga sobre el techo, pero el exceso de Skempton (Δu = B̄·Δσv, 1954) seguía leyendo la presión en
  la abscisa media, a través de `ogr_core.hydraulic.excess_pore_pressure.excess_at`.

El arreglo:

- `slicer._excess_over_top` suma B̄·(q_media − q_medio) de las cargas que crean exceso, cada una con su
  factor de diseño.
- Es cero exacto en una dovela sin un extremo de carga dentro, donde la media y el punto medio coinciden.
- La carga lineal ya entraba así en el núcleo: su fuerza entre el ancho de la dovela.
- Que la carga repartida se lea también como media en el núcleo es un pedido para OGR-Core
  (`referencias/_traspaso_ogr_core_0.2.22/`). Cuando llegue, esta corrección se quita.

Otro test fijaba un número medido con el punto medio, `test_load_actions_v1243`: 0,847712 pasa a
0,847949. La identidad que comprueba ese caso se cumple con las dos reglas.

Los 185 archivos de test que tocan cargas, exceso de presión o rebanado, en verde (3193 casos). La suite
rápida entera dio 2 fallos, estos dos.
