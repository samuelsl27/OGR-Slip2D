OGR Slip2D {version}
====================

Slope stability by limit equilibrium, finite-element groundwater and
probabilistic analysis, of the OpenGeoRock suite.
Estabilidad de taludes por equilibrio limite, flujo subterraneo por
elementos finitos y analisis probabilistico, de la suite OpenGeoRock.

(c) 2026 Samuel Saez Lopez, Universidad Politecnica de Cartagena.
Free software: GNU Affero General Public License, version 3 or later
(LICENSE.txt). Software libre: licencia AGPL-3.0 o posterior.

Source code of this version / codigo fuente de esta version:
  {repository}/tree/v{version}
Bundled libraries and their licences / bibliotecas incluidas y sus
licencias: THIRD-PARTY-NOTICES.md


Installing
----------

* Windows: run OGR-Slip2D-{version}-windows-x64-setup.exe and choose
  "Install for me only" (no administrator rights) or "Install for all
  users". The .msi does the same and suits deployments
  ("msiexec /i OGR-Slip2D-{version}-windows-x64.msi /qn" installs for all
  users; add MSIINSTALLPERUSER=1 for the current user). Use one of the
  two, not both. OGR Slip2D then appears in the Start menu, .ogr projects
  open with a double click, and it is uninstalled from Settings > Apps.
  Neither is signed, so the first time Windows SmartScreen may say
  "Windows protected your PC": choose "More info" and then "Run anyway".
* macOS 14.4 or later (Apple Silicon): open
  OGR-Slip2D-{version}-macos-arm64.pkg and follow the installer; OGR
  Slip2D goes to Applications. It is not signed by Apple, so the first
  time macOS refuses to open the package: go to System Settings >
  Privacy & Security and choose "Open Anyway". To uninstall it, run in
  Terminal:
    sudo "/Applications/OGR Slip2D.app/Contents/Resources/uninstall.sh"
* Linux (x86_64): install the package of your distribution,
    sudo apt install ./ogr-slip2d_{version}_amd64.deb    (Debian, Ubuntu)
    sudo dnf install ./ogr-slip2d-{version}-1.x86_64.rpm (Fedora, RHEL)
  OGR Slip2D appears in the applications menu and "ogr-slip2d" runs it
  from a terminal. Uninstall it with "sudo apt remove ogr-slip2d" or
  "sudo dnf remove ogr-slip2d".

Uninstalling keeps your projects and your settings.


Instalar
--------

* Windows: ejecuta OGR-Slip2D-{version}-windows-x64-setup.exe y elige
  "Instalar solo para mi" (sin permisos de administrador) o "Instalar
  para todos los usuarios". El .msi hace lo mismo y sirve para
  despliegues ("msiexec /i OGR-Slip2D-{version}-windows-x64.msi /qn"
  instala para todos; con MSIINSTALLPERUSER=1, para el usuario actual).
  Usa uno de los dos, no ambos. OGR Slip2D aparece en el menu Inicio, los
  proyectos .ogr se abren con doble clic y se desinstala desde
  Configuracion > Aplicaciones. Ninguno esta firmado: la primera vez
  Windows SmartScreen puede decir "Windows protegio su PC"; elige "Mas
  informacion" y despues "Ejecutar de todas formas".
* macOS 14.4 o posterior (Apple Silicon): abre
  OGR-Slip2D-{version}-macos-arm64.pkg y sigue el instalador; OGR
  Slip2D queda en Aplicaciones. No esta firmado por Apple: la primera
  vez macOS no abre el paquete; ve a Ajustes del Sistema > Privacidad y
  seguridad y elige "Abrir igualmente". Para desinstalarlo, ejecuta en
  el Terminal:
    sudo "/Applications/OGR Slip2D.app/Contents/Resources/uninstall.sh"
* Linux (x86_64): instala el paquete de tu distribucion,
    sudo apt install ./ogr-slip2d_{version}_amd64.deb    (Debian, Ubuntu)
    sudo dnf install ./ogr-slip2d-{version}-1.x86_64.rpm (Fedora, RHEL)
  OGR Slip2D aparece en el menu de aplicaciones y "ogr-slip2d" lo abre
  desde un terminal. Se desinstala con "sudo apt remove ogr-slip2d" o
  "sudo dnf remove ogr-slip2d".

Al desinstalar se conservan tus proyectos y tus ajustes.


The MCP server for AI agents and the command line are not in the
installers: install the program with pip from the source code
("python -m pip install .[mcp]" in a copy of the repository).
El servidor MCP para agentes de IA y la linea de ordenes no van en los
instaladores: instala el programa con pip desde el codigo fuente
("python -m pip install .[mcp]" en una copia del repositorio).
