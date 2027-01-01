# v0.1.651 — dos mensajes que se leían mal

## Qué se encontró

- *Optimizar superficies*, cuando el recorrido no evalúa nada, juntaba dos frases sin punto: «…0 aceptadas El recorrido no evaluó…»
  (D574).
- Cuando el sistema no deja guardar o abrir, el motivo salía en inglés y con la ruta como la escribe Python, con las barras dobladas, dentro
  de un marco en castellano: «No se pudo guardar el proyecto: [Errno 13] Permission denied: 'C:\\Users…'».

## Qué cambia

- Un punto entre las dos frases. El resumen no se toca, porque lo lee también el agente.
- `error_text` tiene texto propio para lo que el sistema rechaza más a menudo: sin permiso, abierto en otro programa, es una carpeta, no
  existe el archivo o su carpeta, disco lleno. La ruta va como se escribe. Lo ganan todos los que ya lo usaban: abrir, guardar, DXF,
  informe, imagen y exportaciones.
- Windows da el mismo código sin permiso y con el archivo abierto en otro programa, así que ese mensaje nombra las dos posibilidades. Solo al
  renombrar se distingue, y entonces lo dice.
- Un código que no está en la lista sigue saliendo con el texto del sistema. Lo que recibe el agente no cambia.

El error de una expresión de usuario (0.1.650) lleva ahora el de Python en `__cause__`: el censo de excepciones de `test_edit_messages_v1434`
señalaba el atributo propio. Aquella versión se publicó sin correr ese censo.

## Tests

- `tests/test_system_errors_v1651.py`: los mensajes en los dos idiomas, tres de ellos con errores que da el sistema de verdad; un código no
  previsto, un rechazo del núcleo y `project_save` del agente, como estaban; y las dos frases de Optimizar.
