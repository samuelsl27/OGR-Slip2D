# OGR Slip2D v0.1.547

**El icono del programa.** OGR Slip2D no ponía icono de aplicación: la ventana, sus diálogos y la barra de tareas
enseñaban el de Qt o el de Python. Ahora lleva el de la suite (el mismo juego de iconos de la web y de OGR Data),
y Windows agrupa sus ventanas con identidad propia. Es el Lote 1 de la reevaluación de 2026-12, decidida por la
propietaria el 2026-12-06; no mueve ningún número.

## 0. Lo que se encontró

- **El juego de iconos ya existía**, en la carpeta de trabajo de la web (`Web/desarrollo/iconos/`): PNG de 16 a
  1024 px, el `.ico` de Windows, el `.icns`, el SVG maestro y versiones de 4096 px. Se copió **sin tocar** el
  origen, por indicación de la propietaria: los PNG de 16 a 512 px, el `.ico` y el SVG. El de 1024 y el de 4096 no
  hacen falta para una ventana; el `.icns` es de macOS y se dejará para el empaquetado si algún día lo hay.
- **Los tamaños pequeños son originales, no reducciones**: los de 16, 24 y 32 px están ajustados al píxel. Por eso
  el icono se construye con todos los PNG y Qt elige el más cercano, en vez de encoger el de 256 px.
- **OGR Data ya lo había resuelto** (su spec 036) y se ha calcado la disposición para que los dos programas se
  vean iguales en la barra de tareas: `app_icon()`, la identidad de Windows (`SetCurrentProcessExplicitAppUserModelID`)
  antes de la primera ventana, el icono en la aplicación **y** en la ventana principal, y los archivos declarados
  como datos del paquete.
- **El runner solo recoge tests dentro de una clase `Test…`**: la primera versión del test, con funciones sueltas,
  salió «Total: 0» sin error. Se envolvió en `TestAppIcon`.

## 1. Lo que cambia

- `ogr_gui/resources/app/`: `ogr-slip2d-{16,20,24,32,40,48,64,96,128,256,512}.png`, `ogr-slip2d.ico`,
  `ogr-slip2d.svg`.
- `ogr_gui/resources/app_icon.py` (nuevo): `app_icon()`, `icon_file()`, `set_windows_app_id()` (id
  `OpenGeoRock.OGRSlip2D`).
- `ogr_gui/__main__.py`: la identidad de Windows antes de crear la `QApplication` y `app.setWindowIcon(...)`, que
  heredan todas las ventanas y diálogos sin icono propio (Interpretar incluido).
- `ogr_gui/main_window.py`: `MainWindow` pone su propio icono, para que una ventana creada sin `main()` (un test,
  un script, el agente) también lo tenga.
- `pyproject.toml`: `[tool.setuptools.package-data]` con los PNG, el `.ico` y el SVG, para que una rueda o un
  instalador los lleven.
- `.gitattributes`: `*.ico binary`.
- Fuera del repositorio: `Slip2D/OGR-Slip2D.bat`, calcado de `Data/OGR-Data.bat`, abre el programa desde el árbol
  de trabajo con el `.venv` (que lo tiene en editable), así que la propietaria prueba siempre el código actual.

## 2. Tests

- `tests/test_app_icon_v1547.py` (nuevo, 5 casos): cada PNG existe y mide lo que dice su nombre (leído del archivo,
  no supuesto); el `.ico` y el SVG cargan; `app_icon()` ofrece todos los tamaños; una `MainWindow` lleva el icono;
  `pyproject.toml` declara los tres tipos de archivo. `set_windows_app_id()` no se llama en el test a propósito:
  cambia la identidad del proceso para el resto de su vida y nada podría restaurarla (regla 5).
- `tests/test_gui_spanish_v1318.py`: la primera suite entera salió con 2 fallos (7911 pasan): el censo de textos
  sin `tr()` leía como texto visible el nombre de archivo `ogr-slip2d-{}.png`. Se añadió a su tabla de excepciones,
  con su porqué («the file name of one size of the program icon, never shown»), como ya lo están las extensiones
  de los archivos que nombra un mensaje. El presupuesto sigue en 0.
- Suite entera con `--jobs 4`: **7913 pasan, 0 fallan, 2 omitidos**, sin fugas; la última serie en verde fue hace 21
  commits.

## 3. Lo que queda

Nada de esta versión. Es el Lote 1 de la reevaluación de 2026-12; el estado de los demás lotes vive fuera del
repositorio, en `referencias/Ejemplos/RS2_Verification Manuals/PROGRESO_REEVALUACION_2026-12.md`.
