<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

<div align="center">

# OGR Slip2D

### parte de la suite **OpenGeoRock**

**Software geotécnico de código abierto, construido a la vista de todos.**

Estabilidad de taludes por equilibrio límite, flujo subterráneo por
elementos finitos y análisis probabilístico — en Python, legible, testeado y
libre.

[![versión](https://img.shields.io/badge/versi%C3%B3n-0.1.549-blue)](#descargar-e-instalar)
[![tests](https://img.shields.io/badge/tests-7934%20passing-brightgreen)](#tests)
[![licencia](https://img.shields.io/badge/licencia-AGPL--3.0--or--later-blue)](LICENSE)
[![sistemas](https://img.shields.io/badge/Windows%20%C2%B7%20macOS%20%C2%B7%20Linux-instaladores-informational)](#descargar-e-instalar)

**Español** · [English](README.md)

[opengeorock.org](https://opengeorock.org) ·
[Descargar](#descargar-e-instalar) ·
[Validación](#validación) ·
[Contribuir](CONTRIBUTING.md) ·
[Empezar en VS Code](docs/EMPEZAR_EN_VSCODE.md) ·
[Licencia](#licencia)

<img src="docs/images/hero-analysis.png" alt="Búsqueda en malla sobre un talud: el color de cada centro es su menor factor de seguridad, el círculo crítico en rojo entre los candidatos en verde" width="820">

</div>

---

## Por qué existe

Casi todo el software del que depende un ingeniero geotécnico es cerrado,
caro y opaco — una caja negra en el centro de decisiones sobre presas,
taludes, túneles y cimentaciones. Cuando un factor de seguridad sale 1,32,
no se puede leer por qué.

OpenGeoRock reconstruye esas herramientas a la vista de todos: un núcleo de
cálculo en Python, una interfaz de escritorio y una batería de tests que
cualquiera puede revisar. **Cada método se comprueba contra un caso
publicado**, y el programa entero se mide contra bancos públicos de
verificación, con cada desacuerdo apuntado. Los resultados se pueden
comprobar en vez de creérselos.

---

## Descargar e instalar

Los instaladores de los tres sistemas están en la
[página de versiones](https://github.com/samuelsl27/OGR-Slip2D/releases). Cada
uno tiene su asistente, deja OGR Slip2D en el menú del sistema con su icono y
abre los proyectos `.ogr` con doble clic. Nada que descomprimir y sin
necesidad de Python.

| Sistema | Archivo | Cómo |
|---|---|---|
| Windows 10/11 (x64) | `OGR-Slip2D-0.1.549-windows-x64-setup.exe` | Asistente en español o inglés (el idioma de Windows). «Solo para mí» no pide permisos de administrador. |
| Windows, despliegue | `OGR-Slip2D-0.1.549-windows-x64.msi` | `msiexec /i … /qn` para todos los usuarios; con `MSIINSTALLPERUSER=1`, para el actual. Usa el `.exe` o el `.msi`, no los dos. |
| macOS 14.4+ (Apple Silicon) | `OGR-Slip2D-0.1.549-macos-arm64.pkg` | El Instalador de macOS; la aplicación queda en Aplicaciones. |
| Debian, Ubuntu (x86_64) | `ogr-slip2d_0.1.549_amd64.deb` | `sudo apt install ./ogr-slip2d_0.1.549_amd64.deb` |
| Fedora, RHEL, openSUSE (x86_64) | `ogr-slip2d-0.1.549-1.x86_64.rpm` | `sudo dnf install ./ogr-slip2d-0.1.549-1.x86_64.rpm` |

**Los instaladores no están firmados.** La primera vez, Windows SmartScreen
puede decir «Windows protegió su PC» (elige *Más información* → *Ejecutar de
todas formas*), y macOS puede negarse a abrir el paquete (Ajustes del Sistema →
Privacidad y seguridad → *Abrir igualmente*).

Al desinstalar se conservan tus proyectos y tus ajustes: en Windows desde
*Configuración → Aplicaciones*, en Linux con `apt remove ogr-slip2d` o
`dnf remove ogr-slip2d`, y en macOS con
`sudo "/Applications/OGR Slip2D.app/Contents/Resources/uninstall.sh"` (macOS no
tiene desinstalador propio).

Cada copia instalada se puede comprobar a sí misma: `ogr-slip2d --self-test
informe.json` (en Windows, `"OGR Slip2D.exe" --self-test informe.json`)
resuelve sin ventana el problema 1(a) de ACADS y lo compara con la media
publicada de 33 programas.

Los instaladores llevan el programa y su ventana. El **servidor MCP** para
agentes de IA y la **línea de órdenes** se instalan desde el código fuente
(más abajo).

---

## Qué hace OGR Slip2D

![La ventana de modelado: geometría, rejilla de búsqueda coloreada por factor de seguridad, el círculo crítico y la tabla de resultados](docs/images/es/01-modeler.png)

### Equilibrio límite

**Diez métodos**: ordinario/Fellenius, Bishop simplificado, Janbu simplificado
y corregido, Spencer, GLE/Morgenstern-Price, Lowe-Karafiath, Cuerpo de
Ingenieros n.º 1 y n.º 2, y Sarma con dovelas no verticales.

**Siete búsquedas** — malla, talud, autorrefinado, bloques, trayectoria,
recocido simulado y enjambre de partículas — de superficies **circulares y no
circulares**, con superficies compuestas, límites del talud, optimización por
paseo aleatorio y **búsqueda con foco** por ventana, línea, punto o tangente,
que descarta círculos *antes* de evaluarlos.

**23 modelos de resistencia**: Mohr-Coulomb, sin drenaje (constante, según la
profundidad desde una capa o una cota, según la distancia al talud),
Hoek-Brown y Hoek-Brown generalizado, curva potencial, hiperbólico,
Barton-Bandis, razón de tensión vertical, drenado-no drenado, SHANSEP,
anisótropo lineal y generalizado, Snowden, funciones tangencial-normal,
escalonada, discreta y c-φ, resistencia infinita y sin resistencia.

**Nueve tipos de soporte** (anclajes de extremo y anclajes inyectados, bulones
de suelo, geosintéticos, pilotes y micropilotes, anclajes helicoidales, muros
por la fuerza de empuje, definido por el usuario), cargas repartidas y
lineales, sismo pseudoestático y registros sísmicos, grietas de tracción y
coeficientes parciales del **Eurocódigo 7** (DA1-C1, DA1-C2, DA2, DA3).

<img src="docs/images/es/03-materials.png" alt="Diálogo de materiales: peso específico, tipo de resistencia y parámetros de agua" width="620">

### Agua subterránea por elementos finitos

- **Malla de triángulos T3** sobre las regiones de material, conforme en las
  interfaces.
- **Régimen permanente saturado** con tensor de permeabilidad anisótropo por
  material; **flujo no saturado** con seis funciones de permeabilidad
  (simple, Brooks-Corey, Fredlund-Xing, Gardner, van Genuchten, definida por
  el usuario).
- **Superficie freática y caras de rezume** por conmutación nodal.
- **Análisis transitorio** por etapas (forma mixta de la ecuación de
  Richards) con **factor de seguridad por etapa**: un desembalse rápido se
  convierte en una historia de estabilidad.
- Presiones interpoladas en las bases de las dovelas, con la succión por la
  envolvente de Mohr-Coulomb extendida.

### Probabilístico y sensibilidad

Siete distribuciones con truncamiento relativo, muestreo de Monte Carlo y por
hipercubo latino, correlación cohesión–rozamiento, análisis de Mínimo Global y
de Talud Completo, probabilidad de rotura, índice de fiabilidad, gráficas de
convergencia y barridos de sensibilidad ordenados por influencia.

### Interpretación de resultados

![La ventana de interpretación: leyenda de factores de seguridad, la superficie crítica, el resumen, las superficies ordenadas por factor de seguridad y los datos de dovela](docs/images/es/02-interpret.png)

Contornos de la búsqueda, superficies ordenadas por factor de seguridad,
datos de dovela, diagramas de cuerpo libre y de fuerzas, consultas a lo largo
de líneas, gráficas, informes en PDF y exportación a DXF.

### Y además

Retroanálisis de la fuerza de los soportes, calculadora de parámetros de
Hoek-Brown, importación y exportación **DXF** con limpieza de la geometría,
capa de anotaciones, deshacer y rehacer, un terminal de Python integrado y la
interfaz en **español e inglés**.

### Manejado por un agente de IA (MCP)

Un **servidor MCP** permite a un agente de IA montar un modelo, calcularlo,
leer los resultados y ver una imagen de ellos: una herramienta por operación,
por stdio o por HTTP con token. Si el programa está abierto, el agente
trabaja en *su* ventana y cada cambio se ve y se puede deshacer. Se ha usado
desde Claude Code, Claude Desktop, LM Studio y Open WebUI. Se instala desde el código
fuente con el extra `[mcp]` y se lanza con `ogr-slip2d-mcp`; la puesta en
marcha con cada cliente, la seguridad y la lista de herramientas están en
[docs/mcp/](docs/mcp/README.md).

---

## Validación

### Cada método contra un caso publicado

Los tests comparan los números con **referencias externas e identidades
analíticas**, nunca con capturas de su propia salida — una captura consagra
el fallo que haya.

| Qué | Referencia | Resultado |
|---|---|---|
| Los diez métodos de equilibrio límite | factor de seguridad publicado de cada caso de referencia | todos a menos del 0,7 % |
| Cuerpo de Ingenieros n.º 1 y n.º 2 | USACE EM 1110-2-1902, apéndice G, dovela a dovela | −0,5 % |
| Búsqueda en malla y de talud | ACADS 1(a), media de 33 programas (Giam y Donald, 1989) | 0,987 frente a 0,991 |
| Filtración confinada | solución cerrada de Darcy | 0,000 % |
| Medios estratificados | medias armónica y aritmética | 0,000 % |
| Transitorio | respuesta escalón erfc | 0,11 % |
| Transitorio a tiempo largo | debe reproducir el permanente | 0,0000 m |
| Retroanálisis | activa = pasiva con FS = 1 | identidad exacta |
| Hoek-Brown | GSI = 100, D = 0 → mb = mi, s = 1, a = 0,5 | exacto |
| DXF de ida y vuelta | misma área, vértices sobre los originales | < 1e-6 |

### Contra bancos públicos de verificación

La versión 0.1.548 se ha medido, fila a fila, contra los manuales de
verificación de un programa comercial de taludes (sus problemas publicados,
cada uno con su fuente original: Duncan y Wright, el EM 1110-2-1902, ACADS,
Hoek y Bray…) y contra los manuales de ingeniería de taludes de un segundo
programa comercial. En cada problema el modelo se monta desde el texto, se
coteja con la figura, se calcula y el veredicto se apunta con su motivo.

| Banco | Filas | OK | Revisar | Discrepancia | No reproducible / no comparable | Otras |
|---|---|---|---|---|---|---|
| Equilibrio límite (manual 02) | 566 | **318** | 57 | 29 | 91 | 41 no concluyentes (búsqueda aleatoria), 13 mecanismo no reproducido, 6 erratas del manual, 11 omitidas o sin dato |
| Sarma (manual 03) | 13 | 1 | 3 | 7 | 2 | — |
| Probabilístico (manual 04) | 12 | 8 | — | — | 4 omitidas (función aún no disponible) | — |
| Agua subterránea (manual 05) | 156 con cifra | 117 | 26 | 13 | — | 210 filas sin cifra publicada |
| Cálculos a mano (06, 07) | — | todos OK | — | — | — | — |
| Manuales del segundo programa | 36 | 12 | 11 | 7 | 3 | 3 no concluyentes |

«Revisar» quiere decir a unos pocos por ciento, pero sin explicar hasta la última
cifra; «discrepancia», que la diferencia es real, y cada una tiene su ficha
abierta. Frente a la medida completa anterior (0.1.160), el banco de
equilibrio límite pasó de 258 a 318 OK y de 64 a 29 discrepancias.

### Dónde es fiable y dónde todavía no

Es fiable hoy para el **análisis por equilibrio límite, circular y no
circular, de taludes en suelo y roca** con los métodos habituales (Bishop,
Spencer, Morgenstern-Price, Janbu), agua por nivel freático, líneas
piezométricas, *ru* o filtración por elementos finitos, soportes y cargas: es
donde los bancos coinciden.

**Limitaciones conocidas**: tras la reevaluación de diciembre de 2026 quedan 48
fichas abiertas, cada una con su evidencia y un plan escrito para resolverla.
En el motor: la búsqueda de bloques puede no llegar a un mecanismo profundo,
algunos modelos con refuerzo o anisotropía quedan a un 1–3 % de la referencia,
y el Cuerpo de Ingenieros n.º 2 se separa un 1,7 % de ella sobre la misma
superficie. En la interfaz: deshacer un paso de un diálogo puede romper el
deshacer de los anteriores, con el sistema en español «1.2» se lee como 12,
los objetos de foco no se dibujan, la imagen exportada sale volteada y la
vista previa de impresión sale en blanco. Como dice la licencia, **no hay
garantía**: comprueba los resultados con un cálculo independiente antes de
basar un diseño en ellos. Un proyecto lo firma una persona, no un programa.

---

## Desde el código fuente

Python **3.11 o posterior** y **git**.

```bash
git clone https://github.com/samuelsl27/OGR-Slip2D.git
cd OGR-Slip2D
python -m venv .venv
.venv/bin/python -m pip install -e ".[mcp]"      # Windows: .venv\Scripts\python
.venv/bin/python -m ogr_gui                      # la ventana
.venv/bin/python -m ogr_cli --help               # la línea de órdenes
.venv/bin/ogr-slip2d-mcp                         # el servidor MCP
```

El núcleo compartido, `ogr_core` (geometría, materiales, el modelo de
proyecto, DXF, informes, y la malla y la filtración por elementos finitos),
es el paquete `ogr-core` de [OGR-Core](https://github.com/samuelsl27/OGR-Core):
`pyproject.toml` lo fija a una etiqueta y la instalación lo trae. Igual las
piezas de interfaz comunes de la suite, `ogr_ui`, que son el paquete `ogr-gui`
de [OGR-GUI](https://github.com/samuelsl27/OGR-GUI).

Desde Python:

```python
from ogr_core.project import Project
from ogr_slip2d import BishopSimplified, GridSearch

project = Project.load("mi_talud.ogr")
result = GridSearch(method=BishopSimplified(), num_slices=25).run(project)
print(f"FS crítico = {result.critical.fos:.4f}")
```

`examples/api_acads.py` hace un análisis entero con la capa de operaciones,
como lo hace un agente de IA a través del servidor MCP.

### Construir los instaladores

`packaging/build.py` congela el programa con PyInstaller (el extra `build`),
comprueba el ejecutable congelado con `--self-test` y construye los
instaladores del sistema en que se ejecuta; `packaging/check_installers.py`
los instala, los comprueba y los desinstala. El flujo `release` lo hace en
Windows, macOS y Linux al subir una etiqueta de versión. Los detalles, en la
[spec 011](spec/features/011-instaladores/spec.md).

---

## Tests

```bash
QT_QPA_PLATFORM=offscreen python tests/_runner.py --jobs 4
```

El proyecto usa su propio ejecutor (el `ogr_core.testing.runner` de OGR-Core,
preparado por `tests/_runner.py`): **no hace falta pytest**, y los módulos de
test no se pueden importar fuera de él. `QT_QPA_PLATFORM=offscreen` hace
falta porque los tests de la interfaz construyen widgets de Qt reales que
nunca llegan a una pantalla.

```bash
python tests/_runner.py transient          # archivos cuyo nombre lo contiene
python tests/_runner.py -k erfc            # tests cuyo nombre lo contiene
python tests/_runner.py --fast --jobs 4    # todo menos los archivos más lentos
```

Una corrida filtrada dice `FILTERED RUN` alrededor de sus totales: no vale
para publicar una versión. El ejecutor también hace fallar un archivo que
deja cambiado un estado global (el idioma, una variable de entorno, una
constante del motor…), con la marca `✗ [LEAK]`. En la 0.1.549: **7934
tests**, unas 111 000 líneas de programa y 206 000 de tests; la suite entera
tardó 10 minutos con `--jobs 4` en el PC de desarrollo (16 núcleos). Las
reglas que debe cumplir un cambio están en [`AGENTS.md`](AGENTS.md) y
[`CONTRIBUTING.md`](CONTRIBUTING.md).

---

## Estructura

| Paquete | Contenido |
|---|---|
| `ogr_core` (dependencia, en [OGR-Core](https://github.com/samuelsl27/OGR-Core)) | Geometría, materiales, cargas, soportes, modelo de proyecto, hidráulica, estadística, DXF, informes; malla y filtración por elementos finitos en `ogr_core.fem` |
| `ogr_ui` (dependencia, en [OGR-GUI](https://github.com/samuelsl27/OGR-GUI)) | Las piezas de interfaz comunes: temas, iconos, idioma, guardas |
| `ogr_slip2d/` | Motor de equilibrio límite: métodos, búsquedas, dovelado, foco, optimización, retroanálisis |
| `ogr_gui/` | Interfaz PySide6: lienzo, diálogos, ventana de interpretación, traducciones, autocomprobación |
| `ogr_api/` | Capa de operaciones sin Qt: ediciones validadas, deshacer, análisis en segundo plano, imagen PNG |
| `ogr_mcp/` | Servidor MCP para agentes de IA (el extra `[mcp]`) |
| `ogr_cli/` | Interfaz de línea de órdenes |
| `ogr_data/` | Reserva para la base de datos de materiales compartida |
| `validacion/` | Casos de validación: modelo, valores esperados y su fuente |
| `packaging/` | Instaladores: PyInstaller, Inno Setup, WiX, `.pkg` de macOS, `.deb` y `.rpm` |
| `spec/` | Especificaciones (constitución y funcionalidades) |
| `docs/` | Planes, auditorías, las guías del MCP y el registro de cambios |
| `tests/` | Un archivo por área |

---

## Hoja de ruta

OGR Slip2D es el primero de cinco programas.

| # | Programa | Alcance | Estado |
|---|---|---|---|
| 01 | **OGR Slip2D** | Estabilidad 2D, filtración por EF, probabilístico | **primera versión, 0.1.549** |
| 02 | OGR Data | Propiedades de materiales: base de datos, correlaciones, ábacos | en desarrollo |
| 03 | OGR FEM2D | Elementos finitos elastoplásticos 2D | en desarrollo |
| 04 | OGR Slip3D | Equilibrio límite 3D | previsto |
| 05 | OGR FEM3D | Elementos finitos 3D con flujo acoplado | previsto |

Lo siguiente en Slip2D: cerrar las fichas abiertas de la reevaluación, una
ventana de interpretación más completa e instaladores firmados.

---

## Contribuir

Se agradece cualquier ayuda: código, validación con casos reales, informes de
fallo, o probar el programa en un proyecto de verdad y contar qué se rompió.
Lee primero [`CONTRIBUTING.md`](CONTRIBUTING.md): explica las siete
condiciones que debe cumplir un cambio y **por qué existe cada una**. La
primera es la más importante: el trabajo numérico se valida contra algo
externo, nunca contra una captura de la salida actual.

**Lo más valioso que puedes aportar es un caso de validación.** Si tienes un
talud cuyo factor de seguridad conoces por una publicación, otro programa o un
cálculo a mano, abre una incidencia con la plantilla *Validation case*.

Si desarrollas con agentes de IA, [`AGENTS.md`](AGENTS.md) es el contrato
completo: stack, órdenes, las siete reglas, el flujo de trabajo y qué no
hacer. Se acepta código escrito con ayuda de IA **con la misma vara de medir
que el resto**: si no sabes explicar por qué una línea está ahí, no la envíes.
Las contribuciones se aceptan bajo los términos de [`CLA.md`](CLA.md).

---

## Licencia

**GNU Affero General Public License v3.0 o posterior**
(AGPL-3.0-or-later). El texto íntegro está en [`LICENSE`](LICENSE); las bibliotecas que llevan los
instaladores y sus licencias, en
[`packaging/THIRD-PARTY-NOTICES.md`](packaging/THIRD-PARTY-NOTICES.md).

En la práctica:

- Puedes usar OGR Suite libremente, **incluso para trabajo profesional de
  ingeniería**, y facturar ese trabajo sin pagar nada ni publicar nada.
  Ejecutar un programa no es una actividad restringida.
- Si lo **modificas** y dejas que otros usen tu versión **en remoto a
  través de una red** (un servicio web o SaaS), debes ofrecerles el código
  de tu versión. Cobrar por ese servicio está permitido; mantenerlo cerrado
  no.
- **No hay garantía de ningún tipo.** Los resultados deben contrastarse con
  cálculos independientes antes de basarse en ellos. Quien firma un
  proyecto es una persona, no un programa.

Cada archivo lleva su identificador SPDX, y un test falla si a alguno le
falta.

> **Nota sobre el cambio de licencia.** Hasta v0.1.42 el proyecto fue
> GPL-3.0. Pasó a AGPL en v0.1.43 para que una versión modificada ofrecida
> como servicio de red tenga que publicar su fuente, cosa que la GPL no
> exige porque servir un programa no es distribuirlo. Los changelogs
> anteriores siguen diciendo GPL-3.0 a propósito: registran lo que era
> cierto entonces.

---

## Equipo

**Samuel Sáez López** — autor, titular del copyright y mantenedor. Ingeniero
de minas y doctorando en la **Universidad Politécnica de Cartagena (UPCT)**,
en el programa *Tecnología y Modelización en Ingeniería Civil, Minera y
Ambiental*.

**Prof. Emilio Trigueros Tornero** — director académico de la investigación
doctoral en la UPCT y colaborador en la dirección científica del proyecto.

Colaborador profesional: **IMGA S.L.P.** — Ingeniería Minera, Geológica y
Ambiental.

Samuel Sáez López es el **autor y titular del copyright** del código fuente;
Emilio Trigueros Tornero aporta **dirección académica y colaboración
científica**.

---

## Citar

```bibtex
@software{ogr_slip2d,
  author  = {Sáez López, Samuel},
  title   = {{OGR Slip2D}: estabilidad de taludes, flujo subterráneo y
             análisis probabilístico de código abierto (suite {OpenGeoRock})},
  version = {0.1.549},
  year    = {2026},
  url     = {https://github.com/samuelsl27/OGR-Slip2D},
  note    = {AGPL-3.0-or-later}
}
```

---

<div align="center">

**[opengeorock.org](https://opengeorock.org)**

© 2026 Samuel Sáez López · AGPL-3.0-or-later

</div>
