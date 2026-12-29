# OGR Slip2D v0.1.588

**El tope drenado del desembalse rápido lee la tensión efectiva de después del desembalse** (D544, causa H3).

## 0. Lo que se encontró

D544 se midió dovela a dovela contra los resultados de la referencia con la 0.1.587. Los scripts están en
`_auditoria/P11d/` del banco: `d544_compuesta`, `d544_apendice_g`, `d544_993*` y `d544_tope`. Salieron tres
causas; esta versión corrige la tercera.

- **El tope leía la tensión total.** El EM 1110-2-1902 (2003), apéndice G, G-3d, calcula la resistencia drenada
  de la tercera etapa con σ'd = N/l − u (ecs. G-13 y G-14). La u es la de después del desembalse, con la
  filtración ya restablecida.
  - `rapid_drawdown_fos` pasaba N/l a `composite_strength`, aunque el docstring de esa función dice
    «post-drawdown effective stress».
  - Las dovelas no drenadas de la etapa 2 llevan u = 0, así que su N es total.
  - Donde el nivel bajado queda por encima de la base, la resistencia drenada salía alta y el tope mordía de menos.
- **Medido sobre los círculos de la referencia (Duncan, Wright y Wong):**

  | Caso | Antes | Ahora |
  |---|---|---|
  | 096 (apéndice G, Bishop) | +1,55 % | −0,01 % |
  | 097_3 | −1,17 % | −1,36 % |
  | 098_3 | +0,06 % | +0,06 % (sin cambio) |
  | 099_3 (Corps #2) | +3,12 % | −1,12 % |

  Con H2 (0.1.590), el 099_3 queda en −0,47 %.
- **Las otras dos causas van en sus versiones:**
  - **H1:** el procedimiento del Cuerpo de 1970 no es el que implementaba OGR (0.1.589);
  - **H2:** el ángulo de Corps #2 bajo agua embalsada (0.1.590).

  Hasta la 0.1.589, el procedimiento del Cuerpo también pasa por este tope.

## 1. Qué cambia

`ogr_slip2d/rapid_drawdown.py`: el tope resta a N/l la presión de poro de la dovela al nivel bajado. Lo controla
el interruptor de módulo `DRAINED_CAP_EFFECTIVE`, con su fuente y la medida.

## 2. Pruebas

`tests/test_drawdown_cap_effective_v1588.py` (4):

- **la identidad:** cada resistencia drenada que lee el tope se toma en N/l − u, base a base, con la N de la
  pasada que lee;
- **los ejemplos 2 y 3 del apéndice G** (G-8: 1,44 con Bishop y con Spencer) dentro del 1 %, sobre su círculo:
  1,4299 y 1,4331;
- **regla 7:** apagado, el factor sube (1,4452); con el nivel bajado por debajo de toda base, el interruptor no
  cambia nada.

Corren también los 14 archivos de `drawdown`: 187 casos, todos pasan.
