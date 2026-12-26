# v0.1.621 — Ninguna institución en el programa, los instaladores ni las cabeceras

La Universidad Politécnica de Cartagena figuraba como institución del programa,
y no lo es: es solo donde se hace el doctorado, sin otra vinculación con la suite
(decisión de la propietaria del 2026-12-25). Ningún cálculo cambia.

## Corregido

- ***Acerca de***, en los dos idiomas, sin la fila «Institución» ni la frase que
  decía que la suite sale de un proyecto de investigación de la universidad.
- **Los instaladores**: el editor es el autor, sin «(UPCT)», igual que en la
  bienvenida de macOS y en `README.txt`. La 0.1.549, ya publicada, se queda como
  está.
- **La cabecera de cada archivo**, el aviso del final de `LICENSE` (no el texto de
  la licencia), `CLA.md`, `AGENTS.md` y los README nombran solo al autor. El equipo
  de los README sigue diciendo dónde se hace el doctorado.
- **Siete modelos de validación** tenían «UPCT» como empresa. Ahora está vacía.

## Qué se encontró: la empresa por defecto no sale de aquí

**Todo proyecto nuevo sigue naciendo con «UPCT» como empresa, y el pie del informe
PDF sigue nombrando a la universidad.** Los dos textos son del núcleo que se fija,
la 0.2.35, y los quita OGR Core 0.2.36, sin publicar todavía. Se corrige al subir
la fijación; mientras tanto, la empresa se puede cambiar en el resumen del proyecto.

`test_report_spanish_v1355.py` compara el informe entero, texto a texto, así que
con el núcleo nuevo fallaba. Acepta ahora los dos: el texto antiguo hasta la 0.2.35
y el nuevo desde la 0.2.36. Este cambio tiene que ir **antes** que el del núcleo,
cuya integración continua corre esta suite.

## Tests

`tests/test_no_institution_v1621.py`: ni *Acerca de*, en los dos idiomas, ni lo que
enseñan los instaladores nombran a la universidad, y el editor de los tres es el
autor.
