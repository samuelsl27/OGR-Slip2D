# v0.1.623 — OGR Core 0.2.37: un proyecto nuevo no lo firma nadie (D529)

> Las versiones 0.1.623 a 0.1.626 se programaron seguidas, esperando al núcleo, y salen juntas con el número 0.1.626.
> Cada una tiene su changelog porque cada una cierra una ficha distinta.

La fijación sube de `ogr-core` 0.2.36 a **0.2.37**, que trae tres pedidos de este programa: el autor vacío, el símbolo
▽ y las figuras adicionales del informe. Su runner funciona además con NumPy 2.6, que salió el 2026-12-28 y con el
anterior deja la CI en rojo.

## Qué se encontró

Todo proyecto nuevo nacía con el nombre del autor del programa, y ese nombre salía en el informe de cualquier usuario y
en los metadatos de su PDF. La empresa ya nacía vacía desde el núcleo 0.2.36.

## Qué cambia

- Un proyecto nuevo no tiene autor ni empresa. El informe y el cajetín no imprimen un campo vacío: ni su etiqueta ni una
  raya.
- *Preferencias* tiene **autor** y **empresa** para los proyectos que se empiecen en la ventana, vacíos hasta que alguien
  los escriba. Se dan una vez, al crear el proyecto. Uno abierto conserva los suyos, y la API y el servidor MCP no leen las
  preferencias de nadie.
- Un `.ogr` que no diga quién es su autor se abre sin autor. Uno que lo diga no cambia.

## Tests

`tests/test_new_project_signature_v1623.py`. Dos tests del informe medían la página con las filas de autor y empresa
impresas (`test_report_global_minimums_v1447`, `test_report_spanish_v1355`): ahora firman su propio proyecto.
