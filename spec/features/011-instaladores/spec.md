# Spec 011 — Instaladores de Windows, macOS y Linux (release 0.1.549)

> Estado: **aprobada** (2026-12-08), en implementación. Decisiones de la propietaria del
> 2026-12-08: la release se llama **0.1.549**; instaladores **con asistente** «como en OGR-Data»
> para Windows (**`.exe` y `.msi`**), macOS (**`.pkg`**) y Linux (**`.deb` y `.rpm`**), todos
> instalables y **nada portátil**, con el logo del programa; Windows se compila y se prueba en este
> PC, macOS y Linux en GitHub Actions al subir la etiqueta; se puede instalar aquí WiX Toolset 7
> (aceptando su licencia, como OGR-Data: el proyecto no genera ingresos) y PyInstaller en un entorno
> de compilación aparte. Calca las specs 043–045 de OGR-Data (`../../Data/OGR-Data/spec/completed/`),
> que hicieron los instaladores de Windows; aquí se añaden los de macOS y Linux y se quita el portátil.

## Contexto y objetivo

Hoy OGR Slip2D solo se usa clonando el repositorio e instalando con pip: hace falta Python y saber
usarlo. No hay ninguna release con ejecutables. La reevaluación de diciembre de 2026 cierra con el
banco medido y las fichas abiertas descritas; es el momento de una release que se instale como
cualquier programa: asistente, menú de inicio o Aplicaciones, icono, desinstalación y `.ogr` que se
abren con doble clic.

## Usuarios / actores

- Geotécnico sin Python, en Windows, macOS o Linux, que quiere instalar el programa y usarlo.
- Administrador de sistemas (universidad, empresa) que lo despliega en silencio en muchos equipos.
- Quien cita el programa y necesita una versión fija.

## Historias de usuario

- H1: Como geotécnico quiero descargar el instalador de mi sistema, seguir un asistente en mi idioma
  y encontrar OGR Slip2D en el menú de inicio (Windows), en Aplicaciones (macOS) o en el menú de
  aplicaciones (Linux), con su icono.
- H2: Como geotécnico sin permisos de administrador en Windows quiero instalarlo solo para mí.
- H3: Como geotécnico quiero abrir un proyecto `.ogr` con doble clic.
- H4: Como administrador quiero instalarlo en silencio con las herramientas estándar de cada sistema.
- H5: Como usuario quiero actualizar a una versión nueva y desinstalar sin perder proyectos ni ajustes.

## Requisitos funcionales (EARS)

- **RF-1** (evento): CUANDO se suba a GitHub la etiqueta `v0.1.549` (o cualquier `vX.Y.Z`), EL SISTEMA
  compilará los cinco instaladores —`OGR-Slip2D-<versión>-windows-x64-setup.exe`,
  `OGR-Slip2D-<versión>-windows-x64.msi`, `OGR-Slip2D-<versión>-macos-arm64.pkg`,
  `ogr-slip2d_<versión>_amd64.deb` y `ogr-slip2d-<versión>-1.x86_64.rpm`— y creará la release de GitHub
  con los cinco y las notas de esa versión. No habrá archivo portátil (`.zip`, `.tar.gz`, `.dmg`,
  AppImage).
- **RF-2** (no deseado): SI la etiqueta no coincide con la versión que declara el paquete, ENTONCES EL
  SISTEMA no creará la release y lo dirá.
- **RF-3** (ubicuo): EL SISTEMA llevará en cada instalador y en el programa instalado el icono de la
  aplicación (`ogr_gui/resources/app/`, v0.1.547): asistente, accesos directos, entrada de
  desinstalación, Dock o barra de tareas, y los documentos `.ogr`.
- **RF-4** (ubicuo, Windows): EL SISTEMA preguntará en el asistente de los dos instaladores si se
  instala para todos los usuarios o solo para el actual; solo la primera opción pide permisos de
  administrador. El asistente sale en español si Windows está en español y en inglés en otro caso.
- **RF-5** (evento, Windows): CUANDO termine la instalación, EL SISTEMA habrá dejado el programa en la
  carpeta de programas del modo elegido, un acceso en el menú Inicio, una entrada en «Aplicaciones
  instaladas» con nombre, versión, autor e icono, y —solo si se marca, desmarcado por defecto— un
  acceso en el escritorio.
- **RF-6** (evento, macOS): CUANDO se abra el `.pkg`, EL SISTEMA mostrará el asistente del Instalador de
  macOS (bienvenida, licencia AGPL-3.0, destino, instalación) e instalará `OGR Slip2D.app` en
  `/Applications`, con su icono, y los `.ogr` asociados a la aplicación. El asistente y la aplicación
  pedirán el macOS que necesitan las bibliotecas incluidas (14.4 con Qt 6.12; `MACOS_MINIMUM` de
  `build.py`), y la firma *ad hoc* de la aplicación instalada estará entera (2026-12-25).
- **RF-7** (evento, Linux): CUANDO se instale el `.deb` (con `apt`/`dpkg` o el gestor gráfico de paquetes)
  o el `.rpm` (con `dnf`/`zypper`), EL SISTEMA dejará el programa en `/opt/ogr-slip2d`, la orden
  `ogr-slip2d` en `/usr/bin`, una entrada en el menú de aplicaciones (`.desktop`) con su icono en los
  tamaños de `hicolor`, y el tipo MIME de `.ogr` asociado al programa.
- **RF-8** (ubicuo): EL SISTEMA vinculará la extensión `.ogr` al programa instalado en los tres sistemas:
  nombre del tipo («OGR Slip2D project» / «Proyecto de OGR Slip2D»), icono del programa y apertura con
  doble clic.
- **RF-9** (evento): CUANDO el programa arranque con la ruta de un `.ogr` como argumento (o macOS se lo
  entregue con un evento de apertura de archivo), EL SISTEMA abrirá la ventana con ese proyecto
  cargado, como «Archivo > Abrir proyecto».
- **RF-10** (no deseado): SI el proyecto del argumento no existe o no se puede leer, ENTONCES EL SISTEMA
  abrirá la ventana vacía y dirá por qué (el mismo aviso que «Archivo > Abrir proyecto»).
- **RF-11** (evento): CUANDO se instale una versión más nueva sobre una instalada con el mismo tipo de
  instalador, EL SISTEMA la reemplazará sin dejar dos entradas.
- **RF-12** (no deseado, Windows): SI se intenta instalar una versión más antigua que la instalada,
  ENTONCES EL SISTEMA no instalará nada y dirá que ya hay una más nueva.
- **RF-13** (evento): CUANDO se desinstale (Windows: Aplicaciones instaladas; Linux: el gestor de
  paquetes; macOS: un desinstalador incluido, `uninstall.sh` dentro de la app y explicado en las notas,
  porque macOS no desinstala paquetes), EL SISTEMA quitará los archivos del programa, sus accesos, su
  entrada y el vínculo de `.ogr`, y conservará los ajustes y los proyectos del usuario.
- **RF-14** (estado): MIENTRAS se instale sin interfaz (Inno `/VERYSILENT`, `msiexec /qn`,
  `installer -pkg`, `apt-get install -y`, `dnf install -y`), EL SISTEMA no hará ninguna pregunta.
- **RF-15** (evento): CUANDO se ejecute el programa instalado con `--self-test`, EL SISTEMA resolverá sin
  pantalla ACADS 1(a) (Giam y Donald, 1989) con Bishop simplificado y la rejilla de
  `examples/api_acads.py`, comprobará que el factor crítico queda a menos del 1 % de la media publicada
  de los 33 programas (0,991), abrirá la ventana sin mostrarla y saldrá con código 0, o con otro código y
  el motivo.
- **RF-16** (ubicuo): EL SISTEMA comprobará cada instalador en su propio sistema antes de publicarlo:
  instalarlo en silencio, pasar RF-15 al programa instalado, comprobar el icono, el acceso y el vínculo de
  `.ogr`, actualizar sobre él (Windows) y desinstalarlo sin dejar sus archivos.
- **RF-17** (ubicuo): EL SISTEMA mostrará la licencia AGPL-3.0 en el asistente (Windows y macOS) e
  instalará junto al programa la licencia, los avisos de las bibliotecas incluidas (Qt y PySide6 LGPL-3,
  NumPy, SciPy, Matplotlib, Shapely, ReportLab, ezdxf, h5py…) y el README.
- **RF-18** (ubicuo): EL SISTEMA tendrá unas notas de la versión 0.1.549 (qué hace el programa, qué está
  verificado y contra qué, para qué usos es ya fiable, las limitaciones conocidas con el número de fichas
  abiertas, que los instaladores no están firmados y cómo abrirlos la primera vez en cada sistema) y una
  sección de descargas e instalación en los dos README.

## Requisitos no funcionales

- Sin cambios en el cálculo. La autocomprobación (RF-15) compara con un valor publicado (regla 1).
- Herramientas de compilación, no dependencias del programa: PyInstaller (GPL-2.0 con excepción de
  distribución), Inno Setup 6, WiX Toolset 7.0.1 (licencia aceptada por la propietaria, el proyecto no
  genera ingresos), `pkgbuild`/`productbuild` de macOS y `dpkg-deb`/`rpmbuild` de Linux. Se instalan en un
  entorno de compilación aparte (`packaging/.venv-build`, sin versionar); el `.venv` de desarrollo no se toca.
- Sin telemetría ni llamadas de red en los instaladores ni en el programa.
- Todo texto nuevo de la ventana pasa por `tr()` con su español (regla 2).
- Los instaladores **no están firmados** (sin certificado de Microsoft ni de Apple): SmartScreen y
  Gatekeeper avisarán; las notas dicen cómo abrirlos.
- macOS 14.4 o posterior, Apple Silicon (arm64); se construye en el runner `macos-15`. Linux: x86_64; el paquete se construye en
  `ubuntu-22.04` para que la glibc valga en distribuciones algo más viejas.

## UX

- U4 (convenciones de la plataforma): el asistente y la desinstalación de cada sistema; nada inventado.
- U15 (transparencia): el asistente dice qué modo pide administrador; las notas y el README dicen que no
  están firmados y qué aviso saldrá.
- Patrones prohibidos: nada marcado por defecto que no se haya pedido (acceso en el escritorio desmarcado).

## Casos límite

- El programa abierto mientras se actualiza o desinstala: el instalador de Windows pide cerrarlo.
- `.exe` y `.msi` a la vez: dos entradas; las notas dicen que se use uno.
- Ruta de proyecto con espacios, acentos y «ñ», abierta con doble clic.
- Doble clic en otro `.ogr` con el programa abierto: se abre en otra ventana (un proceso por proyecto).
- Linux sin entorno gráfico (servidor): el paquete se instala; `ogr-slip2d --self-test` funciona sin pantalla.

## Fuera de alcance

- Firmar o notarizar los instaladores.
- Intel en macOS y ARM en Linux y Windows.
- El servidor MCP y la línea de órdenes dentro de los instaladores (siguen por pip; el MCP necesita el
  entorno de Python para `python_exec`). Se puede añadir en otra versión.
- Actualización automática o aviso de versión nueva; instancia única.
- Publicar en tiendas o repositorios (winget, Homebrew, Flathub, PPA).

## Criterios de finalización

- Todos los RF con su test o su comprobación en verde; la suite entera `--jobs 4` en verde (y en serie si
  el runner lo pide).
- `.exe` y `.msi` compilados, instalados, comprobados, actualizados y desinstalados en este PC.
- El workflow de release compila y comprueba los cinco en GitHub Actions (primero a mano, sin publicar).
- La propietaria aprueba las notas antes de subir la etiqueta.

## Dudas abiertas

Ninguna: resueltas por la propietaria el 2026-12-08.
