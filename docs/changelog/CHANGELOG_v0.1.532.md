# OGR Slip2D v0.1.532

**D472 cerrada, con la opción (a) que recomendaba la ficha.** El paseo de Monte Carlo de *Optimize Surfaces* que no
llega a evaluar ni un intento lo dice ahora, con un código y el recuento de rechazos por regla, en las tres puertas:
la búsqueda, el menú y el agente. Antes volvía con la partida, 0 iteraciones y `rep.notes` vacío, y «No improvement
found» se leía como «la superficie ya era la óptima» sin que se hubiera comparado nada con ella.

## 0. Lo que se encontró

- **El caso de la ficha se reproduce igual con 0.1.531.** Es el talud de ejemplo con Bishop, la partida plana
  (10, 25)–(35, 15) y semilla 1:

  | Extremos | Techo cóncavo | F | Iteraciones | Pasadas | Nota |
  |---|---|---|---|---|---|
  | fijos | 0° | 1,66756 → 1,66756 | 0 | 10 | la nueva |
  | fijos | 5° | 1,66756 → 1,29122 | 1659 | — | ninguna |
  | libres | 0° | 1,66756 → 1,58079 | 750 | 177 | ninguna |

  Los 100 intentos de las 10 pasadas los rechaza el techo cóncavo; con *Explore All Vertices* son 300. Los dos
  paseos que evalúan dan los números que la ficha midió con 0.1.530: contar los rechazos no consume ningún número
  aleatorio.
- **Alcance con los extremos libres, que es lo que el usuario puede pedir (paso 1 de la ficha).**
  - El guion es `02_…/_auditoria/P5_D472/alcance_d472.py`, y sus 94 filas están en `alcance_d472_0.1.532.json`.
  - Recorre las partidas que la búsqueda daría al paseo: la crítica, o cada mínimo del enjambre discretizado en su
    arco. Las toma de los 9 modelos del banco con *Optimize Surfaces* activa (103 ×3, 104 ×3, y los ejemplos 001 y
    005 del 04) y de los focos estrechos del 79 y el 81 (D242, sus `modelo_*_path.ogr`). Cada partida se paseó con
    Monte Carlo y el techo a 0 y a 5°.
  - **Ningún paseo se queda sin evaluar.** El que menos evalúa es el 104 con Ky y el techo a 0, con 69 iteraciones.
  - Con los extremos libres, el caso solo se alcanza desde un guion: `OptimizeSettings(move_endpoints=False)` o el
    interruptor `ENDPOINTS_SLIDE_ON_GROUND`. La nota se escribe igual, porque un guion llega a él y porque cuesta
    cero donde no ocurre.
- **Seis de los nueve modelos del banco con *Optimize Surfaces* usan *Surface Altering*, no el paseo.** Esa técnica
  vuelve antes del bucle de `_walk`, así que la nota no la cubre. No se ha medido si puede volver muda por la misma
  razón: queda dicho, sin ficha.
- **El agente recibe las notas como frases.** `optimize_summary` pasa `report.notes` por `json_safe`, y un `Coded`
  es un `str`, así que `optimize_run` da la frase en inglés bajo la clave `no_trial_evaluated`, sin el código, como
  ya daba `snap`. No se cambia aquí: es como el API entrega todas las notas del informe.
- **Una frase mía era falsa y la corrigió la revisión antes de la suite.** «The start is returned unchanged» no es
  cierto cuando después actúa *Snap Shallow Surfaces to Slope*: el ajuste mueve la partida y deja sus propias notas.
  La frase dice ahora «The walk ends where it started».

## 1. El cambio

- **`ogr_slip2d/optimize.py`, `_walk`.**
  - `turned_away` cuenta los rechazos gratis por regla: `x_order`, `concave` y `off_ground` (cuando `_moved`
    devuelve None).
  - Solo si `rep.iterations == 0`, `rep.notes[NO_TRIAL_EVALUATED]` recibe `search.opt.no_trial_evaluated`, con
    `passes`, `drawn` y un fragmento con código por cada regla que rechazó algo. El techo a 0 (la casilla
    desmarcada) tiene su propio fragmento, que dice cómo seguir: marcarla deja al paseo probar quiebros.
  - No cambian el corte de punto fijo de D261, ni *Maximum Iterations* (un rechazo gratis sigue sin contar), ni los
    extremos libres de D264, ni el techo de 5°.
- **`ogr_slip2d/search.py`.** `_optimize_result` y `_optimize_each_minimum` cuentan los paseos que traen la nota y
  dicen `search.opt.walks_not_evaluated` (`{n}` de `{walked}`, con el singular aparte), que anida la nota del
  primero. La nota de `_optimisation_note` no cambia.
- **`ogr_gui/main_window.py`.** `optimisation_task_notes` y `no_improvement_text` son funciones de módulo, para
  probarlas sin ventana. El panel de notas lleva la nota del paseo junto a la de `snap`, y la línea «No improvement
  found: …» añade su frase.
- **Códigos nuevos:** `search.opt.no_trial_evaluated`, `search.opt.turned_x_order`, `search.opt.turned_concave`,
  `search.opt.turned_concave_none`, `search.opt.turned_off_ground` y `search.opt.walks_not_evaluated`. Cada uno
  lleva su castellano en `ogr_gui/i18n` y su muestra en `tests/test_search_notes_v1349.py` (con los dos números de
  `walked`).
  - El test de esa muestra que lee el código de la ventana sigue ahora la frase hasta `no_improvement_text`.

## 2. Tests

- `tests/test_optimize_silent_walk_v1532.py` (5 tests, unos 3 s):
  - la nota en los dos modos, con el recuento cuadrado;
  - sin nota cuando el paseo evalúa, y los números de entonces intactos;
  - la búsqueda, el menú y el agente.
  - Con el árbol de 0.1.531 fallan los 5. El de la búsqueda falla por comportamiento, no por un import.
- Selección `optimize search_notes i18n`: verde.
- **Suite entera con `--jobs 4`:** 7805 casos, 0 fallos, 2 saltados, sin fugas ni tramos muertos. Hizo falta una
  segunda corrida:
  - La primera dio 1 fallo, `test_terms_spanish_v1323`: mi castellano decía «superficie de prueba», y el término
    del programa, fijado en 0.1.323, es «superficie de tanteo». Se corrigió y la selección afectada pasó.
  - La segunda corrida, la que vale, salió en verde.
  - La última serie en verde fue hace 84 commits (`7aff40b`), así que aún no toca.

## 3. Banco

- `d472()` está en `02_…/_tools/verificar_cierres.py`, con `CIERRE["D472"] = "0.1.532"`. Mide en vivo el bloque de
  REPRODÚCELO:
  - con los extremos fijos, exige la nota y que sus reglas sumen los intentos generados;
  - con los extremos libres, que no haya nota;
  - y que el test exista.
- Con 0.1.532 da **CUBIERTO POR TEST**. Con el árbol de 0.1.531 da **NO SE SOSTIENE** («el paseo con 0
  iteraciones vuelve sin la nota»).
- La retirada de la ficha queda para después de la suite.

## 4. Interfaz (guía de interfaz)

- Identidad, acción, diálogo, resultado y lienzo, y proceso largo: no aplican. No hay acción, diálogo ni control
  nuevos.
- Mensaje: dice qué pasó (ningún intento evaluado), en qué objeto (el paseo, la búsqueda), por qué (cada regla con
  su cuenta) y cómo seguir cuando la regla es la casilla del techo. Lo dice una vez: la búsqueda agrupa los paseos
  en una sola nota.
- `tr()` y su español: sí.
- Sin `exec()` ni `QMessageBox`: el estado sale en la barra y en el panel de notas, no modal.
- Gemela en `ogr_ui`: no aplica.
- Prueba a mano en `PRUEBAS_A_MANO.md`: la línea de estado y el panel de notas con la casilla del techo desmarcada.
  La ventana no deja fijar los extremos, así que hace falta una superficie de partida que el paseo no pueda mover.

## 5. Cierre de D472, 2026-11-29

- **El banco**, con 0.1.532 instalado (c2b18b6):
  - `verificar_cierres.py D472` en el 02 sale CUBIERTO POR TEST, con 0 bajadas. Antes, contra el árbol de
    0.1.531 (`PYTHONPATH`), salió NO SE SOSTIENE.
  - Los pasos siguientes:
    1. `instantanea.py 0.1.532` en el 02;
    2. `retirar_cerrados.py --escribir D472`, que retira 1 sección y escribe 1 renglón en el índice;
    3. la poda de `PAQUETES`: P5 queda vacío otra vez;
    4. el tachado de D472 en la cadena de P5;
    5. `generar_prompts.py`: 22 prompts, y las 2 FALTA, D469 y D470, son anteriores.
  - `auditoria_invariantes.py` da 0 ERROR en la raíz y en el 02. Después, `instantanea.py 0.1.532 --forzar`.
- **Un tropiezo.** La primera instantánea la tomé en la raíz, y D472 es del 02. Se borró esa carpeta, recién
  creada y que nadie leía, y se tomó la del 02.
- **D249 (P4) se midió y espera al núcleo.**
  - El A/B en memoria (`_auditoria/P4_D249/` de la raíz) da los 7 modelos Ru del banco iguales bit a bit. Con
    la σv de la columna, el talud de dos capas coincide a 2,2e-16.
  - El 022 tiene columnas de dos materiales Ru con el mismo γ, que la ficha no contaba.
  - Las decisiones de la propietaria: el γ por banda de `_column_weight`, y que todos los lectores sigan la σv
    nueva.
  - El encargo para OGR-Core está en `_auditoria/P4_D249/PETICION_OGR_CORE.md`.
- Los archivos del banco tocados siguen en LF.
