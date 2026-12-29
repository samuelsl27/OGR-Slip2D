# Spec 013: tope de profundidad en el apoyo de las hélices

> Estado: **aprobada por la propietaria** (2026-12-28) e **implementada en el programa** con v0.1.629, sobre
> OGR-Core v0.2.38 (PR 129 de aquel repositorio). **Falta la web**, que va con la versión publicada. Completa la
> [spec 004](../004-ancla-helicoidal/spec.md), que sigue vigente con la opción apagada. Lo hecho y dónde se
> prueba, en [tasks.md](tasks.md).

## Qué hace

Añade a las anclas helicoidales la opción **«Apoyo de las placas»**, con dos valores: «con tope a 2 diámetros» y «con
toda la tensión vertical», que es lo de hoy. Las anclas nuevas nacen con tope, y las de archivos guardados siguen como estaban.

## Por qué

El apoyo de cada placa crece hoy con la profundidad sin límite. Frente a los dos grupos de ensayos de arranque en arena
con el rozamiento conocido, la suma de las placas sale 2.9 veces lo medido (Tsuha y Aoki, 18 ensayos) y 1.9 (Mitsch y
Clemence, 13). En los 24 a tamaño real que recoge Perko el rozamiento se estima del SPT, y sale 2.9 o 1.3 según con qué
correlación. En un talud eso queda del lado inseguro: en ocho ejemplos calculados, el factor de seguridad no cambia en
tres y baja entre un 9 y un 32 % en cinco al poner el tope.

Perko (2009, pp. 112-114) comparó la misma idea con 54 ensayos, vio que se pasaba y sustituyó la tensión vertical por
el peso de dos diámetros de suelo. El módulo le atribuye la fórmula que él descartó.

## La regla

Por placa, con la opción encendida:

    Q = A · { 1.3·c·Nc + mín[ σ'v·Nq ,  mín(σ'v , 2·D·γ'm) · (N'q − 1) ] }

    N'q = Nq · (1 + tan φ) · [1 + π·tan φ·(1 − sen φ)²]
    γ'm = [ W − mín(h·γw , u) ] / h        h = mín(2·D , profundidad)

- `A`, `c`, `φ`, `Nc`, `Nq` y `σ'v` son los de hoy. `D` es el diámetro medio de las hélices.
- `W` es el peso de los `h` metros de suelo que hay justo encima de la placa, por capas y saturado o no, con la misma
  función que ya pesa las dovelas. `u` es la presión de poros en la placa, sin contar la succión.
- Si una norma de diseño multiplica el peso del suelo en los anclajes, multiplica también `W`.

Lo demás no cambia: la rotura somera, el cilindro con K = α = 1, el descabezamiento, la tracción y la cabeza.

| Parte de la regla | De dónde sale |
|---|---|
| `2·D·γ·(N'q − 1)` | Perko (2009), ec. 4.18, con N'q según los factores de forma y profundidad de Hansen y Vesic |
| Nunca más que `σ'v·Nq` | **Decisión nuestra.** Sin ella, una placa a menos de unos 5 diámetros daría más que hoy (2.35 veces a dos diámetros y con φ = 35°), porque N'q es mayor que Nq. No cambia ningún ensayo de los tres grupos |
| `γ'm` con agua y capas | **Decisión nuestra.** Perko pone el peso del suelo y no dice qué hacer bajo el agua. Con agua en reposo sale el peso sumergido; con Ru u otra presión de poros se resta como mucho el peso del agua de esos `h` metros |
| Sin rozamiento (φ = 0) | Consecuencia de la regla: queda `6.68·su`. Hoy se le suma además σ'v, sin base en un arranque sin drenaje |

## Requisitos

- **RF-1.** Con la opción encendida, EL SISTEMA calculará cada placa con la regla de arriba.
- **RF-2.** Con la opción apagada, EL SISTEMA dará **bit a bit** lo que da hoy.
- **RF-3.** CUANDO se cree un ancla helicoidal, desde el diálogo, el servidor para agentes o un script, tendrá el tope.
- **RF-4.** CUANDO se abra un archivo que no diga nada de la opción, EL SISTEMA usará la fórmula de hoy. Al guardarlo sin
  cambiarla, el ancla quedará escrita igual que estaba: la opción solo se escribe cuando hay tope.
  Un ancla colocada en un archivo sin ningún tipo de ancla definido tampoco dice nada: también usa la fórmula de hoy
  (caso visto al programarlo; desde el diálogo y el servidor no se puede llegar a él).
- **RF-5.** CUANDO se duplique, se importe de otro proyecto o se edite un ancla, conservará la fórmula que tenía.
- **RF-6.** CUANDO se calcule un proyecto con anclas colocadas sin tope, EL SISTEMA lo avisará una vez por tipo de ancla y
  dirá dónde se cambia. No cambiará nada por su cuenta.
- **RF-7.** SI el archivo trae un valor desconocido, EL SISTEMA no elegirá fórmula en silencio: declarará que ese soporte
  no se puede calcular y por qué, y el diálogo enseñará el valor tal como vino.
- **RF-8.** La documentación del módulo y de la web dejará de atribuir a Perko la fórmula sin tope y la rotura somera en
  cilindro, y dirá qué partes de la regla son decisión del proyecto. Esto se hace aunque la opción no saliera adelante.

Texto del aviso: «Las placas del anclaje helicoidal «X» se calculan con toda la tensión vertical. En arena, a más de
unos 5 diámetros de profundidad, eso da más de lo que miden los ensayos. En Propiedades > Definir soporte se puede poner
el tope a 2 diámetros.» (El propuesto, con el nombre que el programa da al tipo y la ruta del menú.)

## Criterios de aceptación

Los de fórmula, agua, capas y ensayos se prueban en OGR-Core (`tests/test_helical_critical_depth_v0238.py`); los demás,
en `tests/test_helical_plate_bearing_v1629.py` y `tests/test_helical_anchor_v1124.py` de este repositorio.

**Fórmula**, contra valores calculados a mano (φ = 35°, c = 0, γ = 20 kN/m³, D = 0.25 m, fuste de 0.09 m):

- [x] Nq = 33.2961 y N'q = 79.2543
- [x] A 0.5 y 1 m, 14.2260 y 28.4519 kN, lo mismo que hoy; a 2, 5 y 10 m, 33.4347 kN las tres (hoy, 56.9, 142.3 y 284.5)
- [x] En el modelo de la Tabla 111.1, 35.9424 kN por placa, y 71.8849 kN/m de fuerza en el punto publicado (hoy 73.5309)

**Agua y capas**, contra valores a mano (0-5 m: 17 y 19 kN/m³ saturado; más abajo, 19 y 21; γw = 9.81; D = 0.25 m):

- [x] γ'm = 19 en seco a 10 m; 18 con el contacto a media altura de los dos diámetros; 11.19 bajo el nivel freático; 15.095 con el
      nivel a media altura; 11.19 también con 4 m de agua sobre el terreno
- [x] Con agua solo en la capa de abajo y la placa 0.25 m bajo el contacto, γ'm = 10.19 y no un valor negativo
- [x] Con φ = 0 y su = 50 kPa, 334.2 kPa a cualquier profundidad, y se llega a él sin salto cuando φ → 0

**Ensayos publicados** (calculado / medido, corte en la cabeza y sin fuste):

- [x] Tsuha y Aoki (2010), 18 ensayos en centrífuga: media entre 0.7 y 1.0, ninguno por encima de 1.7 y menos dispersión que hoy.
      En la comprobación previa: 0.83, 40 % y máximo 1.63, frente a 1.13, 66 % y 3.28
- [x] Mitsch y Clemence, 13 ensayos: iguales que hoy, porque manda la rotura somera

**Que no rompe nada:**

- [x] Con tope **nunca sale más que hoy**, en un barrido de profundidad, φ, cohesión, número de hélices, corte y agua
- [x] La fuerza sigue bajando a cero cuando el corte llega a la punta
- [x] La opción mueve el diagrama de fuerza del modelo de la Tabla 111.1 (regla 7)
- [x] Las 77 celdas de la Tabla 111.1 y su diagrama se reproducen sin tope, con los mismos valores esperados
- [x] El caso «manual 02, problema 111», que no trae la opción, conserva su factor de seguridad

**Archivos y avisos:**

- [x] Un archivo antiguo se abre, da el mismo factor y se guarda con el ancla idéntica
- [x] Un ancla con tope sobrevive a guardar y abrir; duplicada, importada o editada por un agente conserva su fórmula
- [x] El aviso sale una vez por tipo sin tope y no sale si todos lo tienen
- [x] Todo texto nuevo tiene su traducción española

## Validación numérica

Tsuha y Aoki (2010) y Mitsch y Clemence (1985, datos en Perko 2009), que son medidas. Los valores a mano se escriben en
el test con su cuenta. Los factores de seguridad de los taludes de ejemplo son inventados y no se usan como valor esperado.

Quedan fuera de los criterios los 24 arranques a tamaño real recogidos por Perko: su φ es una estimación a partir del SPT. Con el tope, su media baja de 0.85 a 0.61.

## Interfaz

- Un desplegable en la pestaña «Anchor» de Definir soportes, junto a los datos de las hélices, con su ayuda. Está siempre visible
  porque mueve el factor de seguridad (D-4). Textos con `tr()` (D-6) y cambio que se deshace como los demás (D-8).
- Sale sola en la tabla de propiedades de soportes, que lee la misma lista de parámetros. El catálogo del servidor para agentes no describe
  los parámetros de los soportes, así que la ayuda de `support_type_set` nombrará la opción y sus dos valores.
- No cambia ningún rasgo de identidad. Se cierra con la lista de comprobación de la guía.

## Qué hay que saber antes de aprobar

- **Un archivo con tope no se abre en una versión anterior del programa**: falla con un error de parámetro desconocido. Los que
  no lo usan se siguen abriendo. Se dirá en el changelog.
- **Dos anclas con los mismos datos pueden dar distinto** según cuándo se crearon. Lo dicen la opción y el aviso.
- **Un script que cree un ancla sin decir la opción cambia de resultado.** Se anota en el changelog del núcleo (regla 10). OGR FEM2D no usa este refuerzo.
- **Tests que cambian:** los 8 de `test_helical_anchor_v1124.py` que montan el modelo publicado pasan a pedir la fórmula sin tope, sin tocar
  valores esperados; `test_the_published_model_says_nothing` pasa a esperar el aviso nuevo, y solo ese.
- **Límite de la evidencia:** no se han encontrado ensayos de anclas que crucen una superficie de rotura. A 20 diámetros o más solo hay ocho, con φ estimado.

## Orden

1. **Núcleo**, en su repositorio, rama corta y PR: opción, regla, lectura y escritura, documentación y tests. La 0.2.37 ya la tiene
   pedida la spec 012, así que va en la siguiente. Antes de etiquetar, las suites enteras del núcleo, Slip2D y FEM2D.
2. **OGR Slip2D**: sube la fijación y añade desplegable, traducciones, aviso, ayuda para agentes y tests.
3. **Web**, con la versión publicada: páginas de teoría y de guía, en español e inglés.

## Fuera de alcance

- K(φ) en los cilindros: ajusta mejor los ensayos verticales, pero sube la capacidad en arena densa y en los taludes calculados no cambió el factor.
- La rotura somera en cono, el rozamiento del fuste, `Nc = 9` en arcilla y la capacidad a compresión.
- El aviso actual de separación entre hélices (de 5 a 12 diámetros), que no casa con lo leído (de 2 a 3). Es otra decisión.
