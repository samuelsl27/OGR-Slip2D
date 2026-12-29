# OGR Slip2D v0.1.583

**Desembalse rápido: en la etapa 2 y en el tope drenado, las dovelas pesan lo que pesaban con el embalse lleno
(D544, primera parte).** Tras un desembalse rápido, el suelo entre los dos niveles sigue saturado. OGR lo pesaba
con su peso específico natural, porque su copia del proyecto para la etapa 2 tiene el nivel freático bajado a la
línea de desembalse.

## 0. Lo que se encontró

- **Medido dovela a dovela con el archivo de resultados de la referencia** (`_auditoria/P11d/d544_dovelas.*`). Los
  pesos de las dovelas de su etapa final son, una a una, los de la etapa 1 de OGR (099_1 y 099_3). Los de la
  etapa 2 de OGR eran un 4,5 y un 4,9 % más ligeros.
- **La fuente lo dice.** USACE EM 1110-2-1902 (2003), apéndice G, paso 3(a) del ejemplo del Cuerpo de Ingenieros
  (p. G-13): «the slice weight is calculated using the total unit weights after drawdown. In this example, the
  soil is assumed to be saturated before and after drawdown. Thus the total unit weights and the weights of the
  slices are the same as for the first stage». Y es la premisa del desembalse rápido: el suelo no tiene tiempo de
  drenar, y tampoco de secarse.
- **Descartado antes, sobre los círculos de la referencia:**
  - las fuerzas entre dovelas totales o efectivas (de −0,3 a −1,1 puntos);
  - la etapa 1 calculada con Bishop o con Spencer (±0,6);
  - la inclinación del Corps #1, que en el 99_1 es la cuerda exacta (15,15°).
- **Con los pesos de la etapa 1 y las resistencias de la referencia dovela a dovela, la recursión de OGR
  cuadra:** 99_1 −0,29 % y 99_3 −0,28 %. Lo que queda está en las resistencias de las etapas 2 y 3, y sigue en
  D544.
- **El 95 trae un ángulo de usuario para el Corps #1** (19,4°, el del apéndice G) que OGR no tiene. Se pide a
  OGR-Core (`referencias/_traspaso_ogr_core_0.2.32/`). Con 19,4° el 95 pasa de +4,48 a +7,22 %: su hueco real
  es mayor, y sigue en D544.

El validador de originales del banco, problemas 95–101, sobre la superficie de la referencia, antes → después:

| Problema | Método | Antes | Después |
|---|---|---|---|
| 099_1 | Corps #1 | +5,25 % | **+1,84 %** |
| 099_3 | Corps #2 | +7,66 % | **+3,12 %** |
| 098_1 / 098_2 / 098_3 | Bishop | +0,85 / +0,86 / +0,36 % | +0,56 / +0,58 / +0,06 % |
| 095, 096, 097, 099_2 (Lowe-Karafiath) | | | sin cambio |
| 100, 101 (B-bar) | | | sin cambio |

B-bar no se toca: es un análisis en un solo paso al nivel bajado, ya cuadra con la referencia y el pedido de la
ficha lo prohíbe.

## 1. Cambios

- `ogr_slip2d/rapid_drawdown.py`:
  - `_weights_at_initial_level(p1, p2, slices)` pesa la columna de cada dovela con los dos freáticos, usando el
    `_column_weight` del rebanador, y suma la diferencia a `weight` y a `soil_weight`;
  - `rapid_drawdown_fos` la aplica a las dovelas de la etapa 2, que reutiliza el tope drenado;
  - el interruptor `STAGE2_SATURATED_WEIGHTS`.
- Las presiones de poro, la carga del agua libre y los cortes obligados siguen siendo los del nivel bajado.

## 2. Tests

`tests/test_drawdown_saturated_weights_v1583.py` (4 casos, en la presa de Pilarcitos con γ = 115 y γsat = 135 pcf):

- **Identidad:** la masa es la misma a los dos niveles, así que la suma de los pesos de la etapa 2 es la de la
  etapa 1. Se cumple con la discretización de dos rebanados distintos (0,018 %), cuando antes faltaba un 14,4 %.
- Un suelo con γsat = γ no cambia nada.
- **Regla 7:** el interruptor mueve el factor de los tres procedimientos.

`tests/test_drawdown_stage2_materials_v1395.py` compara bit a bit el procedimiento con su copia de v0.1.394, que
es un invariante de refactorización. Ahora lo hace con el interruptor apagado, y lo restaura.

## 3. Verificación

- `validation`, `rapid`, `drawdown` y `corps` con `--jobs 4`: 290 de 290. Entre ellos están Pilarcitos y el
  apéndice G, que no se mueven.
- Banco: la tabla de arriba (`_auditoria/P11d/d544_validar_antes.json` y `_despues.json`).
