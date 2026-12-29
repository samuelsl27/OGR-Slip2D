# OGR Slip2D v0.1.553

**D498 (paquete P11).** Un refuerzo se opone a un sentido de deslizamiento, pero no lo crea. Una superficie que no
desliza sin sus soportes tampoco desliza con ellos, en ningún método. La búsqueda de Bishop del 85 activo da ahora
el círculo de la referencia: 1,558010 en (17,556; 32,722) R 22,560, frente a 1,558 R 22,560.

## 0. Lo que se encontró

- **La reproducción de la ficha estaba desfasada.** Desde D499 la búsqueda ya no cae en (39,78; 31), sino en
  **(42,556; 31,0) R 11,101: 1,288382**. Es el mismo mecanismo.
- **El mecanismo.** En un arco simétrico respecto a su centro sobre la coronación llana, `Σ W sinα` es ruido de
  redondeo (−1,8e-13), y `slide_sense` toma su signo.
  - Con −1, el anclaje activo se resuelve como si **sumara** al momento motor, el denominador sale positivo y el
    arco recibe factor.
  - Con +1 sale «el soporte activo supera al momento motor» (inadmisible).
  - `active_support_ratio` valía 0 porque el momento propio es menor que 1e-9. El dato ya delataba que no había
    momento propio.
- **No era solo Bishop.** Exploración de 80 arcos de coronación del 85 activo:
  - con factor gracias al anclaje: Bishop y Ordinario (11), y Janbu simplificado y corregido (26);
  - Spencer (1,79) y GLE (1,77) también, en el arco (40,79; 31). Sin anclaje, «all sampled λ diverged».
- **«Sin motivo» no era un segundo defecto.** El arco evaluado aparte con el anclaje salía inadmisible, y el motivo
  está en `admissibility_note`, no en `error_message`, que es el campo que se leía. Con el cambio sale «Zero
  driving moment — surface does not slide» en `error_message`, igual que sin anclaje.
- **Visto de paso, sin tocar (regla 6).** Corps 1, Corps 2 y Lowe-Karafiath dan **5,0 exacto** en estos arcos,
  con anclaje y **sin** él. Es un factor para una superficie que no desliza, probablemente un tope del iterador.
  Candidato a ficha.

## 1. El cambio

`ogr_slip2d/support_integration.py`, `resolve_support_terms`, la puerta común de todos los métodos. Si la superficie
no tiene sentido propio (`|Σ W(1+kv) sinα| ≤ 1e-12 · Σ|W(1+kv) sinα|`, sin kh), no recibe términos de soporte. Cada
método le da entonces su propio veredicto de superficie sin momento motor, el mismo que sin soportes.

- La tolerancia es relativa: el ruido del 85 es 1e-17 de la suma.
- **Con kh no se aplica.** El sismo horizontal mueve por sí solo una masa simétrica, y los sentidos que leen los
  métodos difieren (Janbu cuenta kh y `bishop.slide_sense` no).
- El interruptor `NO_SENSE_NO_SUPPORT` permite el A/B.

## 2. Test

`tests/test_support_gives_no_sense_v1553.py`, sobre el modelo del 85, con seis arcos de coronación:

- los seis métodos dan con anclaje el mismo veredicto que sin él, con el anclaje dibujado en los dos sentidos;
- con el interruptor apagado, algún arco recibe factor (el defecto existe);
- de control, el círculo crítico de la referencia sigue notando el anclaje: su factor sube más de un 1 %.

Los 904 tests de soportes, anclajes, retroanálisis, pilotes, helicoidales y Sarma siguen en verde.

## 3. Pendiente

En el banco: `medir_d69.py --escalones 85`, la re-corrida del 85 y el cierre de D498.
