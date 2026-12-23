# OGR Slip2D v0.1.600

**Fija OGR-Core v0.2.34, que cierra D510 y D506: deshacer un paso ya no estropea el deshacer de los anteriores, y una
dovela con suelo pesa siempre.** Los factores de seguridad pueden moverse donde una columna pesaba 0.

## 0. Lo que se encontró

- **D510. «Deshecho: Añadir contorno de material», y el contorno seguía ahí.** Deshacer un paso de un diálogo o del
  agente cambiaba todos los objetos del modelo por copias, y el paso anterior ya no encontraba el suyo. Pasaba también
  cuando un guion del agente fallaba. Buscar el contorno por su id no bastaba: al rehacer volvía movido. El núcleo
  conserva ahora los objetos originales.
- **D506. Una dovela entera podía pesar 0.** Con un pie cóncavo dentro, el techo medio de la dovela queda por encima del
  terreno en la vertical de su centro, y no se encontraba material. El núcleo toma el de la base. En el ejemplo 2 de
  Hammah et al. (2005), la dovela 1 pasa de 0 a 1,219 kN/m, que es γ por su área, y el factor de Bishop de 0,944491 a
  0,945817 (+0,14 %).
- **En el banco**, de los 199 modelos medidos, solo dos cambian de factor crítico: el 105 (`modelo_umo`) y el 109. En los
  dos, la búsqueda pasa por otras superficies; la crítica no tenía ninguna dovela sin peso.

## 1. Cambios

- `pyproject.toml` y `AGENTS.md` fijan `v0.2.34`; el `.venv` se reinstaló desde la etiqueta con `--no-deps`.
- **La ventana no dice «Deshecho» cuando no se quitó nada** (`_report_history_step` lee `Command.missing`): dice que lo
  que había que quitar no estaba en el modelo. Con los objetos conservados solo pasa si algo quitó el contorno sin dejar
  paso.
- **El agente recibe lo mismo**: `project_history` añade `not_found` con los pasos a los que les pasó. Si no hay ninguno,
  la respuesta es la de siempre.

## 2. Pruebas

- `tests/test_undo_keeps_objects_v1600.py`: contorno, ajuste y deshacer dos veces en la ventana; un guion fallido en
  medio; y los dos avisos.
- `tests/test_column_at_a_toe_v1600.py`: el peso de cada dovela es γ por su área, y el de la dovela del pie, además,
  calculado a mano.
- Los cinco fallan con la 0.1.599 y el núcleo 0.2.33.

## 3. Sin tocar

El exceso de presión B̄ no cuenta las bandas en el aire (`_loading_bands`, en el núcleo): una columna que ahora pesa por
D506 sigue sin generar exceso ahí. Lo anotó la sesión de OGR-Core y no se ha medido su efecto.
