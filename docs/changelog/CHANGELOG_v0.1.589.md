# OGR Slip2D v0.1.589

**El procedimiento de desembalse rápido del Cuerpo de Ingenieros (1970) es el que describe su fuente.** La
resistencia de la etapa 2 sale de la envolvente compuesta, el mínimo de R y S, leída en la tensión de
consolidación de la etapa 1, y no hay tercera etapa (D544, causa H1). Deshace una decisión de la 0.1.69.

## 0. Lo que se encontró

- **Lo que dice la fuente.** EM 1110-2-1902 (2003), apéndice G:
  - G-2: «two complete sets of stability calculations».
  - G-2b(2): las resistencias de la etapa 2 se leen en la envolvente compuesta, el límite inferior de R y S,
    con «the effective normal stress calculated for the first stage».
  - El ejemplo resuelto, G-5(2)(c)-(d) y la figura G-8, compara cada σ'fc con el cruce de las dos envolventes,
    σi = 4,13 ksf: por debajo usa c' y φ'; por encima, cR y φR.
- **Lo que hacía OGR desde la 0.1.69.** Leía R sola en σ'fc y la recortaba con la resistencia drenada de
  después del desembalse, que es la tercera etapa de Duncan, Wright y Wong (G-3d) y no forma parte de este
  procedimiento.
  - El motivo, escrito en el docstring de `composite_strength`, fue que Bishop reprodujera el 1,35 del
    apéndice en su círculo.
  - Ese 1,35 es del **Modified Swedish con fuerzas totales a 19,4°** (G-8, ejemplo 1), y el propio G-8 explica
    por qué Bishop no tiene que darlo: el procedimiento de 1970 «under-estimates undrained shear strength», y
    el Modified Swedish con fuerzas totales inclinadas «overestimates factor of safety as compared with ...
    Simplified Bishop or the Spencer Method». En este terraplén los dos efectos casi se compensan.
  - Se calibró el procedimiento con un valor publicado de otro método, que es justo lo que la regla 6 quiere
    evitar.
- **Medido dovela a dovela contra la referencia** (`_auditoria/P11d/d544_compuesta.py` del banco). Con la regla
  de la fuente, la resistencia de cada base es la de la referencia: en la dovela del pie del 095, 80,7 kPa
  frente a 79,5, donde el tope dejaba 1,1. En el 098_1, las dos primeras dovelas de la referencia (17,1 y
  23,8) son exactamente S(σ'fc). Sobre los círculos de la referencia:

  | Caso | Antes | Ahora |
  |---|---|---|
  | 095 (Corps #1 a 19,4°) | +7,22 % | −0,31 % |
  | 099_1 (Corps #1) | +1,84 % | +0,13 % |
  | 097_1 (Bishop) | +1,52 % | +1,13 % |
  | 098_1 (Bishop) | +0,56 % | +0,93 % |

- **En el círculo dado del apéndice G** (50 dovelas, `d544_apendice_g.py`):
  - Corps #1 a 19,4° con fuerzas totales: 1,3347 frente al 1,35 publicado (−1,1 %);
  - Bishop, Spencer y GLE: 1,219, 1,229 y 1,223, por debajo, como dice G-8.
- **La discrepancia 103/110 ft del enunciado se resuelve.** Hasta ahora los dos niveles daban lo mismo porque a
  Bishop se le pedían los dos valores publicados. Con cada valor asociado a su método, el Corps solo se
  reproduce a 103 ft: 1,3358 frente a 1,3004 a 110 ft. Es lo que dice el propio apéndice (G-4: «from a maximum
  pool level of 103 feet»).

## 1. Qué cambia

- `ogr_slip2d/rapid_drawdown.py`, interruptor de módulo `CORPS_1970_COMPOSITE`, con su fuente y la medida:
  - el Cuerpo toma min(R, S) en σ'fc;
  - el tope drenado queda solo para Duncan, Wright y Wong.

  Se corrigen el docstring del módulo y el de `rapid_drawdown_fos`.
- El docstring de `composite_strength`, en OGR-Core, queda desfasado: cuenta la historia de la 0.1.69. Hay un
  pedido de documentación en `referencias/_traspaso_ogr_core_docstring_composite/`. La función no cambia: se
  llama con la tensión que elige quien la llama.

## 2. Pruebas

Nuevo, `tests/test_corps_composite_v1589.py` (3):

- el cruce de la figura G-8, 4,13 ksf;
- **la identidad:** cada dovela no drenada recibe min(R, S) en su σ'fc, se usan las dos ramas y no sigue ninguna
  pasada de tope;
- **regla 7:** apagado, Bishop da 1,3315 (lo de la 0.1.588); encendido, 1,22.

Reescritos, con cada valor publicado pedido al método con el que se publicó (regla 6: antes se le pedía a
Bishop el valor de otro método):

- `test_drawdown_usace_v169`:
  - el 1,35 se pide a Corps #1 a 19,4° con fuerzas totales, al 1,5 %;
  - nuevo test: Bishop con el procedimiento de 1970 queda por debajo de 1,35 (G-8);
  - la razón 1,35/1,44 se toma de los dos métodos publicados;
  - el test de la cota del embalse pasa a demostrar que 103 ft es la del apéndice.
- `test_drawdown_methods_v1108`:
  - el 1,35 con Corps #1 a 19,4°;
  - los cuatro métodos rigurosos, por debajo de 1,35 y a menos del 2 % entre sí;
  - la razón Cuerpo/DWW, igual entre los métodos al 3 % (Lowe-Karafiath, que tiene inclinaciones propias,
    queda un 2,4 % por debajo de Spencer);
  - el camino de `build_method` se compara con la respuesta del propio procedimiento, no con 1,35.
- `test_drawdown_stage2_materials_v1395`: compara el código con la copia de la 0.1.394, así que apaga también
  `DRAINED_CAP_EFFECTIVE` y `CORPS_1970_COMPOSITE`, que son cambios posteriores y deliberados de los números.

Los archivos de desembalse, Corps, Modified Swedish y afines (323 casos) pasan.
