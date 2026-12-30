# v0.1.640 — cada casilla de «Opciones de visualización» cambia el dibujo

## Qué se encontró

- Diez casillas de *Ver > Opciones de visualización* no hacían nada (D566). Se guardaban, se restauraban y no las leía nadie.
- **Dos descubrían más de lo que decían.** *Discretizaciones* gobernaba `show_mesh`, y la malla la dibuja `show_fem_mesh`: eran dos
  campos para lo mismo. La nota de la pestaña decía que la malla llegaría «con el módulo OGR FEM2D, previsto en la v0.5.0», y la malla
  se dibuja desde la 0.1.25.
- **Cancelar no cancelaba.** El diálogo entregaba al lienzo las mismas opciones que seguía editando: lo que se tocaba después de
  *Aplicar* quedaba dentro de ellas, y salía en el siguiente redibujado.
- *Rejilla*, *Regla* y *Escala de grises* están también en el menú *Ver*. Cambiarlas en el diálogo dejaba la marca del menú y la
  palabra GRID diciendo lo contrario, y hacían falta dos pulsaciones para volver.
- Los números de la rejilla de presiones se dibujaban en metros: en un modelo de 5 m eran más grandes que el modelo.

## Qué cambia

- **Ocho funcionan** (decisión de la propietaria, 2026-12-30):
  - *Discretizaciones* apaga las aristas de la malla.
  - *Números de nodo* y *Números de elemento*, en píxeles y solo donde caben. Si a ese zoom no cabe ninguno, la barra lo dice. Los
    dibuja un solo elemento de la escena, no uno por número.
  - *Condiciones de contorno*: una marca por nodo según su tipo y una flecha en cada tramo de infiltración, hacia dentro si entra agua.
    Al pasar el ratón, el tipo y el valor. Sin condiciones definidas, se dibujan las que usaría el cálculo. *Sus valores*, aparte.
  - *Valores de la rejilla de presiones*: apaga los números, y los triángulos siguen.
  - *Placas y anclajes*: quita la placa de la cabeza y la punta de la cola.
  - *Coordenadas del último vértice*, junto a él, mientras se dibuja.
- **Dos se quitan:** *Vectores de flujo*, que están en Interpretar, y *Escalar elementos al hacer zoom*.
- Los números, las condiciones y el último vértice empiezan apagados; la malla, los valores de la rejilla y las placas, encendidos: un
  modelo se abre como antes.
- La pestaña *Tensión* se llama *Malla*, que es lo que tiene.
- El diálogo tiene **una** lista de controles, donde había tres con los mismos campos.

## Queda fuera

- `show_loads` y `show_supports` siguen sin casilla, y el porqué está escrito junto a ellos: mueven el factor de seguridad, y un
  dibujo que los esconde parece el de un modelo sin ellos.
- Los triángulos de la rejilla de presiones siguen teniendo su tamaño en metros.

## Tests

- `tests/test_display_options_v1640.py`: recorre los controles del diálogo **real** y exige que cada uno, solo, cambie el lienzo; y al
  revés, que cada opción tenga su control.
