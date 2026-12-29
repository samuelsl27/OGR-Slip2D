# v0.1.627 — Las pantallas al 125 % tienen test, y la guía MCP dice qué clientes se han probado (D531, D534)

El programa no cambia: tests y documentación.

## Qué se encontró

- **Dos pruebas a mano llevaban pendientes desde diciembre porque pedían cambiar la escala de Windows** (D352, la tabla de
  puntos de *Definir materiales*; D363, Interpretar con dos pantallas de distinta escala). No hace falta: Qt admite la suya
  por proceso.
- **La receta evidente no valía.** `QT_SCALE_FACTOR=1.25` multiplica la escala del sistema en vez de sustituirla: en un
  equipo al 150 % da 187,5 %. La que sustituye es `QT_SCREEN_SCALE_FACTORS`, con un factor por pantalla; con uno solo
  cambia la primera.
- **La plataforma sin pantalla de Qt admite varias pantallas con su propia densidad**, desde un archivo. Así los dos casos
  se comprueban en cada corrida, y no solo donde haya dos monitores.
- **La guía del servidor MCP daba por buenos clientes que nadie había probado**, y uno de sus avisos había caducado: desde
  la 0.0.23, `mcpo` ya pide él mismo la versión del SDK que necesita.
- **Decía 74 herramientas y son 75** desde v0.1.465.

## Qué cambia

- `tests/test_screen_scale_v1627.py`: *Definir materiales* en 1920 × 1080 al 125 %, e Interpretar en dos pantallas, al
  100 % y al 125 %.
- `docs/mcp/clientes.md` abre con una tabla: qué cliente se ha probado, con qué versión y cuándo. Open WebUI 0.14.3 y `mcpo`
  0.0.23 se probaron el 2026-12-29: los dos dan los factores de la llamada directa (Bishop 1,091433). Open WebUI ha
  cambiado el nombre del menú donde se añade la conexión.

## Queda fuera

- BionicGPT, sin probar; la guía lo dice. ChatGPT, que necesita una cuenta.
- Al preparar las pruebas a mano se vieron dos mensajes mal compuestos: Optimizar junta dos frases sin punto, y el error de
  no poder guardar enseña el texto del sistema en inglés (D574, abierta).

## Tests

7 casos nuevos. Fallan si la tabla pierde su mínimo de filas y si Interpretar deja de colocarse en la pantalla de la ventana
principal (comprobado con los dos mutantes).
