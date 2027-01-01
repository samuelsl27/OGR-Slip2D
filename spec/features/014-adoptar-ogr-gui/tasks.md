# Tareas

Cada paso es una versión y un commit en `main`. No se empieza uno sin la suite del anterior en verde. Sin push hasta que
lo pida la propietaria.

## Antes de empezar

- [x] 1. OK de la propietaria a la spec y a P1–P6 (2027-01-01)
- [x] 2. Petición a OGR-GUI, en `referencias/_traspaso_ogr_gui_<versión>/` (ver `plan.md`). La carpeta anterior ya está contestada: se borra con su OK
- [x] 3. Guardar el resultado test a test de la suite de partida y las capturas de antes, en los dos temas

## Paso 1 — dependencia, idioma, temas, iconos y guardas

- [x] 4. `pyproject.toml` y el `.venv`: instalar `ogr-gui` v0.2.12 con `--no-deps`
- [x] 5. Runner y test de versión: `ogr_ui` compartido y fijado; lista blanca de fugas con los nombres nuevos
- [x] 6. `ogr_gui/i18n`: registrar el español propio, quitar las claves repetidas y fijar las seis distintas
- [x] 7. `themes`, `icons`, `button_floor`, `wheel_guard`, `gc_guard` y `qt_catalog`: reescribir las importaciones y borrar las copias
- [x] 8. `install_style(app)` al arrancar el programa, no en la ventana
- [x] 9. Tests nuevos: capas, una sola copia, un solo idioma, preferencias conservadas
- [x] 10. *Acerca de*, aviso de terceros, ejecutable congelado con `--self-test`
- [x] 11. Documentos: `AGENTS.md`, guía de interfaz, `architecture.md`, `tech-stack.md`, `CONTRIBUTING.md` y README

## Paso 2 — diálogos, preferencias, carpetas y tareas

- [ ] 12. `dialog_size`, `disabled_reasons` y `clear_layout` en su sitio
- [ ] 13. `user_prefs` con un objeto `Preferences`; la firma de proyectos se queda
- [ ] 14. `file_folders.attach` en la ventana del modelo y en Interpretar
- [ ] 15. `background` y el diálogo de progreso, con `install_progress` y el texto de la optimización

## Paso 3 — barra de estado, enganche y números

- [ ] 16. Batería de posiciones del enganche, apuntada con el motor de hoy **antes** de cambiarlo
- [ ] 17. Enganche con las formas guardadas, su diálogo y `DataTipMode`
- [ ] 18. Barra de estado con el punto de referencia del dibujo
- [ ] 19. Casillas, celdas y `ask_number`

## Paso 4 — contornos (espera a OGR-GUI)

- [ ] 20. Subir la fijación; un `ContourField` por campo y por magnitud de la corrida
- [ ] 21. El diálogo, Interpretar y los contornos del agua; imágenes iguales a las de antes

## Paso 5 — leyenda y gráficas (espera a OGR-GUI)

- [ ] 22. Adoptar `legend` y `xy_chart`; borrar las últimas copias

## Al cerrar cada paso

- [ ] Tests con su cabecera y su invariante; cada test retirado, comparado antes uno a uno con el de OGR-GUI
- [ ] Traducciones españolas; capturas de después, miradas una a una; lista de la guía de interfaz
- [ ] Siete números de versión y changelog con **qué se encontró**
- [ ] Suite entera en verde; en serie si el runner lo pide
- [ ] Pruebas en ventana real, apuntadas en `PRUEBAS_A_MANO.md`

## Al terminar

- [ ] 23. Aviso para la sesión de OGR-GUI: qué versión se fija, desde qué commit y qué queda sin adoptar
