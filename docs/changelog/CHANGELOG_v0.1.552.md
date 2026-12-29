# OGR Slip2D v0.1.552

**D490 (paquete P11).** Una superficie de bloque de dos vértices, un solo plano, es válida. Un objeto de la Block
Search colocado sobre el terreno genera el plano desde él hasta la salida del otro lado, como en la referencia.

## 0. Lo que se encontró

- **La ficha se reproduce con 0.1.549.** En el 110 (Distributed Load), con el punto en el pie del muro
  (−3,951; 6,895), salían 0 válidas de 5000.
- **Medido sobre 300 candidatas:**
  - **188** quedaban en dos vértices. La proyección izquierda (135°) sale al aire desde el propio punto, porque
    está en el terreno, y `_exact_ends` no añade vértice por ese lado. Quedaban el punto y la salida derecha, y
    `len(deduped) < 3` las tiraba;
  - las otras **112** son rayos a 0–32° que se salen por el costado derecho del modelo (x = 18,61) antes de aflorar.
    Están bien rechazadas.
- **El sentido 85→0 no tenía nada que ver.** `block_projection_range` ya lo leía como 0–85 y avisaba.

## 1. El cambio

`ogr_slip2d/search.py`, `BlockSearch._run`: el mínimo pasa de tres vértices a dos. Una candidata con objetos
interiores al terreno nunca queda en dos, porque cada salida añade un vértice. Solo un objeto sobre el terreno, o
una polilínea con los dos extremos sobre él, da un plano o el propio tramo.

## 2. Medido (110, Spencer, 5000 superficies)

| Modelo | Válidas | FS | Plano | Referencia |
|---|---|---|---|---|
| original (Distributed Load) | 645 | 2,56382 (−0,10 %) | (−3,951; 6,895) → (15,626; 20,424) | 2,56631, hasta (15,33; 20,41) |
| `modelo.ogr` del banco | 633 | 2,56640 (+0,003 %) | → (15,343; 20,413) | |

## 3. Test

`tests/test_block_plane_from_ground_v1552.py`. Es una solución cerrada: la cuña plana de Culmann (1866),
`F = (cL + W cosα tanφ) / (W sinα)`. Spencer cumple el equilibrio de fuerzas en cada dovela y todas las bases están
sobre el mismo plano, así que su factor es el del bloque: 1,546410 en los dos. Para que el método reciba la
tolerancia del proyecto, la búsqueda se construye con `build_search`. Si se construye a mano, el método lleva la
tolerancia por defecto (0,005) y daba 1,54623. Sin el cambio no sale ninguna válida. Los 160 tests de bloques
siguen en verde.

## 4. Pendiente

En el banco: el 110 con `correr_no_circular.py`, y comprobar que 20, 75 y 52 no se mueven. El 109 sí puede moverse:
sus juntas terminan en el terreno, y una que se toma entera con los dos extremos sobre él es ahora un plano válido
(se verá en D482).
