# Tareas 011 — Instaladores de Windows, macOS y Linux

Se marcan al hacerlas. Nada se sube ni se etiqueta sin el sí de la propietaria.

- [x] T1 · Entorno `packaging/.venv-build` con el extra `build` (PyInstaller); WiX 7.0.1 como herramienta de `dotnet` en este PC.
- [x] T2 · Programa: `open_from_command_line`, argumento de archivo, `QFileOpenEvent` (macOS) y `--self-test` (ACADS 1(a)); textos con `tr()`.
- [x] T3 · `packaging/launcher.py`, `ogr-slip2d.spec` y `build.py` (congelar, autocomprobar la carpeta, `--check-tag`, licencias y avisos).
- [x] T4 · Windows: `.iss`, `.wxs`, `.wxl`, `msi_tools.py`, `branding.py`; compilar `.exe` y `.msi` aquí.
- [x] T5 · *(el `.exe`, entero; el `.msi`, todo menos la asociación de `.ogr`, que este PC no deja escribir al servicio de Windows Installer: ver el changelog de 0.1.549)* `check_installers.py` en Windows: instalar (usuario actual), autocomprobar, abrir un `.ogr` con espacios y «ñ», actualizar, rechazar bajar de versión, desinstalar.
- [ ] T6 · *(escrito; se construye y se comprueba en el flujo `release`)* macOS: `.app` con `.icns` y tipo `.ogr`, `.pkg` con `productbuild`, `uninstall.sh`; comprobación en el runner.
- [ ] T7 · *(escrito; se construye y se comprueba en el flujo `release`)* Linux: `.deb` y `.rpm` con `.desktop`, iconos, MIME y scripts; comprobación en Ubuntu y Fedora.
- [ ] T8 · `.github/workflows/release.yml`; ejecución a mano (sin publicar) hasta que los cinco pasen. *(Requiere subir la rama: con el sí de la propietaria.)*
- [x] T9 · Tests de la spec; README.md y README.es.md rehechos con capturas nuevas, validación e instalación; versión 0.1.549 en los siete sitios; changelog y notas.
- [x] T10 · Suite entera `--jobs 4` (y en serie si lo pide); commit local.
- [ ] T11 · Enseñar a la propietaria las notas de la versión; con su sí, subir, etiquetar `v0.1.549` y comprobar la release.
