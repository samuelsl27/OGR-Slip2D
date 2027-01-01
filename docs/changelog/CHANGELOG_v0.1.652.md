# v0.1.652 — lo que dijo la suite entera de 0.1.647 a 0.1.651

La suite entera se corrió una vez, sobre 0.1.651, y falló en dos tests. Ninguna de las cinco versiones los había corrido: no llevan el
nombre de lo que cambiaba.

- El motivo por el que las isolíneas no se ofrecen con el factor (0.1.649, D572) trataba de usted: «elija uno en Opciones de contorno».
  Ahora dice «elige», como el resto del programa.
- Siete tests nuevos usan un resultado que otro archivo de tests calcula y guarda. Revisados uno a uno: abren una ventana propia, solo leen,
  o devuelven lo que cambian en un `finally`. Quedan en la lista de `test_shared_test_caches_v1378`, cada uno con su motivo.

Ningún número cambia.

## Para la próxima vez

Un cambio de textos pide `test_voice_and_terms_v1325`; una excepción con atributos, `test_edit_messages_v1434`; un test que importa de otro,
`test_shared_test_caches_v1378`. Los tres tardan segundos.
