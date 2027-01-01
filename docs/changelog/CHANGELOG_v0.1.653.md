# v0.1.653 — el equilibrio de fuerzas se resuelve en el sentido en que desliza la masa

**Mueve factores** de Corps of Engineers #1 y #2, Lowe-Karafiath y Janbu Generalized, en los casos que se dicen abajo (D581).

## Qué se encontró

Estos cuatro métodos buscaban el factor en los dos sentidos de deslizamiento y se quedaban con el primero que tuviera solución. El método
sabe hacia dónde desliza la masa y lo publica, pero ahí no se preguntaba. El resultado podía ser el factor de deslizar **cuesta arriba**,
dado por convergido y elegible como mínimo de la búsqueda.

Se llega por dos caminos:

- **Con sismo horizontal fuerte** los dos sentidos tienen solución, y ganaba el que se probaba antes. Un talud salía bien y su espejo, mal, con
  un factor mayor. Sobre un plano, con kh = 0,5, daba 2,65 donde la fórmula cerrada de la cuña da 1,10. En una búsqueda, las superficies
  peores quedaban escondidas: en el problema 62 del manual 02 (Loukidis et al. 2003, kh = 0,432, el que deja F = 1) llevaban entre 3,3 y 4,6.
- **Bajo agua y con fuerzas totales entre dovelas**, el sentido bueno puede no tener solución, y entonces respondía el otro. En el talud
  sumergido de Duncan y Wright (2005, fig. 6.27), Corps #1 daba 1,488 en un círculo donde el mismo método con fuerzas efectivas da 1,832 y
  Spencer 1,755. Que no haya solución es el límite de las fuerzas totales que describe la EM 1110-2-1902 (2003, G-8), no un defecto nuevo.

La ficha solo conocía el segundo camino. El primero, que va del lado inseguro, salió al pasar el censo.

También explica una vieja conocida: el F = 0,22 de Lowe-Karafiath en ese talud, que desde 0.1.144 constaba como raíz espuria del sistema y
para la que se midieron cuatro criterios de rechazo que no valían. Era la raíz de deslizar cuesta arriba.

## Qué cambia

- Se resuelve solo en el sentido que el método declara. Si ahí no hay solución, la superficie no tiene factor y dice por qué
  (`no_force_bracket`; en Janbu Generalized, el de su iteración).
- Lo que ya estaba en su sentido no se mueve ni un bit.
- El interruptor `SOLVE_IN_SLIDE_SENSE` recupera la regla anterior, para poder comparar.

En modelos sumergidos, estos métodos pueden dar ahora menos superficies válidas, o un mínimo alto. El aviso de agua sobre el terreno ya dice
qué hacer: fuerzas efectivas.

## Medido

217 de los 220 modelos del banco con superficies de deslizamiento, con búsquedas reducidas, resueltos con las dos reglas:

- Las 258 102 soluciones que ya estaban en su sentido son idénticas, bit a bit.
- 2988 iban cuesta arriba: 406 pasan a tener el factor de su sentido y 2582 se quedan sin factor, casi todas del 70 o de pasos
  intermedios de Janbu Generalized.
- Cambian 17 mínimos, en seis modelos de tres problemas. En el 62 bajan de 1,07 a entre 1,015 y 1,038, más cerca del 1 de Loukidis. En el 23 (Corps #2,
  1,594 a 1,886) y en el 70 suben, porque el anterior no era de ese sentido; en uno de los modelos del 70 tres métodos se quedan sin mínimo.
- Ninguna fila publicada del banco usa estos métodos en esos problemas.

Faltan tres, demasiado lentos: `modelo_ky` del 104 y los dos del 105.

## Tests

- `tests/test_force_balance_sense_v1653.py`: la fórmula cerrada de la cuña, con y sin sismo, en un talud y en su espejo; el equilibrio de toda
  la masa con las fuerzas publicadas; el círculo sumergido contra Spencer; y que con la regla anterior salen los factores malos.
- `test_interslice_guard_v1144` mide su diagnóstico sobre la raíz de 0,22, que ya no se busca: la pide con la regla anterior.
- `test_drawdown_stage1_v1212` comprobaba «converge por debajo de 1» sobre una de esas raíces (0,212, con Bishop y Spencer en 1,85). Ahora usa
  un talud que de verdad está por debajo de 1: el mismo con la mitad de rozamiento, 0,859.
