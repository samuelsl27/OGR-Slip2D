# OGR Slip2D v0.1.549

**First release with installers.** / **Primera versión con instaladores.**

## Release notes

OGR Slip2D is a desktop program for **slope stability by limit equilibrium**
(ten methods, seven searches, circular and non-circular surfaces), with
**finite-element groundwater** (steady and transient, saturated and
unsaturated) and **probabilistic analysis**, in Spanish and English. Free
software under the AGPL-3.0-or-later.

### Download

| System | File |
|---|---|
| Windows 10/11, x64 — wizard | `OGR-Slip2D-0.1.549-windows-x64-setup.exe` |
| Windows 10/11, x64 — deployment | `OGR-Slip2D-0.1.549-windows-x64.msi` |
| macOS 12+, Apple Silicon | `OGR-Slip2D-0.1.549-macos-arm64.pkg` |
| Debian, Ubuntu, x86_64 | `ogr-slip2d_0.1.549_amd64.deb` |
| Fedora, RHEL, openSUSE, x86_64 | `ogr-slip2d-0.1.549-1.x86_64.rpm` |

Every installer has a wizard or uses the system's package manager, puts the
program in the menu with its icon and opens `.ogr` projects with a double
click. On Windows, "Only for me" needs no administrator rights; use the
`.exe` or the `.msi`, not both.

**Not signed.** The first time, Windows SmartScreen may say "Windows protected
your PC" (*More info* → *Run anyway*); macOS may refuse the package (System
Settings → Privacy & Security → *Open Anyway*). Uninstall on Windows from
*Settings → Apps*, on Linux with `apt remove ogr-slip2d` / `dnf remove
ogr-slip2d`, on macOS with
`sudo "/Applications/OGR Slip2D.app/Contents/Resources/uninstall.sh"`. Your
projects and settings stay.

### What is verified

- Each method against a published case (all ten within 0.7 %), the two Corps
  of Engineers methods slice by slice against USACE EM 1110-2-1902, the search
  against ACADS 1(a) (0.987 against the mean of 33 programs, 0.991), the
  seepage solver against closed forms (Darcy, layered media, erfc).
- The whole program, row by row, against public verification banks
  (0.1.548): limit equilibrium **318 OK** of 566 rows, 57 to review, 29
  discrepancies; groundwater 117 OK, 26 to review, 13 discrepancies; the
  hand calculations OK. Every disagreement has a ticket with its evidence.
- Each installer is installed, checked (`--self-test`: ACADS 1(a) within 1 %),
  upgraded and uninstalled on its own system before it is published.

**Reliable today** for circular and non-circular limit-equilibrium analysis
of soil and rock slopes with the common methods, water by water table,
piezometric lines, *ru* or finite-element seepage, supports and loads.
**Known limitations**: 48 open tickets, among them deep mechanisms the block
search can miss, some reinforced and anisotropic models 1–3 % from the
reference, and interface defects (undo after a dialog step, a typed "1.2" on a
Spanish system, focus objects not drawn, flipped image export, blank print
preview). There is no warranty: check the results against an independent
calculation before basing a design on them.

The MCP server for AI agents and the command line are not in the installers:
install them from the source code (`pip install -e ".[mcp]"`).

### Notas de la versión

OGR Slip2D es un programa de escritorio de **estabilidad de taludes por
equilibrio límite** (diez métodos, siete búsquedas, superficies circulares y
no circulares), con **flujo subterráneo por elementos finitos** (permanente y
transitorio, saturado y no saturado) y **análisis probabilístico**, en español
e inglés. Software libre con licencia AGPL-3.0-or-later.

Los cinco instaladores de la tabla de arriba tienen asistente o usan el gestor
de paquetes del sistema, dejan el programa en el menú con su icono y abren los
proyectos `.ogr` con doble clic. En Windows, «Solo para mí» no pide permisos
de administrador; usa el `.exe` o el `.msi`, no los dos. **No están
firmados**: la primera vez SmartScreen puede decir «Windows protegió su PC»
(*Más información* → *Ejecutar de todas formas*) y macOS puede negarse a abrir
el paquete (Ajustes del Sistema → Privacidad y seguridad → *Abrir
igualmente*). Al desinstalar se conservan tus proyectos y ajustes.

**Verificado**: cada método contra un caso publicado; la búsqueda contra
ACADS 1(a); la filtración contra soluciones cerradas; el programa entero
contra bancos públicos de verificación (equilibrio límite 318 OK de 566
filas, 29 discrepancias; agua 117 OK, 13 discrepancias); y cada instalador,
instalado y comprobado en su sistema antes de publicarse. **Fiable hoy** para
el equilibrio límite circular y no circular de taludes en suelo y roca con los
métodos habituales. **Limitaciones conocidas**: 48 fichas abiertas, con su
evidencia. No hay garantía: contrasta los resultados con un cálculo
independiente antes de basar un diseño en ellos.

---

## 0. Lo que se encontró

- **El `.msi` no deja la asociación de `.ogr` en este PC, y no es el paquete.**
  `check_installers.py --scope user` pasa entero con el `.exe` (instalar,
  autocomprobación, doble clic en un `.ogr` de una carpeta con «ñ», reinstalar
  encima, rechazo de una versión más antigua, desinstalar sin dejar nada y con
  los ajustes intactos). Con el `.msi`, justo después, falla en `.ogr →
  OGRSlip2D.Project`. El registro de Windows Installer dice que escribió las
  seis claves (`RegAddValue`), pero no están en `HKCU\Software\Classes` ni en
  ninguna otra colmena (búsqueda en HKCU, HKLM y HKU). Lo que se descartó, en
  orden:
  - **No es el paquete**: sus tablas `Registry` y `Component` son las del `.msi`
    de OGR Data 0.1.2 cambiando los nombres, y ese `.msi`, instalado aquí para
    el usuario a la misma hora, deja su asociación.
  - **No es la transformada al español**: el `.msi` español puro falla igual.
  - **No es el servicio de Windows Installer**: falla igual con el servicio
    recién arrancado (estaba parado).
  - **Es el nombre**: una variante con extensión `.ogrx` deja `.ogrx` pero no
    `OGRSlip2D.Project`; otra con todos los nombres nuevos (`.ogrq`,
    `OGRSlip2DQ.Project`) los deja todos. Lo que no se deja escribir son
    exactamente los nombres que el shell de este PC ya conoce: `.ogr` tiene
    historial de «Abrir con» (`python.exe`) y un aviso de asociación para
    `OGRSlip2D.Project`, y el controlador de protección de asociaciones de
    Windows (UCPD) está en marcha. La causa exacta no está demostrada.
  - El resto de las comprobaciones del `.msi` se pasó aquí sin la asociación
    ni el doble clic (instalar, español, autocomprobación, actualizar a una
    versión más nueva, rechazar la antigua, desinstalar sin dejar nada y con los
    ajustes intactos). La comprobación entera, en los dos modos, la hace el
    flujo `release` en una máquina limpia.
- **La desinstalación del `.exe` dejaba vacía `.ogr\OpenWithProgids`.** Inno
  borra el valor (`uninsdeletevalue`) pero no la clave. Ahora las dos claves
  de `.ogr` llevan también `uninsdeletekeyifempty`. El instalador de OGR Data
  tiene la misma forma; queda por decírselo a su sesión.
- **Las capturas en inglés salían con «20,5 kN/m³».** Los campos numéricos
  toman la configuración regional del sistema aunque la interfaz esté en
  inglés: la familia de D511. Las capturas del README se hicieron con la
  configuración regional del idioma de cada README. En el programa no se tocó
  nada.
- **El ejecutable congelado arrancó a la primera con su pool de procesos.**
  `ogr_slip2d/processes.py` ya dejaba a `multiprocessing` elegir el ejecutable
  cuando el programa está congelado, y `main()` ya llamaba a
  `freeze_support()` antes de nada. La autocomprobación lo demuestra: la
  rejilla de ACADS 1(a) abre el pool.
- **La única llamada a `python -m` desde el programa** es el trabajo en segundo
  plano de `ogr_api.jobs` (`<ejecutable> -m ogr_api.jobs.worker <carpeta>`).
  Congelado no hay `-m`, así que `packaging/launcher.py` reconoce esa llamada y
  ejecuta el módulo del trabajador.

## 1. Qué cambia en el programa

- **`ogr-slip2d PROYECTO.ogr`** abre ese proyecto: es lo que hace un doble clic
  en un `.ogr` (RF-9). El argumento es el primero que no es una opción (las de
  Qt con valor se saltan). Si el archivo no existe, queda el proyecto nuevo y
  la barra de estado lo dice: «No se encuentra {0}: queda abierto un proyecto
  nuevo.» (RF-10, `tr()` con su español). Si hay cambios sin guardar, se
  pregunta como en Abrir. `MainWindow.open_from_command_line`.
- **macOS**: un filtro de eventos lleva el `QFileOpenEvent` del Finder a la
  misma función (RF-9).
- **`ogr-slip2d --self-test INFORME.json`** (`ogr_gui/selftest.py`): sin
  pantalla, ACADS 1(a) con Bishop y la rejilla del enunciado debe quedar a
  menos del 1 % de 0,991 (media de 33 programas, Giam y Donald 1989); los
  iconos y la fuente de iconos de la barra; matplotlib, reportlab, ezdxf, h5py
  y shapely haciendo su trabajo más pequeño en memoria; el catálogo español de
  Qt y la ventana. Escribe un JSON y sale con 0 o 1 (RF-15). El plan decía
  `ogr_api`; se usa el motor directamente, como el test de ACADS, porque
  `ogr_api` lanza el cálculo como `python -m` en otro proceso y lo que hay que
  probar es el ejecutable congelado.
- **Linux**: `setDesktopFileName("org.opengeorock.slip2d")`, para que el
  escritorio case la ventana con su entrada de menú y su icono.

## 2. Los instaladores (spec 011)

Calcados de OGR Data (specs 043–045), sin portátil y con macOS y Linux:
`packaging/build.py` (congela con PyInstaller en carpeta, autocomprueba fuera
del árbol de fuentes y construye los del sistema), `ogr-slip2d.spec`,
`launcher.py`, `check_installers.py`, `README.txt`,
`THIRD-PARTY-NOTICES.md`; `windows/` (Inno Setup 6 y WiX 7.0.1 con la
transformada española, imágenes del asistente con el icono); `macos/`
(`productbuild` con bienvenida, licencia y fondo, `.app` no reubicable,
`uninstall.sh`, tipo `.ogr` exportado); `linux/` (`.desktop`, tipo MIME,
iconos `hicolor`, `postinst`/`postrm`, `.spec` del `.rpm`); y
`.github/workflows/release.yml` (Windows en los dos modos, macOS, `.deb` en
Ubuntu 22.04 y `.rpm` en un contenedor Fedora; publica solo con etiqueta).
Identificadores fijos nuevos: `AppId` de Inno `2CC28338-…`, `UpgradeCode` del
`.msi` `EF18FEA5-…`.

PyInstaller va en el extra `build` y en `packaging/.venv-build`, aparte del
`.venv` de desarrollo. El programa congelado ocupa 289 MB en Windows; el
`setup.exe`, 83 MB; el `.msi`, 95 MB.

## 3. README

README.md y README.es.md rehechos: descargas e instalación, cifras
comprobadas en el código (10 métodos, 7 búsquedas, 23 modelos de resistencia,
9 tipos de soporte; decía 18, 6 y 7), tabla de validación con el balance de la
reevaluación, dónde es fiable y sus limitaciones, y capturas nuevas (inglés y
español, `docs/images/` y `docs/images/es/`). Se quitan Open WebUI y `mcpo` de
la lista de clientes probados: en la reevaluación solo se probaron Claude
Code, Claude Desktop y LM Studio.

## 4. Pruebas

- `tests/test_installers_v1549.py`, 15 casos: argumento de archivo, archivo
  que falta, su español, evento de macOS, autocomprobación contra 0,991,
  `--check-tag`, los cinco nombres, los iconos del ejecutable y la coherencia
  del tipo `.ogr`, el ProgId y los identificadores fijos entre Inno, WiX,
  freedesktop, el plist y el comprobador.
- Congelado en este PC: `--self-test` pasa (Bishop 0,9865, a 0,45 % de 0,991).
- `check_installers.py --scope user`: el `.exe`, entero; el `.msi`, todo menos
  la asociación (arriba).
- Suite entera `--jobs 4`: 7934 casos, 7932 pasan, 2 omitidos, 0 fallos, sin fugas, en 9 min 46 s. La primera corrida dio 4 fallos y 2 fugas de los archivos nuevos (la autocomprobación cambiaba el backend de matplotlib; dos censos de textos y el de acciones de CI no conocían el informe JSON ni las acciones de artefactos): corregidos, con su motivo en cada excepción.

- Primera ejecución a mano del flujo `release` (sin publicar): Windows pasa
  entero en los dos modos, **con la asociación de `.ogr` del `.msi`** en una
  máquina limpia (lo que en este PC no se pudo comprobar). El `.deb` se
  instala con todos sus archivos, pero la comprobación preguntaba el tipo a
  `xdg-mime`, que sin entorno de escritorio mira el contenido (JSON) y no el
  nombre: ahora se lee de las bases que reconstruye `postinst` (`globs2` y
  `mimeinfo.cache`), y el `.rpm` pide `desktop-file-utils` como el `.deb`.
  macOS no llegó a tener máquina (falta de capacidad de GitHub).
- Segunda ejecución: Ubuntu y Windows en verde. macOS construye el `.pkg`, lo
  instala con su versión, su identificador, su icono y el tipo `.ogr`
  declarado, pero Launch Services aún no lo listaba: en una máquina sin sesión
  de usuario nadie ha mirado `/Applications`. La comprobación registra la
  aplicación como lo hace el Finder (`lsregister -f`) y entonces exige que
  Launch Services acepte el tipo.
- Tercera ejecución: macOS, Windows y Ubuntu en verde. El `.rpm`, en el
  contenedor Fedora, no dejó la licencia: la imagen instala con
  `tsflags=nodocs`, que se salta la documentación, y rpm trata como tal todo
  lo que hay bajo `/usr/share/doc` aunque no lleve `%doc` (la cuarta
  ejecución lo demostró). La licencia, los avisos y el README van ahora
  también junto al programa, en `/opt/ogr-slip2d/`, como en Windows; la
  copia de `/usr/share/doc` se queda por convención.

- Quinta ejecución ([48112322247](https://github.com/samuelsl27/OGR-Slip2D/actions/runs/48112322247)):
  **los cinco instaladores, construidos, instalados, comprobados y
  desinstalados en su sistema**: Windows en los dos modos (todos los
  usuarios y el actual), macOS 15 en Apple Silicon, el `.deb` en Ubuntu
  22.04 y el `.rpm` en Fedora. La integración continua de la 0.1.549, en
  verde.

## 5. Qué falta por probar

- Los instaladores no están firmados: el aviso de SmartScreen y de
  Gatekeeper la primera vez, que no se puede comprobar sin una persona
  delante.
- La asociación de `.ogr` del `.msi` en un PC con historial previo de `.ogr`
  (este): ver la sección 0.

## 6. Corrección (2026-12-25)

El `.pkg` de esta versión necesita **macOS 14.4**, no 12: lleva Qt 6.12.1. El asistente deja instalarlo en un macOS
anterior, donde Qt no lo admite. Además, la firma *ad hoc* de la aplicación no se verifica, porque la licencia, los
avisos, el README y `uninstall.sh` se añadieron después de firmar. Las dos cosas están corregidas en `packaging/` para
el próximo instalador; la evidencia, en la spec 011 (T12).
