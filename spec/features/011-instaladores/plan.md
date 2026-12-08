# Plan 011 — Instaladores de Windows, macOS y Linux

Sin código. Parte de los archivos de OGR-Data (`packaging/build.py`, `launcher.py`, `ogr-data.spec`,
`check_installers.py`, `windows/ogr-data.iss`, `windows/ogr-data.wxs`, `en-US.wxl`, `es-ES.wxl`,
`msi_tools.py`, `branding.py`, `.github/workflows/release.yml`), adaptados a Slip2D, y añade macOS y Linux.

## Decisiones

| Decisión | Alternativa descartada y por qué | RF |
|---|---|---|
| **Congelar con PyInstaller** en modo carpeta (`--onedir`), una por sistema, con `packaging/ogr-slip2d.spec`: entrada `packaging/launcher.py` → `ogr_gui.__main__.main`, `ogr_core` y los recursos (`ogr_gui/resources`, traducciones, iconos) como datos | `--onefile`: arranque lento (descomprime cada vez) y antivirus suspicaces; Nuitka: más lento de montar y sin la experiencia de OGR-Data | 1, 3 |
| Entorno de compilación aparte `packaging/.venv-build` (git-ignorado) con `pip install -e ".[build]"`; extra `build = ["pyinstaller>=6.11,<7"]` en `pyproject.toml` | Instalar PyInstaller en el `.venv` de desarrollo: lo comparte con otras tareas y AGENTS.md lo protege | NF |
| **Windows `.exe` con Inno Setup 6** y **`.msi` con WiX 7.0.1**, calcados de OGR-Data 044/045: modo «todos / solo yo», español o inglés según Windows, licencia AGPL en el asistente, acceso en el escritorio desmarcado, ProgID `OGRSlip2D.Project` para `.ogr`, `AppId`/`UpgradeCode` fijos, rechazo de versión más antigua, imagen del asistente con el logo (`branding.py`) | Uno solo de los dos: la propietaria pidió los dos (asistente y despliegue) | 3–5, 8, 11–14, 17 |
| **macOS `.pkg`**: PyInstaller crea `OGR Slip2D.app` (`BUNDLE` con `icon=ogr-slip2d.icns`, `CFBundleIdentifier=org.opengeorock.slip2d`, `CFBundleDocumentTypes` con `.ogr` y su UTI exportado); `pkgbuild --root` con destino `/Applications` y `productbuild --distribution` con bienvenida, licencia y fondo con el logo | `.dmg` de arrastrar: no es un asistente ni «instala»; Platypus/`create-dmg`: lo mismo | 3, 6, 8, 11, 14, 17 |
| Abrir archivos en macOS: el sistema no pasa el archivo en `argv` sino con un `QFileOpenEvent`; `ogr_gui/__main__.py` instala un filtro de eventos en la aplicación que reenvía la ruta a `MainWindow.open_from_command_line` | Solo `argv`: doble clic en macOS no abriría nada | 9 |
| Desinstalar en macOS: `OGR Slip2D.app/Contents/Resources/uninstall.sh` (borra la app y el recibo con `pkgutil --forget`), explicado en las notas; los ajustes (`~/Library/Preferences`) no se tocan | Un segundo `.pkg` desinstalador: macOS no lo prevé y confunde | 13 |
| **Linux `.deb` y `.rpm`**, el mismo árbol: `/opt/ogr-slip2d/` (carpeta congelada), `/usr/bin/ogr-slip2d` (enlace), `/usr/share/applications/org.opengeorock.slip2d.desktop` (`MimeType=application/x-ogr-slip2d`), iconos `hicolor/<n>x<n>/apps/ogr-slip2d.png` (16–512), `/usr/share/mime/packages/ogr-slip2d.xml` (`*.ogr`), `/usr/share/doc/ogr-slip2d/` (licencia, avisos, README); `postinst`/`postrm` refrescan `update-mime-database`, `update-desktop-database` y `gtk-update-icon-cache`. `.deb` con `dpkg-deb --build --root-owner-group`, `.rpm` con `rpmbuild -bb` y un `.spec` generado | AppImage o tar.gz: portátiles, excluidos; Flatpak/Snap: fuera de alcance (tiendas) | 3, 7, 8, 11, 13, 14, 17 |
| Dependencias del `.deb`/`.rpm`: solo las bibliotecas del sistema que Qt necesita fuera de la carpeta (`libegl1`, `libgl1`, `libxkbcommon-x11-0`, `libxcb-cursor0`…), declaradas en `Depends`/`Requires` | Ninguna: fallaría al arrancar en un sistema mínimo | 7 |
| **El programa abre el `.ogr` de su línea de órdenes**: `__main__` toma el primer argumento que no es opción y, con la ventana visible, llama a `MainWindow.open_from_command_line(path)`, que usa el mismo camino que «Abrir proyecto» (avisos incluidos) | Abrirlo antes de mostrar la ventana: los avisos de lectura saldrían sin ventana | 9, 10 |
| **`--self-test`**: ACADS 1(a) con `ogr_api` (el modelo de `examples/api_acads.py`), Bishop, la misma rejilla; criterio: factor crítico a menos del 1 % de 0,991 (media publicada de 33 programas, Giam y Donald 1989); luego la ventana con `WA_DontShowOnScreen`, cerrada; código 0 o 1 con el motivo en stderr | Un caso inventado o el número de hoy: la regla 1 lo prohíbe | 15 |
| **Comprobación**, `packaging/check_installers.py`: Windows como OGR-Data (los dos instaladores, los dos modos, actualizar, bajar de versión, desinstalar); macOS `installer -pkg … -target /`, `--self-test`, `mdls`/`lsappinfo` del tipo `.ogr`, `uninstall.sh`; Linux `apt-get install ./…deb` y `dnf install` en un contenedor `fedora`, `--self-test` con `QT_QPA_PLATFORM=offscreen`, `xdg-mime query default application/x-ogr-slip2d`, desinstalar y comprobar que `/opt/ogr-slip2d` no queda | Comprobar solo que el archivo existe: no prueba que se instale | 16 |
| **Workflow `release.yml`**: en `vX.Y.Z` o a mano; `check` (etiqueta = versión), `freeze` en `windows-latest`, `macos-15` y `ubuntu-22.04` (con un trabajo Fedora para el `.rpm`), `check_installers.py`, artefactos, y `release` solo con etiqueta. La suite entera no se repite aquí: la corre `tests.yml` en cada push y, antes de etiquetar, la propietaria ve la local `--jobs 4` en verde | Correr la suite en los tres sistemas en la release: ~70 min por sistema y D370 abierta en Linux | 1, 2, 16 |
| Icono `.icns` para macOS: generado desde los PNG de `ogr_gui/resources/app/` con `iconutil` en el runner (o ya en `Web\desarrollo\iconos\icns\`, solo lectura, copiado a `packaging/macos/`) | Dibujarlo de nuevo: ya existe | 3 |

## Capas y archivos

- Programa: `ogr_gui/__main__.py` (argumento de archivo, `QFileOpenEvent`, `--self-test`),
  `ogr_gui/main_window.py` (`open_from_command_line`), `ogr_gui/i18n/__init__.py` (textos nuevos).
  `ogr_slip2d`, `ogr_api` y `ogr_core` no se tocan.
- Nuevos: `packaging/{build.py,launcher.py,ogr-slip2d.spec,check_installers.py,THIRD-PARTY-NOTICES.md,README.txt}`,
  `packaging/windows/{ogr-slip2d.iss,ogr-slip2d.wxs,en-US.wxl,es-ES.wxl,msi_tools.py,branding.py}`,
  `packaging/macos/{distribution.xml,welcome.html,uninstall.sh,ogr-slip2d.icns}`,
  `packaging/linux/{org.opengeorock.slip2d.desktop,ogr-slip2d.xml,postinst,postrm,ogr-slip2d.spec.in}`,
  `.github/workflows/release.yml`, `tests/test_spec_011_installers_v1549.py`.
- Documentos: `README.md` y `README.es.md` rehechos (lo pidió la propietaria), `docs/changelog/CHANGELOG_v0.1.549.md`
  (también notas de la release), `CITATION.cff` si existe, versión en los siete sitios.

## Pruebas

- `tests/test_spec_011_installers_v1549.py`: el argumento de archivo abre el proyecto (RF-9) y uno roto
  avisa (RF-10); `--self-test` sale con 0 en el entorno de desarrollo (RF-15); `build.py --check-tag`
  acepta `v0.1.549` y rechaza otra (RF-2); el `.iss`, el `.wxs`, el `.desktop` y el MIME declaran `.ogr`,
  el icono y la versión (RF-3, 8); los textos nuevos tienen su español (regla 2).
- Instaladores: `check_installers.py` en este PC (Windows, usuario actual) y en GitHub Actions (los tres
  sistemas; Windows también para todos los usuarios).
