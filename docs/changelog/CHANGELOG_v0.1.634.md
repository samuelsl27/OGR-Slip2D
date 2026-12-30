# v0.1.634 — el proyecto decide si la superficie crítica puede ser inadmisible

Fija OGR-Core v0.2.39 y aplica lo que trae para este programa (D492, D538, D530). Con los ajustes por defecto no se mueve ningún
factor. Falta el informe de D533, que va en la v0.1.635.

## Qué se encontró

- **Un ajuste del núcleo que nadie aplica se puede activar igual.** El agente cambia los ajustes por su nombre, así que en cuanto
  la fijación sube puede escribir `advanced.critical_includes_inadmissible`. Por eso el ajuste y la fijación van en un commit.
- **No bastaba con cambiar `SearchResult.critical`.** Un círculo que corta el terreno en dos masas se publica con una sola, y
  la inadmisible se descartaba antes de llegar a la lista. La masa publicada guarda la otra, y así se sabe qué se habría publicado con
  el ajuste al revés.
- **Dos avisos habrían mentido con el ajuste activado**: el de una superficie del usuario rechazada («no puede ser la superficie
  crítica») y el del retroanálisis («se dejaron fuera»). Tienen su versión para ese caso.
- **La estadística se habría quedado sin muestras.** Desde la v0.1.202 una muestra inadmisible no cuenta. Si el proyecto publica una
  superficie inadmisible, sus muestras tienen que contar, o el factor determinista y la probabilidad de fallo hablarían de cosas
  distintas.
- **Elegir dentro de la búsqueda era el sitio equivocado.** La primera versión daba la masa inadmisible en cuanto se evaluaba cada
  círculo. La revisión previa a la suite lo echó abajo: las búsquedas que se guían por lo que van encontrando cambiaban de camino, y
  Optimizar superficies, que solo pasea por superficies admisibles, salía de una que no lo es y no hacía nada, ni desde el menú ni desde
  el agente. Ahora la búsqueda corre igual con el ajuste que sin él, y la elección se hace una vez, al terminar (`as_published`).
  Optimizar parte de la crítica entre las admisibles (`optimize.walk_from`).
- **Otros tres fallos de esa misma revisión, corregidos antes de publicar:** la nota del retroanálisis no llegaba a la ventana; la de una
  corrida que busca el Ky mínimo decía factores de seguridad donde iban aceleraciones; y una superficie de Sarma con las caras
  optimizadas perdía el puesto de crítica.
- **Ningún test notaba que el rebanador dejara de pasar al núcleo los bordes de la dovela.** Con una carga que acaba dentro de dos
  dovelas y B̄ = 1, Bishop da 2,120 con los bordes y 2,099 sin ellos. Ahora hay un caso para cada uno de los tres sitios que los pasan.
- **De 26 cambios puestos a propósito en el código nuevo, siete pasaban los tests.** Eran las puertas que evalúan una superficie suelta:
  la dibujada por el usuario, la muestra de la estadística, la consulta del agente, la que un método pasa a otro y Optimizar en la ventana.
  Todas tienen ya su caso.

## Qué cambia

- **Ajustes de proyecto > Avanzado: «Permitir que una superficie inadmisible sea la crítica»**, desactivado (decisión de la
  propietaria, 2026-12-13). Activado, la superficie crítica es la más baja de todas las válidas, la rechace la comprobación que la
  rechace, y las notas del análisis lo dicen con el motivo y con el factor de la crítica entre las admisibles. Lo siguen la lista de
  superficies, la estadística, la sensibilidad y el retroanálisis. El agente lee las dos (`critical` y `critical_admissible`).
- **El exceso de presión de una carga que acaba dentro de una dovela lo calcula el núcleo**: `excess_at` recibe los dos bordes de la
  dovela, y desaparece `slicer._excess_over_top` (v0.1.565). En el mismo commit, porque juntas contarían la corrección dos veces.
- **El texto del símbolo ▽ ya no queda tachado por la línea de agua.** El núcleo lo pide a la derecha del triángulo y por encima de la
  línea (`"above_right"`); el lienzo y el PNG saben ponerlo desde el commit `a287016b`, que no llevó versión propia. Ahora leen la
  distancia del núcleo.

## Medido

- **Ajuste apagado, contra la v0.1.633 con el núcleo 0.2.38:** 17 modelos del banco, de todos los tipos de búsqueda que usa, con las 20
  superficies más críticas de cada método: idénticas bit a bit. Se corrieron con las búsquedas recortadas.
- **Cargas con exceso de presión:** 144 casos (B̄ de 0,4 y 1; 7, 13, 25 y 31 dovelas; Bishop, Spencer y Janbu). La presión difiere como
  mucho en 2·10⁻¹³ kPa y el factor en 3·10⁻¹⁴ (relativo). Ningún modelo del banco tiene una carga así.
- **Ajuste encendido:** en el círculo crítico de Spencer del problema 59 del manual 02, con la comprobación de empujes de la v0.1.558,
  publica la masa que da la referencia (de x = 0 a 12,58). Apagado, publica otra masa del mismo círculo.

## Tests

- `tests/test_critical_inadmissible_v1634.py`. En una malla, el ajuste elige y no busca: los dos cálculos evalúan los mismos círculos, y
  lo que publica uno lo guarda el otro, bit a bit.
- `test_review_fixes_v1568.py` hace ahora al núcleo la pregunta que hacía a `_excess_over_top`: el mismo número en todos los procesos.

- `test_load_by_stretches_v1565.py`: el exceso de presión de cada dovela es B̄ por la carga que tiene encima entre su ancho (Skempton,
  1954), también donde la carga acaba, sobre un contacto y con una norma de diseño.
- `test_back_analysis_kept_v1616.py`: la nota de la superficie inadmisible que manda se ve en Notas del análisis.

## Queda fuera

- El ajuste no guía la búsqueda. El recocido simulado y la optimización siguen buscando entre las admisibles, y se publica lo más bajo de
  lo que evaluaron: puede haber una inadmisible más baja que nadie probó.
- El recuento de superficies válidas sigue sin contar las inadmisibles, aunque la crítica lo sea.
- La nota «hay una superficie inadmisible más baja» (v0.1.559) también dice factores de seguridad en una corrida de Ky, y no sale ninguna
  nota cuando todas las superficies son inadmisibles. Es anterior a esta versión y con el ajuste apagado: va al banco con su ficha
  (D576).
