# v0.1.622 — OGR Core 0.2.36: un contorno que se toca o vuelve sobre sí no entra, y se dice dónde (D526)

La fijación sube de `ogr-core` 0.2.35 a **0.2.36**, que trae la regla pedida por esta ficha. Un exterior
(0,0) (40,0) (25,0) (15,10) (0,10) entraba sin una nota y daba un factor de 1,2275 para un terreno de 25 m que quien lo
dibujó creía de 40. Decisión de la propietaria (2026-12-25): se rechaza al entrar, como el que se cruza, y un archivo ya
guardado se abre y se avisa.

## Qué se encontró, que era peor

**La ventana no rechazaba ni el que se cruza.** El plan de esta ficha decía que con el núcleo nuevo el dibujo «ya
pregunta esa regla». Era falso, y se vio al medir antes de cambiar nada: dibujar (0,0) (10,10) (10,0) (0,10) decía «Se ha
añadido», y arrastrar un vértice por encima de otro lado también valía. Solo preguntaban el agente y la conversión de una
anotación o de un contorno. Las demás puertas de la ventana no han preguntado nunca.

**En la ventana no se podía dibujar bien una lente.** Un contacto que vuelve a su primer vértice se guardaba como línea
abierta, y el constructor de regiones prolongaba sus dos extremos: el terreno de alrededor salía en dos regiones, 910 y
30 m² de los 940. Rechazarlo sin más habría dejado la ventana sin forma de dibujar lentes, así que ahora se guarda cerrado,
que es lo que el agente ya pedía.

## Qué cambia

- **Dibujar**: el contorno que se corta, se toca o vuelve sobre sí mismo no se añade. La barra dice en qué punto y el
  dibujo sigue ahí, para deshacer el último vértice.
- **Editar en la ventana**: mover, insertar o borrar un vértice, simplificar, y expandir o encoger el exterior. No se cambia
  nada, no queda paso de deshacer y se dice dónde. *Editar coordenadas* lo dice dentro del diálogo, con la tabla intacta.
- **Agente**: `model_define`, `boundary_add`, `boundary_edit`, `external_reshape` y `geometry_cleanup` con simplificación
  dicen el punto. Una pajarita simétrica tiene área cero y recibía «necesita tres puntos distintos»: ahora se le dice que
  se cruza.
- **Archivo ya guardado**: se abre y se dice una vez en la barra, y en `model_notes` de `project_open` y
  `project_validate`. Si deja el modelo sin regiones, también se dice.
- **Importar un DXF**: entra y se avisa, como con los extremos sueltos.
- ***Limpiar geometría***: «SE AUTOINTERSECA» lleva el punto, y el que solo se toca tiene su propio texto.

Un contorno que ya estaba así se puede arreglar vértice a vértice: la edición se rechaza solo si antes estaba bien. Con la
regla a secas, uno con dos espinas no tenía arreglo.

Los textos de las dos puertas salen de `ogr_api/self_contact.py`.

## Lo que se comprobó

- Los 36 168 archivos `.ogr` del banco, 853 contornos distintos: ningún aviso.
- La comprobación crece con el cuadrado del número de vértices (8 s con 5000), y la ventana la hace tras cada edición. Por eso
  se recuerda por vértices: solo se repite la del contorno que cambia.

## Queda fuera

- El exterior guardado (0,0) (10,10) (10,0) (0,10) da una región de 25 m² de las dos que dibuja: es del núcleo y anterior a
  esta versión. El programa avisa de que se cruza.
- El final «review … and accept it» de dos rechazos de resistencias antiguas, aplazado por la propietaria (2026-12-26).

## Tests

`tests/test_self_contact_v1622.py`, 27 casos con una ventana. Con el código de 0.1.621 y el mismo núcleo fallan 23; los otros
cuatro fijan lo que no cambia. `tests/_runner.py` admite el caché de la comprobación, con su porqué.
