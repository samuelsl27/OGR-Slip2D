# v0.1.637 — *Archivo > Imprimir* imprime

## Qué se encontró

- *Archivo > Imprimir...*, Ctrl+P y su botón enseñaban «La impresión está prevista para la v0.2.0.» (D561). *Vista previa de
  impresión* funcionaba desde la 0.1.603, y desde ella se imprimía: solo faltaba conectar la acción que se prueba primero.
- **Una impresora que no arranca no lo dice.** Qt responde con un `False` y todo lo que se pinta después se pierde. Pasa con un
  archivo que no se puede escribir y al cancelar el nombre de archivo de una impresora PDF. Sin mirarlo, el programa habría dicho
  «Enviado» sin haber impreso nada.
- *Vista previa* salía en blanco, sin explicación, en un proyecto vacío.

## Qué cambia

- *Imprimir* abre el diálogo del sistema sobre la misma impresora que *Configurar página* y *Vista previa*, y manda la misma página.
  La barra dice a qué impresora ha ido, o en qué archivo está. Cancelar no hace ni dice nada.
- Si la página no empieza, se dice. La vista previa de Interpretar (0.1.624) dice lo mismo que la ventana principal al imprimir.
- Sin ninguna impresora instalada en Windows, la barra remite a *Exportar imagen*. En los demás sistemas el diálogo puede escribir un
  PDF sin impresora, así que se abre.
- *Imprimir* y *Vista previa* están en gris, con su motivo, mientras no haya nada dibujado.

## Tests

- `tests/test_print_action_v1637.py`, sobre un PDF en una carpeta temporal y con el diálogo sustituido.

## Queda fuera

- El cajetín sigue siendo de Interpretar.
