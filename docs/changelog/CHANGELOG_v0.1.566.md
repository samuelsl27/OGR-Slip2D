# OGR Slip2D v0.1.566

**D536: la resistencia nula de una base en tracción es un ajuste del proyecto.** Se llama
`settings.advanced.zero_strength_in_tension` y viene de OGR-Core 0.2.27. La regla es
τ = máx(0, c + σ′·tan φ′). La aplican todos los métodos de equilibrio límite salvo Sarma desde
0.1.560–0.1.563, y hasta esta versión era un interruptor de módulo,
`ogr_slip2d.methods.base.ZERO_STRENGTH_IN_TENSION`. Ahora cada método lee el valor de su proyecto. Se
cambia en Ajustes de proyecto > Métodos y se guarda en el `.ogr`. La fijación del núcleo sube de
`v0.2.21` a `v0.2.27`.

## 0. Lo que se encontró

- **Por qué en `advanced` y no en `methods`.** Lo explica el changelog 0.2.27 de OGR-Core, §0. El
  núcleo lee los métodos con `MethodsSettings(**data)`, que lanza `TypeError` ante una clave que no
  conoce. Un `.ogr` nuevo con la clave en `methods` no se abriría en un programa con un núcleo anterior.
  `AdvancedSettings.from_dict` descarta lo que no conoce. La página donde se ve el control no depende
  de la sección donde se guarda: el control está en Métodos y escribe en `s.advanced`.
- **El interruptor de módulo no llegaba a los trabajadores.** Un A/B que lo apagaba en un proceso no
  alcanzaba a los procesos que lanza una búsqueda en paralelo, porque cada trabajador importa el módulo
  con el valor por defecto. Ahora el valor viaja con el objeto del método: `build_method` lo pasa como
  `zero_strength_in_tension` (un argumento solo por nombre de `LEMMethod`), y el método se lo pasa a
  las funciones que lo aplican:
  - `interslice.solve_branch(floor=)`, a través de `GLESystem(floor=)`;
  - `bishop.x0_resisting_pass(floor=)`;
  - `base.strength_is_negative(..., floor)`;
  - `ordinary._tension_strength(..., floor)`.

  Lo comprueba un test que pasa el método por `pickle`.
- **El retroanálisis también aplica la regla.** `required_force` suma con `x0_resisting_pass`, y ahora
  lee el ajuste del modelo que recibe (activado si no hay modelo). Con el mismo ajuste que el
  resultado se cumple la identidad del retroanálisis (fuerza nula en el factor del propio método). Con
  el ajuste contrario deja de cumplirse. Medido justo por encima del factor propio
  (F·1,001): 1,10 kN/m frente a 12,77 en Bishop, y 0,99 frente a 15,60 en Janbu.
- **Se ve con el resultado (D-4 de la guía de interfaz).** Con el ajuste activado, la nota de cada
  método ya decía qué bases tomó con resistencia nula (0.1.560). Con el ajuste desactivado los métodos
  no buscan esas bases, así que la corrida dice una vez que está desactivado (`model.tension_floor_off`).
  La nota no sale si solo se pide Sarma, que no lee el ajuste. Tampoco sale con el ajuste activado: es
  el valor por defecto y el de la referencia, y una nota en cada corrida no la lee nadie.
- **Los tests que lo apagaban.** Veintitrés archivos de tests escritos antes de 0.1.560 apagaban el
  interruptor. Prueban la maquinaria del solver (rescate, estancamiento, cotas del empuje, bordes de λ,
  memos que deben dar los floats del código que sustituyeron) sobre fijaciones con bases muy en tracción.
  Lo hacían por cuatro caminos:
  - `build_method` desde un proyecto;
  - una clase de método construida a mano, a veces antes de que corra el test;
  - un `GLESystem`;
  - `solve_branch` o `x0_resisting_pass` llamadas sueltas.

  El nuevo `tests/_tension_floor.py` (`floor_off`) cierra los cuatro mientras dura el bloque:
  - pone delante del atributo de los métodos y del *slot* de `GLESystem` una propiedad que lee False;
  - pone a False el valor por defecto de las dos funciones.

  Al salir lo restaura todo (regla 5). Los tests de D536 (v1560, v1561, v1563) ya no tocan nada
  global: ponen el ajuste del proyecto, o pasan el argumento al método.

## 1. Qué cambia

- `ogr_slip2d/methods/base.py`:
  - desaparece `ZERO_STRENGTH_IN_TENSION`;
  - `LEMMethod.__init__(..., *, zero_strength_in_tension=True)`, que acepta también `gle.py`;
  - `strength_is_negative` recibe `floor`;
  - el comentario largo de D536 dice ahora de dónde sale el valor.
- `ogr_slip2d/analysis_runner.py`:
  - `build_method` pasa el ajuste;
  - nueva función `_tension_floor_notes` y nota `TENSION_FLOOR_OFF` en `note_messages.py`.
- `ogr_slip2d/interslice.py`: `solve_branch(floor=)`, y `GLESystem(floor=)` con su *slot*.
- `ogr_slip2d/methods/{bishop,janbu,spencer,gle,ordinary,modified_swedish}.py`: cada uno lee
  `self.zero_strength_in_tension`, y `details["tension_floor"]` dice ese valor.
- `ogr_slip2d/back_analysis.py`: el ajuste del modelo en `_sums_at_fixed_fos`.
- `ogr_gui/dialogs/project_settings_dialog.py`:
  - grupo «Resistencia de la base de la dovela» en la página Métodos, con su casilla y su *tooltip*;
  - la casilla queda gris si no hay marcado ningún método que lea el ajuste (regla 7).
- `ogr_gui/i18n/__init__.py`: cuatro claves en español.
- `pyproject.toml` y `AGENTS.md`: `ogr-core @ …@v0.2.27`. El `.venv` ya tiene instalada esa
  etiqueta. Del núcleo, entre 0.2.22 y 0.2.26 nada cambia aquí: son las funciones de memoria, las reglas
  del agua (bit a bit), la filtración axisimétrica (desactivada por defecto), las líneas de corriente y
  el almacenamiento del transitorio en interfaces. Lo dicen los §2 de esos changelogs, y las suites de
  Slip2D contra cada uno.

## 2. Pruebas

`tests/test_tension_setting_v1566.py`, 10 tests:

- **El ajuste llega a los métodos.** `build_method` da el valor del proyecto a los nueve métodos que no
  son Sarma. El valor sobrevive a `pickle`, y por defecto está activado.
- **Regla 7, contra la referencia.** En el problema 51 (Zhu 2003, círculo dado, 100 dovelas), Corps of
  Engineers #2 da 1,42216 con el ajuste activado (la referencia, 1,42211) y 1,39766 sin él. Con el
  ajuste escrito en el `.ogr` y leído de vuelta también da 1,39766. Un `.ogr` sin la clave se lee
  activado, y la clave se guarda en `advanced` y no en `methods`.
- **El retroanálisis.** Pide una fuerza pequeña con el ajuste del resultado y otra 7 veces mayor o más
  con el contrario.
- **Por dónde se llega al ajuste.**
  - `ogr_api` lo cambia por su ruta (`advanced.zero_strength_in_tension`).
  - La nota sale una vez con el ajuste desactivado. No sale con el ajuste activado, ni si solo se pide
    Sarma.
  - La página Métodos lo enseña y lo escribe, y deja la casilla gris si solo está marcado Sarma.

| Qué | Resultado |
|---|---|
| Los 27 archivos de tests tocados, los de D536 y los de ajustes, i18n, menús, versión, licencia, retroanálisis y Steffensen | 912 casos, 911 pasan; el que falla es el changelog que aún no existía |
| Mutante: `build_method` no pasa el ajuste | 5 de los 10 tests nuevos fallan |
| Suite entera, `--jobs 4`, con el núcleo 0.2.27 instalado | 8033 casos: 8030 pasan, 2 saltados, 1 fallo, ninguna fuga ni tramo muerto |
| El fallo, `test_model_notes_v1347`: el catálogo de notas exige una muestra de cada código, y `model.tension_floor_off` no la tenía; añadida, ese archivo y el test nuevo | 26 de 26 |

La corrida en serie no toca: la última fue hace 47 commits.

## 3. Pendiente

- La fila de OGR Slip2D en `docs/consumidores.md` de OGR-Core: se le ha pedido a su sesión.
- Siguen pendientes los otros pedidos de `_traspaso_ogr_core_0.2.22`: el mínimo inadmisible, la media
  del exceso de presión y los costados del perfil de terreno.
