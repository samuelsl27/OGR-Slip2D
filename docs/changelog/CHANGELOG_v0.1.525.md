# OGR Slip2D v0.1.525

**D448 cerrada documental.** En el desembalse rápido, una base que corre a lo largo de un contacto sigue
leyendo el material de ENCIMA en las dos etapas y en B-bar. Ahora está escrito como decisión, con las
candidatas medidas y con lo que dicen las fuentes, que es nada sobre este caso. La propietaria eligió
la opción A el 2026-11-28, después de pedir que se revisaran la bibliografía y el banco enteros.
Ningún número cambia.

## 0. Lo que se encontró

- **La ficha se reproduce cifra a cifra con 0.1.524.** Talud de dos capas de
  `TestRapidDrawdownKeepsTheRuleAbove` (Spencer, 40 dovelas, 25 sobre el contacto en y = 10):
  - con «weaker», «Lower» lee 7 de 25 bases en el nivel inicial y 14 de 25 en el desembalsado; con
    «above», 0 en los dos;
  - Corps 2 sube +8,13 % con «weaker» en las dos etapas; Duncan–Wright y Lowe–Karafiath, +4,75 %;
    B-bar, −0,002 %.
- **La cifra de la revisión de 0.1.462, «de +14 a +25 %», no sale.** Quedaba en el comentario de la
  etapa 1 y se corrige. Su guion no se archivó.
- **Las cuatro candidatas**, medidas con un envoltorio de `slice_surface` y de `_contact_strength`, sin
  tocar el motor (F frente a «above»):

  | Regla (etapa 1 / etapa 2) | B-bar | Duncan–Wright = Lowe–Karafiath | Corps 2 | «Lower» (etapa 1 / 2) |
  |---|---|---|---|---|
  | (a) above / above (hoy) | 1,654771 | 1,460725 | 1,120798 | 0 / 0 |
  | (b) weaker en la 1 y el mismo en la 2 | −0,002 % | +1,356 % | +3,124 % | 7 / 7 |
  | (c) el más débil con la resistencia de cada etapa | −1,292 % | −0,032 % | −0,027 % | 7 / 0 |
  | (d) weaker de D447 en las dos | −0,002 % | +4,747 % | +8,127 % | 7 / 14 |

  - En (c), la etapa 2 compara las envolventes de desembalse a la tensión de consolidación de la etapa 1
    (Corps 2: la envolvente R; Duncan–Wright y Lowe–Karafiath: `undrained_strength_dww`), y B-bar compara
    la resistencia drenada con su propia u.
  - **La regla general (d) sube F, y por el lado inseguro.** Compara c′ y φ′ drenados y elige «Lower»,
    que es la más fuerte con la envolvente que la etapa 2 usa de verdad (R 40/14 frente a 5/20).
  - **(c) elige «Upper» en las 25 bases de la etapa 2.** Por eso, en este talud, «above» y (c) casi
    coinciden. Es por el talud, no por la regla.
- **Duncan–Wright y Lowe–Karafiath dan el mismo factor bit a bit porque el tope drenado no actúa:**
  0 pasadas y 0 dovelas cambiadas (F1 3,098228, F2 = F3 1,460725).
- **Bibliografía.** Se extrajo el texto de los 60 PDF de `Documentacion_Guia` y de toda la ayuda de la
  referencia, y ninguna fuente dice qué material toma una base que corre por un contacto entre dos
  materiales que se pueden cortar. Lo que sí dicen:
  - la resistencia es la del suelo del centro de la base (EM 1110-2-1902, ec. C-12 y §F, paso 13);
  - los límites de dovela se ponen donde la superficie **cruza** un contacto (Duncan, Wright & Brandon
    2014, §14.5.2; el libro de formulación de otro programa, 2022, §5.3);
  - en el desembalse, si la dovela drena lo decide el suelo de su base (EM 1110-2-1902, G-2b, G-2c y
    G-11a);
  - «el material inmediatamente encima» aparece solo para un contorno que no se atraviesa: el tramo de una
    superficie compuesta sobre el contorno exterior y, en ese mismo libro, §4.3, la capa impenetrable;
  - ninguna fuente dice si la etapa 2 hereda el material de la etapa 1. Duncan, Wright y Wong (1990) y
    Lowe y Karafiath (1960) no están en local.
- **Banco.** Ningún desembalse del banco tiene una base sobre un contacto, ni datos dovela a dovela de la
  referencia:
  - 095, 096, 097, 100 y 101 tienen un solo material;
  - en el 098, el círculo publicado pasa a 0,17 ft del contacto horizontal, en tangencia; en su búsqueda
    (Bishop, Corps 2), 0 de 3039 rebanados cambian de material con «weaker»;
  - el 099 y el 046 no tienen modelo.

  Tampoco hay, fuera del desembalse, un caso con datos de dovelas: D447 se decidió por el factor del
  03/004 en seco, y sus tres casos son compatibles con «weaker», pero no lo demuestran.

## 1. Qué cambia

- **Docstring de `rapid_drawdown_fos`** (`ogr_slip2d/rapid_drawdown.py`): un párrafo `v0.1.525 (D448)`
  con la regla («above», como decisión), por qué la de D447 no vale aquí, lo que dicen las fuentes, el
  censo del banco y la tabla de las candidatas.
- **Comentario de la etapa 1:** remite al docstring y corrige la cifra «14 to 25 %».

## 2. Tests

No hay test nuevo: es un cierre documental y ningún número cambia. `TestRapidDrawdownKeepsTheRuleAbove`
se queda como está. El veredicto en vivo lo da `d448()` del `verificar_cierres.py` de la raíz del banco.
