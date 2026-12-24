# v0.1.607 — Si el primer método no da superficie y otro sí, la ventana lo dice (D508)

## Lo que se encontró

La ventana principal enseña el primer método de la corrida. En el problema 4
saturado, con Bishop y Sarma, Bishop no resolvía ninguna superficie y Sarma
las resolvía todas (FS 3,282). El panel decía «Ninguna superficie válida» y la
barra «No se encontró ninguna superficie de rotura válida»: cierto para
Bishop, y leído como cierto para la corrida entera. El aviso de «N métodos
calculados — abre Interpretar» solo salía cuando el primero sí tenía crítica.

En esa misma rama tampoco se escribía el archivo de resultados. Peor que no
tenerlo: quedaba en disco el de una corrida anterior, con el nombre del modelo.

## Qué cambia

- Se sigue enseñando el primer método y el lienzo queda sin superficie
  (decisión de la propietaria, 2026-12-24).
- El panel y la barra nombran los métodos que sí tienen resultado, con su
  valor: «Con resultado (FS crítico): Sarma 3.282; abre Interpretar.» La frase
  sale de `reported_quantity.other_methods_line`, la usa también el análisis
  que lanza un agente sobre la ventana, y con una norma de diseño dice «Factor de
  sobredimensionamiento», como el resto.
- «No se encontró ninguna superficie de rotura válida» queda para cuando
  ningún método la tiene.
- El archivo de resultados se escribe siempre que haya corrida, y sigue siendo
  el del método enseñado. En este caso guarda por tanto las superficies no
  válidas del primero, no las del que sí resolvió.

## Pruebas

`tests/test_methods_with_result_v1607.py`, seis casos, todos en rojo con el
código anterior: el primero sin crítica, ninguno con crítica, la corrida
siguiente quita el aviso, el análisis del agente, la norma de diseño y el
archivo, idéntico al de `save_results`. Captura de la ventana mirada en
español.

## Lo que queda

En una ventana de 1300 puntos la barra corta el final de la frase («abre
Interpretar»); el panel la enseña entera, con salto de línea (D519, abierta).
