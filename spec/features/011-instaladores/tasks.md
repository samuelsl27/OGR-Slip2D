# Tareas 011 — Instaladores de Windows, macOS y Linux

Se marcan al hacerlas. Nada se sube ni se etiqueta sin el sí de la propietaria.

- [x] T1 · Entorno `packaging/.venv-build` con el extra `build` (PyInstaller); WiX 7.0.1 como herramienta de `dotnet` en este PC.
- [x] T2 · Programa: `open_from_command_line`, argumento de archivo, `QFileOpenEvent` (macOS) y `--self-test` (ACADS 1(a)); textos con `tr()`.
- [x] T3 · `packaging/launcher.py`, `ogr-slip2d.spec` y `build.py` (congelar, autocomprobar la carpeta, `--check-tag`, licencias y avisos).
- [x] T4 · Windows: `.iss`, `.wxs`, `.wxl`, `msi_tools.py`, `branding.py`; compilar `.exe` y `.msi` aquí.
- [x] T5 · *(el `.exe`, entero; el `.msi`, todo menos la asociación de `.ogr`, que este PC no deja escribir al servicio de Windows Installer: ver el changelog de 0.1.549)* `check_installers.py` en Windows: instalar (usuario actual), autocomprobar, abrir un `.ogr` con espacios y «ñ», actualizar, rechazar bajar de versión, desinstalar.
- [x] T6 · macOS: `.app` con `.icns` y tipo `.ogr`, `.pkg` con `productbuild`, `uninstall.sh`; comprobación en el runner.
- [x] T7 · Linux: `.deb` y `.rpm` con `.desktop`, iconos, MIME y scripts; comprobación en Ubuntu y Fedora.
- [x] T8 · *(cinco ejecuciones a mano; la quinta, 48112322247, en verde)* `.github/workflows/release.yml`; ejecución a mano (sin publicar) hasta que los cinco pasen. *(Requiere subir la rama: con el sí de la propietaria.)*
- [x] T9 · Tests de la spec; README.md y README.es.md rehechos con capturas nuevas, validación e instalación; versión 0.1.549 en los siete sitios; changelog y notas.
- [x] T10 · Suite entera `--jobs 4` (y en serie si lo pide); commit local.
- [ ] T11 · Enseñar a la propietaria las notas de la versión; con su sí, subir, etiquetar `v0.1.549` y comprobar la release.
- [x] T12 · *(2026-12-25)* macOS: el mínimo y la firma, los dos defectos del `.pkg` de 0.1.549, vistos en el propio paquete publicado (ejecución 51771171363):
  - **Pedía macOS 12.0 y necesita 14.4.** Se construyó con PySide6 6.12.1, y los marcos de Qt que lleva declaran 14.4, lo mismo que la documentación de Qt 6.12; NumPy 2.5.5 y SciPy 1.18.1, 14.0. El nombre de las ruedas (`macosx_14_0`) se queda corto. Los 12 archivos propios de PySide6 y shiboken6 declaran 26.0, pero funcionan en macOS 15: `check_installers.py` los aparta, con su porqué, y exige que ninguno de los demás pida más que `MACOS_MINIMUM`.
  - **La firma *ad hoc* estaba rota**: `codesign --verify` decía «a sealed resource is missing or invalid» por la licencia, los avisos, el README y `uninstall.sh`, añadidos después de firmar; sin esos cuatro archivos, valía. Ahora se firma de nuevo al final, y se verifica al construir y en la aplicación instalada.
  - Ejecución a mano de `release` en verde: 51772070689. **Sin probar en macOS 14.4**: GitHub retiró la imagen `macos-14` el 2026-11-02; el mínimo descansa en lo que declaran Qt y sus bibliotecas.
