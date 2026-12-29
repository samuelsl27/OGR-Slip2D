# OGR Slip2D v0.1.533

**D249 cerrada: la σv del modelo Ru es la columna de suelo sobre la base.** El programa fija OGR-Core v0.2.17, que
calcula u = ru·σv con σv el peso de la columna, banda a banda, como pesa la dovela (`_column_weight`). Antes era el γ
del material de la base por toda la profundidad. Bajo otra capa más pesada, eso dejaba el factor del lado inseguro:
en el talud de dos capas, Bishop daba 2,057651 donde la columna da 1,995412 (+3,12 %).

El cambio está en el núcleo, no aquí. Este programa sube la fijación, corrige los 8 tests que el núcleo anunció
(sección 2 de su `CHANGELOG_v0.2.17.md`) y añade el suyo.

## 0. Lo que se encontró

- **En el banco no cambia nada, ahora medido con el núcleo de verdad.** Los 7 modelos Ru del banco (018, 021, 022,
  036, 041, 062 ×2, los únicos con un material Ru en todo el banco) dan sus 15 factores de 0.1.532 a 1e-9, con la
  búsqueda en serie. La medida de la fase A se hizo con un parche en memoria; esta usa la implementación de OGR-Core,
  que además trae las reglas A1 y A2, así que la confirma.
- **La propuesta para los tests de Sarma no se sostenía, y se resolvió de otra manera.**
  - Los cinco tests usan el círculo de D452: γ = 18, γsat = 20 activado, Ru = 0,7 y sin nivel freático. Su σv pasa
    de 20·z a 18·z (la regla A1 del núcleo: γsat solo cuenta bajo el nivel freático).
  - OGR-Core proponía desactivar γsat «en vez de recapturar los valores». Medido contra el núcleo nuevo, desactivar
    γsat da exactamente los números nuevos: con 75 cuñas, 0,818445 en vez de 0,817510. Con 60 cuñas el barrido de
    1,05 ya no encontraba la raíz mayor (0,691725 frente a 0,817059), así que
    `test_where_the_sweep_already_found_it_nothing_moves` dejaba de valer en 60.
  - **La decisión de la propietaria (2026-11-29):** el círculo sin γsat, con el Ru escrito sobre γ = 18,
    `ru = 0.7 * 20.0 / 18.0`. Así u = 0,7·20·z = 14·z y W = 18·z, como antes. Los números de los cinco tests salen
    iguales a 1e-6, con el interruptor encendido y apagado, y el caso de 60 cuñas se conserva.
  - Se aplicó a las cuatro copias del círculo, no solo a las que fallaban: `test_sarma_sweep_v1487`,
    `test_sarma_overflow_v1526`, `test_sarma_near_pair_v1470` y `test_sarma_optimize_angles_v1471` (en este último,
    `_circle(ru, n)` escribe `ru * 20 / 18`). Las dos últimas pasaban con el núcleo nuevo porque comprueban
    relaciones y no un número, pero sus docstrings citaban raíces (0,8045, 0,7635, 0,51808) que se habrían movido sin
    que nadie lo viera.
  - `d457()` del banco construye ese mismo círculo y fija 40/50/60. Recibe el mismo cambio y da CUBIERTO POR TEST con
    0.1.532 y con 0.1.533.
- **La tabla `INTERRUPTORES` del banco se quedó parada en 0.1.359.** Este cambio le añade `RU_SIGMA_V_FROM_COLUMN`
  (0, 1, 533). Los interruptores que nacieron entre 0.1.360 y 0.1.532 (por ejemplo `ENDPOINTS_SLIDE_ON_GROUND`, de
  D264) no están. Queda dicho, sin ficha.

## 1. El cambio

- **La fijación:**
  - `pyproject.toml` pasa a `ogr-core @ …@v0.2.17`, con su línea en el comentario de la fijación;
  - el `.venv` se reinstaló con `--no-deps --force-reinstall` desde la etiqueta;
  - `AGENTS.md` nombra la v0.2.17 en sus dos sitios.
- **Los 8 tests del núcleo:**
  - `test_base_on_contact_v1462.py`, `TestTheCandidateReadsItsOwnMaterial`. La base está en el contacto y toma el
    material de abajo (γ = 21), pero los 20 m de columna que tiene encima son de la capa de arriba (γ = 15).
    - `test_its_ru` espera ahora 0,5·15·20 = 150, antes 0,5·21·20 = 210.
    - `test_the_water_of_a_generalized_child` espera 0,3·15·20 = 90, antes 126. Sigue siendo el Ru del hijo (D230),
      y el docstring dice ya de quién es el peso.
  - `test_material_sat_uw_v160.py`, `TestRuUsesTheSameSwitch`. γsat cuenta con un nivel freático en el terreno
    (0,4·22·10), y sin ninguno cuenta el γ natural (0,4·18·10). Con la casilla desmarcada, γ natural con nivel
    freático y sin él. Comprueba los dos lados de la regla.
  - Los cinco de Sarma, con el círculo de la sección 0.
- **Versión** en los siete sitios.

## 2. Tests

- `tests/test_ru_column_sigma_v_v1533.py` (3 tests, menos de 1 s), sobre el talud de dos capas de la ficha, con la
  capa de arriba más pesada (γ = 24):
  - cada base del material Ru lee u = 0,3·(γ₁h₁ + 20·h₂), con la columna escrita a mano desde su propia coronación y
    su base, a 1e-9 (regla 1);
  - Bishop da lo mismo que con esa u escrita a mano puesta en las dovelas (con `slicer._base_pore_pressure`
    parcheada), así que la columna llega al método sin que nada la recalcule por el camino;
  - con el interruptor apagado, la base vuelve a 0,3·20·profundidad y Bishop sube más de un 1 % (regla 7).
  - Con ogr-core 0.2.16 fallan los 3: la u (47,25 frente a 47,81 en la base 7), Bishop (2,057651 frente a 1,995412) y
    el interruptor, que no existe.
- La selección `base_on_contact material_sat_uw sarma` pasa entera (307 tests) contra el núcleo sin etiquetar
  (`664be81`, cuyo `ogr_core` es el de la etiqueta), con `--dev-core`.
- **Suite entera con `--jobs 4`**, con la etiqueta v0.2.17 instalada (`shared: ogr_core 0.2.17`): 7808 casos,
  0 fallos, 2 saltados, sin fugas ni tramos muertos. La última serie en verde fue hace 86 commits (`7aff40b`), así
  que aún no toca.

## 3. Banco

- `d249()` está en `_tools/verificar_cierres.py` de la raíz. Mide en vivo:
  - el talud de `02_…/_auditoria/P4_0247/mide_ru_columna.py`: con γ arriba 16 y 24, las 27 bases a 2,2e-16 de la
    columna;
  - los 7 modelos Ru frente al lado A de `_auditoria/P4_D249/ab_d249_0.1.532.json`: 7 de 7 a 1e-9;
  - que el interruptor existe y está encendido, y que el test existe.
- Con 0.1.533 da **CUBIERTO POR TEST**. Con el árbol de 0.1.532 y ogr-core 0.2.16 da **SIGUE ABIERTO**: el talud da
  de +1,20 % a +23,42 % y de −15,95 % a −1,17 %, y falta el interruptor.
- `INTERRUPTORES` (`02_…/_tools/elegibilidad_critica_d155.py`) recibe `ogr_core.hydraulic.pore_pressure.RU_SIGMA_V_FROM_COLUMN`
  con (0, 1, 533).
- `d457()` de la raíz: el círculo de D452 sin γsat y con su Ru sobre γ = 18 (sección 0).

## 4. Interfaz (guía de interfaz)

No aplica: no hay acción, diálogo, mensaje ni control nuevos, y ningún texto nuevo visible.

## 5. Cierre de D249, 2026-11-29

- **El banco**, con 0.1.533 instalado (33bad68, ogr-core 0.2.17):
  - `verificar_cierres.py D249 D457 D466` de la raíz da CUBIERTO POR TEST en las tres.
  - La raíz entera da 216 comprobaciones y 38 bajadas apartadas: las 38 de D471, las mismas, ni una más.
  - El 02 entero en seco tampoco tiene ninguna bajada de esta versión. Todas son anteriores: las de la spec 010
    (código que ya no está en el repositorio) y dos más, D261 y D69, que van en la lista de abajo.
  - Los pasos siguientes:
    1. `instantanea.py 0.1.533` en la raíz;
    2. `retirar_cerrados.py --escribir D249`, que retira 1 sección y escribe 1 renglón en el índice;
    3. la poda de `PAQUETES`: P4 queda vacío;
    4. el tachado de D249 en la cadena de P4;
    5. `generar_prompts.py`: 21 prompts, y las 2 FALTA, D469 y D470, son anteriores.
  - `auditoria_invariantes.py` da 0 ERROR en la raíz y en el 02. Después, `instantanea.py 0.1.533 --forzar` en la raíz,
    y en el 02 su instantánea 0.1.533, porque cambió su `elegibilidad_critica_d155.py`.
- **Dos bajadas del 02 que no son de esta versión, dichas sin tocar nada (regla 6):**
  - **D261.** `_tools/sonda_d261.py 0` revienta con `AnalysisNotConfigured: The Optimize Surfaces tolerance must be a
    positive number, got 0.0`. La sonda pide una tolerancia 0, que 0.1.531 empezó a rechazar a propósito: el criterio
    de cierre lleva roto desde 0.1.531, y no lo vio nadie porque aquella versión no corrió el VC del 02 entero.
  - **D69.** `resultados_modelo_sin_conexion.json` del problema 092 del manual 02 no declara el borde de
    `bishop_simplified`. El archivo es del 2026-11-28, anterior a esta tanda.
- **La fila de Slip2D en `docs/consumidores.md` de OGR-Core** se corrige allí: OGR Slip2D fija v0.2.17 desde su
  v0.1.533.
