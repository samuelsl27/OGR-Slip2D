# v0.1.636 — el archivo de resultados es el del resultado que se enseña

Junto a `modelo.ogr` el programa deja `modelo.h5` con las superficies del último cálculo. Solo lo escribía *Calcular* (D560).

## Qué se encontró

- **Otros dos caminos cambian el resultado de la ventana y dejaban el archivo anterior:** el análisis que lanza un agente y
  *Optimizar superficies*. Medido con la 0.1.611: 2,4977 en la ventana y 1,0928 en el archivo; 1,1101 y 1,2907.
- **Nada en el archivo permitía notarlo.** Sus metadatos no decían de qué modelo era. El programa no vuelve a leerlo nunca, así que
  solo se equivocaba quien lo abre con otra herramienta.
- **Un agente sin ventana no lo escribía nunca.** Si al lado del proyecto había uno de la ventana, se quedaba.

## Qué cambia

- Una sola puerta, `MainWindow.save_shown_result`, para los tres caminos de la ventana. Sigue escribiendo en otro hilo y esperando a
  la escritura anterior (D385), y el archivo sigue siendo el del método que se enseña, tenga o no superficie crítica (D508).
- **El agente sin ventana también lo escribe** (decisión de la propietaria, 2026-12-30), si el proyecto está guardado y el modelo no
  ha cambiado desde que lanzó el análisis. Lo escribe el proceso del análisis, donde el resultado ya está en memoria, y el servidor
  solo mueve el archivo: cargar el resultado para escribirlo habría dejado otra copia entera en su proceso (D387).
- La respuesta trae `results_file`, o `results_file_error` si no se pudo escribir. Un fallo ahí no estropea el análisis.
- **Dos metadatos nuevos:** `model_hash`, la huella del modelo cuando **empezó** el cálculo (D362), y `program_version`. Los que había
  no cambian.
- La escritura atómica pasa de `ogr_gui/background.py` a `ogr_api/results_file.py`, para que la ventana y el agente usen la misma.

## Queda fuera

- `optimize_run` de un agente sin ventana no toca el archivo: da un resultado nuevo que nadie está enseñando.
- El `.h5` que se pide a la línea de órdenes no lleva los metadatos nuevos.
- Un análisis de un agente sin ventana tarda más en responder, lo que cueste escribir el archivo.

## Tests

- `tests/test_results_file_shown_v1636.py`, 11 casos: un camino cada uno, comparando los factores del archivo uno a uno con los del
  resultado.
- Los de 0.1.400, 0.1.405 y 0.1.607 comparaban el archivo byte a byte con el que escribe el núcleo: ahora, con los dos metadatos.
