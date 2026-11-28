# OGR Slip2D v0.1.526

**D466 cerrada (decisión de la propietaria: (b), un código propio).** Con muchas cuñas, H de Sarma deja de ser
finita a F pequeño. Ahora la búsqueda de la raíz se para ahí y lo dice con un código nuevo,
`lem.sarma_overflow`: «Kc queda por debajo de kh = … hasta F = …; por debajo, con n cuñas, la aritmética se
desborda y la búsqueda no puede seguir». Antes leía el `nan` como un signo. Ningún número cambia: ningún factor
medido cae en la zona.

## 0. Lo que se encontró

Lo mide `_auditoria/P9_D466/medir_d466.py` del banco, con su log, sin tocar el motor. Usa el círculo de D452:
(30; 35) R 26, caras verticales, φ 30°, c 1 y Ru 0,7.

- **La ficha se reproduce exacta.** Entre F = 100 y 0,01 hay 4000 puntos. Con 200 cuñas, 173 no son finitos, por
  debajo de F = 0,01486. Con 300 son 666, por debajo de 0,04626; con 400, 894, por debajo de 0,07820; con 500,
  1019, por debajo de 0,10429. Con 100 y 150 no hay ninguno.
- **El camino escalar se desborda igual.** La ficha no lo había medido. Los puntos no finitos son los mismos en
  la aritmética de arrays y en la escalar, punto por punto: no hay ninguno que falle en una sola de las dos. Así
  que no es cosa de NumPy: cada factor de `_polynomial` crece como tan φ/F, y con 400 cuñas el producto pasa de
  1e308.
- **Ningún factor llega a la zona.** Se intentó poner la raíz mayor dentro: con kh = Kc(F_obj), donde Kc la da
  el juez independiente `_kc_direct`, y F_obj entre 0,012 y 0,2. El motor sigue dando ≈ 0,82 con cualquier kh
  de 0 a 0,59.
  - Es el peine de D452/D457: junto a cada cero de un q de la recurrencia hay un polo de Kc, y pegada al polo
    una raíz de Kc = kh para cualquier kh.
  - El juez confirma que 0,818644 (100 cuñas, kh 0,5855) es una raíz verdadera. Kc − kh cambia de signo a
    ±1e-8 con un residuo lineal, y la raíz queda a 8,5e-5 de un polo (|q| mínimo).
  - El barrido grueso del juez no la ve: la raíz y el polo caen en el mismo paso.
- **Bajar la resistencia no basta.** H depende solo de tan φ/F y de c/F, así que escalar c y tan φ mueve a la vez
  la raíz y la zona. Para meter en la zona, con 400 cuñas, una raíz sin polo hace falta una φ movilizada de unos
  82°.
- **Censo del banco.** Los `.ogr` vivos con Sarma piden 3 cuñas (un modelo) y 25 (dos). La interfaz admite hasta
  500.
- **Lo que hacía el solver con la zona, leído y comprobado con 0.1.525.** `_first_change` leía un `nan` como «no
  positivo».
  - **H negativa en F = ∞.** Es el caso normal: todas las q son positivas. La bajada pasaba la zona sin cambio
    de signo y el resultado era `SARMA_NO_ROOT`, «Kc queda por debajo de kh … hasta 0,01», sin haber mirado la
    zona.
  - **H positiva.** Pasa con un número impar de q negativas: una cara a más de 90° de su base. El `nan` contaba
    como cambio de signo, la confirmación escalar lo dejaba pasar (`nan > 0` es falso) y Brent recibía un
    extremo `nan`. SciPy lanza `ValueError: The function value at x=… is NaN`. No sale un factor falso: la
    superficie revienta.
- **Otra anomalía, reportada aquí y sin ficha.** Con 50 cuñas, el factor de Sarma se queda en una meseta de
  ≈ 0,813 para Ru ≥ 0,6. Con Ru 0,6 Spencer da 0,694; con 0,7, 0,448; con 0,9 no da ninguno.
  - Es el mismo peine. La raíz física baja por debajo de la raíz más alta del peine, y la regla de la raíz
    mayor se queda con la del peine: la nota de D452 da la distancia al polo (de 0,0056 a 7,8e-5) y la raíz
    siguiente.
  - D452 lo dejó documental, y el changelog de 0.1.487 ya dice que la raíz mayor se aleja de Spencer en este
    círculo.
  - No nace ninguna ficha nueva.

## 1. Qué cambia

- **`ogr_slip2d/sarma/solver.py`:**
  - `_first_change` se para en la primera H no finita y devuelve `_Overflow(F)`, con F el último factor de
    prueba en el que H aún era finita.
  - `solve`:
    - un `_Overflow` del camino de arrays se vuelve a mirar con la aritmética escalar, que es la de Brent;
    - si el escalar también da `_Overflow`, el resultado es `SARMA_OVERFLOW`, con `kh`, `f_stop` y `wedges`;
    - la confirmación escalar de un intervalo hallado con arrays rechaza un extremo no finito.
  - `_lower_root`, que da la raíz siguiente de la nota de D452, devuelve None ante un `_Overflow`.
  - Docstrings: el del módulo («THE ROOT»), el de `_first_change`, con la medida y la decisión, y la lista de
    códigos de `solve`.
- **`ogr_slip2d/messages.py`:** el código `SARMA_OVERFLOW = "lem.sarma_overflow"` y su frase. Su español está en
  `ogr_gui/i18n/__init__.py`.
- **`ogr_slip2d/methods/sarma.py`:** `SARMA_OVERFLOW` lleva la misma razón que `SARMA_NO_ROOT`
  (`REASON_NON_PHYSICAL_FOS`). Así el censo de superficies inválidas no se parte: el código es más fino que la
  razón, que es lo que cuenta el banco.

## 2. Tests

- **`tests/test_sarma_overflow_v1526.py`**, 8 tests y unos 3 s:
  - sobre el círculo real de 200 cuñas, la bajada desde F = 0,015 se para con `_Overflow` en un F con H aún
    finita, y a 0,0148 H no es finita;
  - el factor del círculo no se mueve: 0,821552;
  - una cuña con raíz cerrada, tan 2°/tan 30° = 0,0605 (el talud infinito), sale exacta a 1e-9;
  - esa cuña con H no finita por debajo de F = 0,1, por encima de su raíz, da `SARMA_OVERFLOW` con los dos signos
    de H en F = ∞. El `nan` se mete con un envoltorio de `_polynomial`, porque ninguna superficie real medida
    llega a la zona;
  - el mutante, con un `math.isfinite` del solver siempre cierto, es el solver de 0.1.525: da `SARMA_NO_ROOT` en
    un signo y `ValueError` en el otro (regla 7);
  - la razón del censo es la de `SARMA_NO_ROOT`.
- **`tests/test_core_messages_v1333.py`:** la muestra y la frase del código nuevo.
- **Dirigidos, en verde:**
  `tests/_runner.py sarma core_messages i18n spanish method_notes version_consistency license --jobs 4`.
- **Banco:** `d466()` del `verificar_cierres.py` de la raíz da CUBIERTO POR TEST con 0.1.526 y SIGUE ABIERTO con
  0.1.524, con las dos salidas viejas: `lem.sarma_no_root` y `ValueError`.

## 3. Suite y cierre en el banco

- **La suite entera con `--jobs 4`** (núcleo `ogr_core 0.2.15`), sobre 1a45eae, sale en verde: **7768 casos, 0
  fallos**, 2 saltados, sin fugas y sin tramos muertos. Cubre 0.1.525 y 0.1.526. La última serie en verde fue
  hace 74 commits.
  - La primera corrida dio 1 fallo, en `test_shared_test_caches_v1378`: el test nuevo tomaba el círculo de la
    caché de `test_sarma_sweep_v1487`, y con `--jobs` habría recibido otro objeto que en serie. Ahora lo
    calcula él mismo. El arreglo se metió en el commit de esta versión, que no estaba subido.
- **Banco, raíz**, el 2026-11-28:
  - `verificar_cierres.py` entero: `d448()` da CIERRE DOCUMENTAL y `d466()` CUBIERTO POR TEST. Las fichas de
    Sarma que miden el solver (D357, D451, D452, D454, D457, D458 y D460–D462) se sostienen.
  - **38 bajadas que el verificador no escribe** (D190, D265–D270, D273, D275, D276, D279, D280, D285, D287,
    D294, D295, D297, D313, D329, D335, D338, D341–D344, D356, D364–D367, D370, D372, D374, D384, D388, D406,
    D411 y D433).
    - Ninguna es de esta tanda: las que no dependen de rutas bajan igual con el árbol de 0.1.524 (D297, D329,
      D370, D374, D384, D406 y D433).
    - La mayoría lee código que se fue a OGR-Core con la spec 010 (`No module named 'ogr_fem2d'` y rutas
      `ogr_core/...` dentro del repositorio).
    - Las demás piden algo que el código de hoy ya no tiene (un argumento `mp_context`, una nota de Newmark, el
      final del runner).
    - Quedan como estaban en el JSON: se reportan aquí, no se corrigen.
  - Instantánea `Evaluaciones/0.1.526`. D448 y D466 están retiradas y podadas de P9, que queda terminado.
  - `generar_prompts.py` da 25 prompts, con 2 FALTA (D469 y D470, anteriores, sin prompt largo).
  - Auditoría de invariantes: 0 ERROR en la raíz y en el 02.
