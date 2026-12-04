# Censo de campos enumerados — v0.1.192 (D154)

Qué hace cada clase del modelo cuando un campo que es una enumeración
recibe una **cadena** en vez de un miembro, construyéndola en código (tests,
guiones, `_tools/`). El cargador de `.ogr` convierte en todas ellas, así que
un modelo leído de disco nunca tiene el problema; lo que se censa es el
camino en código.

> Sin marcas comerciales, según la regla de `docs/reference/`.

---

## 1. Lo que motivó el censo

D154: `Material(pore_pressure="water_table")` guardaba la cadena, toda
comparación `== PorePressureType.WATER_TABLE` salía `False` y el talud se
evaluaba **seco**, sin excepción ni aviso. Sobre el círculo publicado del 059
con Spencer: **1,0886090318268722** con la cadena frente a
**0,5592600533686025** con el enum (+94,6 %). Y `to_dict()` reventaba después
con `AttributeError`, o sea al **guardar**, cuando el número equivocado ya se
había calculado. La ficha pedía, antes de decidir el alcance, mirar si las
demás clases tienen el mismo agujero.

## 2. Cómo se hizo

- **Barrido en tiempo de ejecución**, no una lista a mano: todos los
  `dataclass` de `ogr_core`, `ogr_slip2d` y `ogr_fem2d` cuyos campos están
  anotados con una `Enum`, resolviendo cada anotación campo a campo. Resolver
  las anotaciones de golpe (`typing.get_type_hints`) **perdía `Material` y
  `SupportInstance`**, porque tienen referencias adelantadas que no se
  resuelven en su módulo; el primer barrido dio 13 clases y el bueno **17**.
- **Efecto de la cadena**, ejecutado donde la clase se construye sin contexto
  y leído en el código donde hace falta un modelo entero (se dice cuál es cuál).
- **Llamadores**: grep de construcciones y asignaciones con cadena en el
  repositorio y en el banco (`_tools/`, los 99 `construir_modelo.py` y las
  instantáneas de `Evaluaciones/`). **Cero cadenas** en todos: 55 argumentos
  `pore_pressure=PorePressureType.X` en 31 archivos de tests, 42 en los
  `construir_modelo.py` vivos y 7 en `_tools/`, todos enums o expresiones que
  devuelven un enum.

## 3. Resultado

Ninguna de las 17 clases convierte en el constructor. Por efecto:

| Clase | Campo(s) | Con una cadena | Cómo se sabe |
|---|---|---|---|
| `Material` | `pore_pressure` | **silencioso**: talud seco (+94,6 % en el 059); `to_dict` y `tooltip_html` revientan | ejecutado |
| `SupportInstance`, `SupportPattern` | `orientation` | **silencioso**: cae al `return axis_angle` final (`support_integration.py:935-954`), o sea paralela al soporte | código |
| `SupportInstance`, `SupportPattern` | `force_application` | **silencioso**: `"active"` no es `ForceApplication.ACTIVE` y el soporte se trata como **pasivo** (`support_integration.py:1435`) | código |
| `TensionCrackProperties` | `mode` | **silencioso**: `"filled"` da el nivel en el FONDO de la grieta (4,0) en vez de arriba (10,0); `"percent_filled"` al 50 % igual | ejecutado |
| `LineLoad`, `DistributedLoad` | `orientation` | **silencioso**: `"horizontal"` da (0, −1), vertical, en vez de (1, 0); `"angle_from_horizontal"` a 30° igual; `to_dict` revienta | ejecutado (`LineLoad`) |
| `DistributedLoad` | `distribution` | **silencioso sólo si hay `magnitude_2`**: `"constant"` no es `CONSTANT`, así que `pressure_at` interpola de `magnitude_1` a `magnitude_2` (`loads.py:64`); sin `magnitude_2` devuelve `magnitude_1` y no se nota | código |
| `HydraulicProperties` | `model` | **silencioso**: `"van_genuchten"` da kr = 1,0 a 50 kPa de succión en vez de 0,0103 (97× la conductividad); `to_dict` revienta | ejecutado |
| `HydraulicProperties` | `simple_soil_type` | **silencioso**: con el modelo simple, `"clay"` lee el suelo general: kr a 50 kPa 0,3162 en vez de 0,8577; `to_dict` revienta | ejecutado (OGR-Core, 0.2.17) |
| `Boundary` | `btype` | **ruidoso**: `AttributeError` en su `__post_init__` (lee `default_color`). Además se serializa por NOMBRE (`BoundaryType[...]`), no por valor | ejecutado |
| `WaterPressureGrid` | `declared_type` (`value_type` es un `InitVar` que ya convertía desde v0.1.202) | **silencioso**: no es el miembro, y la comprobación de `analysis_runner.py:245` ve una discrepancia con su método que no existe | código (OGR-Core, 0.2.17) |
| `Units` | `failure_direction` | **silencioso**: `"L2R"` no es `LEFT_TO_RIGHT` y el talud se lee de derecha a izquierda (`failure_direction.py:49`) | ejecutado (OGR-Core, 0.2.17) |
| `Units` | `system`, `time`, `permeability` | `to_dict` revienta (al guardar) | ejecutado (OGR-Core, 0.2.17) |
| `SeismicRecord` | `source_unit` | `to_dict` revienta (al guardar); no entra en ningún cálculo: el registro se guarda en g | ejecutado (OGR-Core, 0.2.17) |
| `Distribution` | `dist_type` | **silencioso**: `"uniform"` muestrea la media, 10, cada vez (con el miembro, 7,806 con la semilla 1); `"none"` cuenta como aleatoria; `"lognormal"` no detecta una media negativa | ejecutado (OGR-Core, 0.2.17) |
| `RandomVariable` | `kind` | **silencioso** en `get_value`/`set_value` (la variable no se aplica); `key` y `to_dict` revientan | código (OGR-Core, 0.2.17) |
| `Annotation` | `kind` | **silencioso**: `"rectangle"` no es cerrado y su contorno son los dos puntos dados, no los cinco del rectángulo | ejecutado (OGR-Core, 0.2.17) |
| `FocusObject` (`ogr_core`) | `kind` | **ruidoso**: `KeyError` en `valid` y en `accepts_circle` | ejecutado (OGR-Core, 0.2.17) |
| `DxfLayerInfo` | `kind`, `proposed_kind` | **silencioso**: `"ignore"` da una capa reconocida | ejecutado (OGR-Core, 0.2.17) |
| `NodeBC` (hoy `ogr_core.fem.seepage_data`) | `bc_type` | **silencioso**: `"total_head"` no es `TOTAL_HEAD`, `of_type` no lo encuentra y el nodo queda libre en el solver de filtración (`seepage.py:404`) | ejecutado (OGR-Core, 0.2.17) |
| `LineLoad`, `DistributedLoad` (fuera del censo de 0.1.192) | `action` | el tercer campo enumerado de las dos, que el barrido de 0.1.192 no listó | OGR-Core, 0.2.17 |
| `BlockObjectSpec` (fuera del censo de 0.1.192) | `kind`, `left_point`, `right_point` | **silencioso**: una `"polyline"` cae al muestreo de una Line en la búsqueda por bloques (`search.py:6235-6252`); `to_dict` revienta | código (OGR-Core, 0.2.17) |

**`ProjectSettings` sigue el convenio contrario** y no entra en la tabla: sus
campos «enumerados» (`GroundwaterSettings.method`,
`SearchSettings.surface_type`, `search_method`, `weak_layer_handling`,
`MethodsSettings.enabled_methods`) están anotados `str` y guardan `.value`.
Ahí el error simétrico es pasar un **miembro**: compara distinto y `asdict`
metería un objeto `Enum` en el JSON. La interfaz ya se protege con
`getattr(method, "value", method)` (`grid_dialogs.py:555`, `:590`).

## 4. Respuesta

- **`Material.pore_pressure`: corregido en v0.1.192.** `Material.__setattr__`
  convierte con `PorePressureType(value)` —la conversión del propio cargador,
  así que no es una regla nueva— tanto al construir (el `__init__` del
  dataclass asigna por `setattr`) como en cualquier asignación posterior, que
  un `__post_init__` habría dejado abierta. Un miembro se devuelve a sí mismo;
  una cadena inválida (`"WATER_TABLE"`, `"piezo_line"`, `None`) falla con
  `ValueError` en la línea que la escribe. Test:
  `tests/test_material_enum_coercion_v1192.py`.
- **Las seis clases silenciosas (`SupportInstance`, `SupportPattern`,
  `TensionCrackProperties`, `LineLoad`, `DistributedLoad`,
  `HydraulicProperties`): reportadas como D183, no corregidas** por decisión
  del propietario, para no ensanchar una tanda de cinco fichas. Nadie les pasa
  cadenas hoy, así que su arreglo tampoco movería un dígito; lo que falta es
  revisar antes los valores por defecto por tipo de los soportes
  (`_default_orientation`, `_default_application`) y los lectores tolerantes
  (`fa.value if hasattr(fa, "value") else str(fa)`, `support.py:327`), que
  sugieren que alguna vez circularon cadenas por ahí.
- **`Boundary`: sin cambio.** Falla ruidosamente, que es lo que la ficha pide.
- **Las nueve no medidas**: quedan en D183 con su columna en blanco. Que no
  se haya medido no quiere decir que sean inocuas.

## 5. Por qué el arreglo de `Material` no mueve ningún número

Por identidad y no por muestreo: (1) `PorePressureType(miembro)` **es** el
miembro, así que todo llamador que ya pasaba un enum recibe exactamente el
mismo objeto; (2) el censo de llamadores da **cero** cadenas en el
repositorio y en el banco; (3) el banco carga sus modelos por `from_dict`, que
ya convertía. Lo único que cambia de comportamiento es lo que antes estaba
mal: una cadena válida ahora da el talud mojado, y una inválida revienta donde
se escribe en vez de al guardar.

## 6. Cierre en OGR Core 0.2.18 (D183, Slip2D 0.1.538)

La columna que faltaba la midió la sesión de OGR-Core con v0.2.17 el
2026-12-03 (su `docs/changelog/CHANGELOG_v0.2.18.md`, sección 0), y es la
de la tabla de arriba, con la fuente en la última columna. Su barrido en
tiempo de ejecución de los `dataclass` del núcleo encontró dos clases que este
censo no tenía (`NodeBC` en su sitio de hoy y `BlockObjectSpec`) y el campo
`action` de las cargas.

El arreglo es el de `Material` (§4), en el núcleo: `ogr_core/enum_fields.py`,
un decorador de clase que pone un `__setattr__` con la conversión del
cargador (`read_enum`): un miembro vuelve igual, un valor válido da su
miembro, y lo demás lanza `ValueError` en la línea que lo escribe, al
construir y al asignar; `or_none` respeta `None` donde significa «lo del
tipo». Lo llevan todas las silenciosas y las que revientan al guardar:
`LineLoad`, `DistributedLoad`, `TensionCrackProperties`,
`HydraulicProperties`, `SupportInstance`, `SupportPattern`,
`WaterPressureGrid`, `Units`, `Distribution`, `RandomVariable`,
`Annotation`, `DxfLayerInfo`, `NodeBC` y `BlockObjectSpec` (las dos últimas,
con el OK de la propietaria). Sin cambio: `Boundary`, `FocusObject` y
`SeismicRecord` (ruidosas), y el convenio `str` de `ProjectSettings`.

Los soportes se midieron antes de tocarlos, como pedía D183: ningún camino
vive de la cadena. `_default_orientation` y `_default_application` devuelven
miembros, y el lector tolerante (`support.py:337` en 0.2.17) es el de
`SupportType._force_application`, un atributo del TIPO de soporte, que queda
fuera por decisión de la propietaria. No mueve ningún número, por la misma
identidad de §5.
