# v0.1.618 — Lo que encontró la revisión de la tanda 0.1.612–0.1.617

Una revisión adversaria de los seis commits, hecha por quien no los había
escrito, encontró cuatro defectos que se corrigen aquí y dos más antiguos que
solo se apuntan.

## Corregido

- **El teclado se iba a la lista de materiales** (0.1.614, D523). Los combos que
  rehacen el editor en el que están (tipo de *Función discreta*, entrada y
  definición de *Anisótropo generalizado*) se ocultan antes de borrarse, y Qt
  pasaba el foco al siguiente control, que es la lista. Con las flechas, la
  segunda pulsación **cambiaba de material**. Ahora el foco pasa al combo nuevo,
  y solo si lo tenía el viejo. Trampa de Qt al arreglarlo: un control recién
  puesto en un *layout* no se muestra hasta la vuelta siguiente del bucle de
  eventos, y sin mostrar no acepta el foco. El primer arreglo no hacía nada.
- **«Adoptar esta forma» desaparecía** (0.1.615, D525) al cambiar el tipo de
  resistencia y volver. El panel enseñaba los valores por defecto del tipo, sin
  aviso ni botón, y Aceptar guardaba la forma antigua. Ahora, al volver, se ve
  otra vez la propuesta con su aviso, sin perder lo demás que se haya editado.
- **El rechazo de Calcular seguía mandando a un camino que no funciona**: «revisa
  la tabla y acéptala». En español ya nombra el botón. El texto inglés es del
  núcleo, y va en el pedido a OGR-Core de D526.
- **Tres números enteros se recortaban al aceptar** (0.1.617, D559): los vecinos
  de la interpolación por distancia por encima de 64, y las iteraciones y pasos
  del transitorio fuera de su casilla. También los recuentos de los soportes.

## Encontrado y sin corregir

Son anteriores a la tanda y pueden dar un número que el usuario no ha visto, así
que se abren en el banco y esperan decisión:

- **D567** — *Definir materiales*: con Mohr-Coulomb c = 5 y φ = 11, cambiar a no
  drenado y volver enseña c = 10 y φ = 30, y Aceptar guarda 5 y 11.
- **D568** — *Definir soporte*: lo editado en un tipo se pierde al seleccionar
  otro de la lista, sin aviso.

Y uno que se deja como está: la nota del retroanálisis se queda en el idioma en
que se calculó si se cambia de idioma sin reiniciar. El programa ya pide
reiniciar en ese caso.

## Tests

`tests/test_editor_focus_and_limits_v1618.py`.
