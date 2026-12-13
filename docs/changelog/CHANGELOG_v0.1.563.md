# OGR Slip2D v0.1.563

**D536, cuarta parte: el Ordinario.** Una base en tracción resiste ahora con la recta de Mohr-Coulomb
prolongada en tracción, max(0, c·l + N′·tanφ) con N′ negativa. Es la regla que siguen los otros ocho
métodos desde 0.1.560–0.1.562. Hasta esta versión el Ordinario era el único que recortaba N′ en cero, así
que una base en tracción conservaba toda su cohesión. Esta versión corrige lo que dijo 0.1.561 (§0):
que Fellenius «no necesita nada».

## 0. Lo que se encontró, y por qué se cambia

0.1.561 dejó el recorte de D198 (0.1.216), c·l + max(0, N′ + T_N)·tanφ, porque cambiarlo rompía cinco
comprobaciones que D198 escribió a propósito. La propietaria pidió decidirlo razonando con la
documentación y buscando el error, esté en la referencia o en nuestro cálculo. Las cuatro razones:

- **Ni la teoría ni las dos fuentes del método piden el recorte.**
  - La recta de Coulomb (1776) da c + σ′·tanφ a ambos lados de σ′ = 0, y llega a resistencia nula en
    σ′ = −c/tanφ.
  - El EM 1110-2-1902 (2003, Ec. C-12) y Duncan, Wright & Brandon (2014, Ec. 6.57 y 6.59) escriben el
    Ordinario con N′ = W cos α − u·l·cos²α y la resistencia c′ + N′·tanφ′, sin recorte. Lo que
    desaconsejan es la forma C-13 (u·l en vez de u·l·cos²α), porque produce tensiones efectivas negativas
    irreales. No piden que una N′ negativa se lea como cero.
  - Recortar σ′ en cero deja a una base en tracción toda su cohesión: más resistencia de la que da la
    recta, del lado inseguro.
- **Coherencia.** Los otros ocho métodos leen la envolvente en la tensión recortada y aplican su recta a
  la tensión con signo, con el suelo en cero de D536. El Ordinario era el único distinto.
- **La referencia hace eso mismo.** Su archivo de resultados guarda, en las 21 bases de Fellenius con
  N′ < 0 del manual 02, la resistencia por fricción negativa y la cohesiva entera:
  - 16 bases en el 12 y 5 en el 13 (`tension_scan.py`);
  - fricción de −0,07 a −6,05 kPa;
  - las dos partes a cero donde la suma sale negativa (la base 16 del 12).
- **Lo que D198 arregló sigue arreglado.** T_N entra en la normal efectiva antes de leer la envolvente, y
  el contador la ve. Lo único que dependía del recorte era «un soporte que levanta la base no baja de
  c·l». Con la recta, levantar una base le quita fricción como cualquier otra fuerza normal, hasta cero.

**A/B en el banco** (`SIGNED_EFFECTIVE_NORMAL` encendido y apagado, sin escribir nada en el banco).

- **Todas las superficies de Fellenius de la referencia del 02**, con el modelo convertido y con el del
  banco: se mueven 6 de 136.

  | problema | modelo | recorte | recta |
  |---|---|---|---|
  | 002 | convertido y banco | −0,631 % | −0,746 % |
  | 056 | convertido y banco | −0,659 % | −0,743 % |
  | 012 | banco | +9,928 % | +1,310 % |
  | 013 | banco | +0,898 % | −1,296 % |

  El 12 y el 13 del banco no son el modelo de la referencia: sus presiones salen de la tabla 12.2 (D60) y
  el conversor no traslada su malla de presiones. Ninguna fila de la comparativa es de Fellenius en esos
  dos problemas.
- **Todas las superficies de Fellenius guardadas en el banco** (búsqueda y círculo publicado, manuales
  02–07 y el otro programa): se mueven 3 de 59.
  - 002: −0,099 %;
  - 053 «no reproduce»: −0,434 %;
  - 056: −0,011 %.

  Ninguna fila cambia de estado.

**Visto de paso, y es lo que queda del 002 y del 056: D537.** La única base en tracción del 002 es la 24,
la que linda con la grieta de tracción llena de agua. Tiene u = 0, y está en tracción porque OGR resuelve
el empuje del agua de la grieta sobre su base: N = W·cos α + Hw·sen α. La referencia publica para esa
base N = W·cos α (51,98 kN/m sobre W = 94,86 y α = 56,8°): el empuje de la grieta entra en su momento
motor y no en la normal. Con el empuje fuera de la normal, el 002 da 1,52083, exactamente la referencia
(antes −0,63 %). El 056 queda en −0,36 %. Va en la versión siguiente, con su ficha.

## 1. El cambio

`ogr_slip2d/methods/ordinary.py`:

- interruptor de módulo `SIGNED_EFFECTIVE_NORMAL`;
- `_tension_strength(c, tan_phi, n_eff, length)`, la resistencia por unidad de longitud de una base con
  N′ negativa, con el suelo de `base.ZERO_STRENGTH_IN_TENSION`;
- en los dos caminos (círculo y momento general), una base con N′ + T_N < 0 resiste con ella, y la
  envolvente se sigue leyendo en la tensión recortada, como en los otros métodos;
- las dos salidas publican `details["tension_floor"]` y `details["tension_zero_strength"]`; la nota de la
  corrida y la marcha de Interpretar ya los leen desde 0.1.560.

## 2. Tests

- **Nuevo, `tests/test_tension_zero_strength_v1563.py`**, sobre la coronación artesiana de
  `test_tension_zero_strength_v1561`:
  - en los dos caminos, cada base resiste max(0, c·l + N′·tanφ), y la lista de recortadas es la de suma
    negativa;
  - en el círculo, el factor es la suma cerrada de C-12 con la recta, escrita desde las dovelas
    (rel 1e-10);
  - con el interruptor apagado vuelve el recorte, y el factor sube un 0,2 % (regla 7);
  - sin el suelo, la resistencia puede ser negativa;
  - en seco, nada se mueve, bit a bit.

  Con la regla quitada del código fallan 4 de los 6.
- **`tests/test_ordinary_support_v1216.py` (D198)**:
  - la resistencia esperada pasa a ser la recta con suelo;
  - «un soporte que levanta no baja de c·l» se sustituye por «el que levanta quita fricción, hasta cero, y
    la base resiste menos que c·l»;
  - el control sin soporte acepta que con ru = 1,3 no quede resistencia para dar factor;
  - el resto, igual.
- Los 69 archivos de test que tocan el Ordinario, en verde (1238 casos).
