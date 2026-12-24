# v0.1.608 — La estadística de un modelo anterior lo dice (D517)

## Lo que se encontró

Tras calcular la estadística, borrar una variable aleatoria o cambiar un
material no dejaba ninguna señal: *Mostrar estadística* seguía enseñando la
probabilidad de fallo del modelo que ya no era, y los gráficos de Interpretar
también. El panel de resultados lo dice desde v0.1.297 e Interpretar desde
v0.1.440, pero solo de Calcular; de la estadística no se guardaba con qué
modelo se había hecho.

## Qué cambia

- Calcular estadística guarda la huella del modelo **al empezar**, como
  Calcular. Es la misma del panel: entran las variables, los materiales, los
  ajustes de estadística y la norma; no entran las anotaciones ni el modo de
  cómputo.
- La ventana de estadística lleva el aviso «Estadística de un modelo anterior:
  vuelve a calcularla.», con los colores del panel. Sale también en una ya
  abierta y desaparece al deshacer. Cada ventana se compara con el modelo de
  **su** corrida.
- En Interpretar llevan el mismo aviso los tres gráficos de la estadística
  (sensibilidad, tornado y convergencia). La superficie crítica probabilística,
  las superficies mínimas de una corrida Overall Slope y la exportación a CSV
  lo dicen en la barra, delante de su texto, porque la barra corta el final de
  lo que no cabe.
- Al abrir o crear otro proyecto la huella se borra con los resultados.

Los números de la estadística no cambian, y no se borra nada: el resultado
sigue a la vista, dicho de qué modelo es.

## Pruebas

`tests/test_statistics_stale_v1608.py`, ocho casos con una sola corrida
pequeña: ventana ya abierta, abierta después, variable borrada, anotación (no
caduca), corrida nueva, otro proyecto, gráficos de Interpretar y crítica
probabilística. Todos en rojo con el código anterior.
