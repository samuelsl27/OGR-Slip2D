# OGR Slip2D v0.1.543

**Fija OGR-Core v0.2.21 y cierra D473 (paquete P2).** Un `min_lambda` por debajo de −1,5 se rechaza en las cuatro
puertas, y ningún archivo se reescribe. Ningún número cambia: ningún `.ogr` del banco ni de la suite pedía menos de
−1,5.

## 0. Lo que se encontró

- **El defecto.** `LEMMethod.lambda_grid` recorta la forma calibrada `_LAMBDA_SHAPE` (−1,5 … 1,5) con el rango del
  usuario y también con su propio alcance. La extensión perezosa solo es positiva. Así, un `min_lambda` de −3 daba
  exactamente lo mismo que −1,5: un ajuste que no hacía nada (regla 7).
  - Medido con 0.1.541: el diálogo admitía hasta −10; el API y `check_analysis_settings` aceptaban −3 sin decir
    nada; el `.ogr` lo guardaba.
- **Las dos salidas, medidas** (`_auditoria/P2_D473/` del banco).
  - Una extensión negativa solo encuentra raíces de GLE bajo −1,5, de la familia espuria de D143. Alejan el mínimo de
    lo publicado: en el 009, 0,8758 → 0,6290, frente a un publicado de 0,72.
  - Muestreada antes del refinado del hueco, tumba una candidata del 015 que hoy converge.
  - La propietaria eligió el 2026-12-05 la (b), con rechazo.
- **El núcleo.** La regla es de OGR-Core, que la sacó en la v0.2.21 a petición de esta ficha (PR 79, fusión
  `e12d88a`).
  - `ogr_core.project.rules.lambda_range_refusal` lleva el código `rule.min_lambda_below_floor`.
  - El suelo es `ogr_core.project.settings.MIN_LAMBDA_FLOOR` = −1,5.
  - Sin migración al leer: un `.ogr` con −3 se abre con −3 (la lección de D182).
  - La 0.2.20, que entra con esta fijación, solo añade `ogr_core.processes`, para OGR FEM2D.
- **Antes de la etiqueta**, en `b7bf483`, Slip2D tenía ya el castellano del mensaje y su muestra, condicionada al
  código. La suite entera de Slip2D corrió contra `e99ad82` con `--dev-core`: 7877 casos, 0 fallos, en Windows y en
  la CI de Linux. Esa corrida solo autorizaba la etiqueta.

## 1. Qué cambia

- **Fijación.**
  - `pyproject.toml`: `@v0.2.19` → `@v0.2.21`, con su renglón en la historia.
  - `AGENTS.md`: la fijación y la línea del runner.
  - El `.venv`: la etiqueta instalada sin dependencias.
- **`check_analysis_settings`** pregunta `lambda_range_refusal`, siempre, como la tolerancia de Optimizar.
- **El API.** `_RULES` gana `advanced.min_lambda`: `apply_changes` lo rechaza y no escribe nada.
  `settings_get` enseña su rango, «finite, at least -1.5», leído de la constante.
- **El diálogo** (*Project Settings*, Avanzado).
  - El mínimo del control es el suelo, y lleva un *tooltip* que dice dónde empieza la búsqueda.
  - Un archivo que ya trae un valor menor lo enseña tal cual y lo conserva. Recortarlo sería reescribir en silencio
    una elección guardada (D182, D470). Es el análisis el que lo rechaza con el motivo.
- **El motor.** El comentario de `_LAMBDA_EXTENSION` («Positive only») dice ahora por qué no hay mitad negativa y
  dónde vive el suelo.
- **Los tests.**
  - La muestra de `test_setting_refusals_v1350` pasa a ser incondicional.
  - El test nuevo `tests/test_lambda_range_v1543.py` (10 casos) cubre:
    - el suelo del núcleo es `min(_LAMBDA_SHAPE)`;
    - las cuatro puertas;
    - los siete `validacion/casos/*/modelo.ogr` (con −1,5 exacto) pasan.

  Con las puertas de 0.1.542 fallan 4, los de comportamiento.

## 2. La suite

Entera con `--jobs 4` contra la etiqueta instalada (`shared: ogr_core 0.2.21 … (installed, no git tree)`): 7887
casos, 7885 pasan, **0 fallos**, 2 saltados, sin fugas ni tramos muertos. README: 7875 → 7885. La última serie en
verde fue hace 13 commits (`6316ce1`).

## 3. Lo que queda

- En el banco: `d473()` en el `verificar_cierres.py` de la raíz y el cierre de la ficha.
- En OGR-Core: la fila de Slip2D en `docs/consumidores.md`, que corrige la sesión de OGR-Core.
- `referencias/_traspaso_ogr_core_0.2.21/` está cumplido: se borra con el OK de la propietaria.
- **Prueba a mano** del diálogo (`PRUEBAS_A_MANO.md`):
  - el control no baja de −1,5 y el *tooltip* se lee;
  - un `.ogr` con −3 lo enseña tal cual, y Calcular da el motivo.

## 4. El cierre en el banco (2026-12-05)

`d473()` del `verificar_cierres.py` de la raíz da **CUBIERTO POR TEST**, y `d143()` sigue en CIERRE DOCUMENTAL.
- El recorte de serie sigue en −0,1.
- La poligonal del 70 da 1,5983406805 (Spencer, λ 0,307) y 1,5981810945 (GLE, λ 0,380), al bit como antes.
- Con −3, el análisis da su motivo y el API lo rechaza; con −1,5 las dos puertas pasan.

D473 queda retirada de `ERRORES_Y_DISCREPANCIAS.md`. Su historia está en `Evaluaciones/0.1.543/` de la raíz,
instantánea rehecha con `--forzar` tras retirar.
- Podada de `PAQUETES` y tachada en la cadena: P2 queda vacío.
- `PROMPTS_RESOLUCION.md`: 3 prompts largos (D469, D470, D474), 0 FALTA.
- Las auditorías de la raíz y del 02 dan 0 ERROR.
- Las dos pruebas a mano (D477 y D473) están apuntadas en `PRUEBAS_A_MANO.md`.
