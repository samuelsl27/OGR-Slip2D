# v0.1.624 — Interpretar, versión A: la dovela completa, anotar el resultado e imprimirlo con escala (spec 012, D528, D564)

Primera mitad de la spec 012: RF-1 a RF-6 y RF-10. Ningún factor de seguridad cambia. Sale con la 0.1.626.

## Qué se encontró

- ***Data Tips* no hacía nada (D528).** El menú y el botón escribían dos atributos que nadie leía, y dejaban marcar
  varios modos a la vez.
- **Las fuerzas entre dovelas que se iban a enseñar no eran las del método.** La marcha que las calcula ajusta las
  relaciones del método hasta cerrar, y el cierre tiene varias raíces: en el círculo crítico del problema 059 (Janbu
  generalizado) daba E = −169 kN/m donde el método tiene 1916. El panel las suma ahora de las N y S del propio método. La
  línea de empuje y el cuerpo libre siguen con la marcha: es la ficha D569, abierta.
- **Al elegir una superficie, el panel recibía su primera dovela sin el resultado**, y las filas del método salían con «—».
- **Rellenar el autor pedía recalcular (D564).** El nombre y el resumen del proyecto entraban en la huella de lo que lee
  un cálculo. Ya no; siguen contando como cambio sin guardar.
- **Un resultado llevaba los identificadores aleatorios de sus soportes**, así que dos corridas del mismo modelo publicaban
  detalles distintos. Lo vio la suite entera.
- **Deshacer una anotación borraba las superficies de la vista**, y SNAP, ORTHO y OSNAP no eran los ajustes del lienzo.

## Qué cambia

- **Datos de dovela** (RF-1 a RF-3): fuerzas a cada lado con su resultante y su ángulo, sismo, m-alpha, coordenadas,
  resistencia por fricción y por cohesión, y la presión de poros con sus partes. Un dato que no aplica dice por qué. ◀ ▶
  pasan a la dovela vecina, y se elige qué filas se ven y se copian.
- **Valores sobre la superficie** (RF-4): barras o línea, extremos o todos, con el lado de los negativos, el relleno y el
  tamaño a elegir, en píxeles o en metros.
- **Anotar desde Interpretar** (RF-5) con las herramientas del modelador, en la misma capa y el mismo historial. Una tabla
  de métodos y un rótulo del factor son solo de esa ventana.
- **Símbolo de nivel de agua ▽** (RF-5), en las dos ventanas, el DXF, el PNG y la herramienta del agente. Es un dibujo: el
  cálculo no lo lee. **Un programa anterior no abre un `.ogr` que lleve uno**, decisión aceptada por la propietaria.
- **Vista previa de impresión** (RF-6), con la mayor escala redonda que quepa o la que se pida, y un cajetín sin los
  campos que nadie ha rellenado.
- **Añadir al informe** (RF-6): la vista previa guarda la figura, y *Generar informe* lista las guardadas para elegir
  cuáles se imprimen y con qué pie. Las de un cálculo anterior salen sin marcar. Duran lo que el modelo esté abierto y no se
  guardan con él.
- ***Data Tips*** (RF-10): máximo, mínimo o ninguno, sobre materiales, soportes, cargas y el rótulo del factor, que enseña
  los dos momentos de los que es cociente. Si no cierran, no los enseña y lo dice.

## Queda fuera

- El texto de un ▽, que solo pone el agente, sale centrado en la punta y la línea del agua lo tacha. Subirlo es del núcleo,
  en una versión posterior.
- La leyenda solo se imprime, y solo va al informe, si está sobre una esquina de la vista.

## Validación

Fuerzas entre dovelas contra las tablas de la EM 1110-2-1902, apéndice G; equilibrio de cada dovela en Spencer y GLE;
fricción más cohesión igual a la resistencia; y momento resistente entre motor igual al factor. La escala se mide sobre la
página del PDF: 50 m a 1:500 son 100 mm.

Gemelas en `ogr_ui` que cambian: `user_prefs.py`.
