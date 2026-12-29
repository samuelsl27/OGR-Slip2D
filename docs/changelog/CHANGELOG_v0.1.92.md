# OGR Slip2D v0.1.92 — Bishop tomaba momentos respecto a un centro que no existe

`Σ W·senα` dividido por `Σ Q` es un cociente de momentos **sólo en un
círculo**, donde el radio es el mismo para todas las dovelas y se cancela
arriba y abajo. En una polilínea cada base tiene su brazo, y la normal deja de
apuntar al eje, así que aporta un momento propio para el que esa forma no
tiene término.

| superficie no circular de referencia | antes | ahora |
|---|---|---|
| Ej_1 (0,922931) | +2,01 % | **−0,01 %** |
| Ej_2 (1,42443) | +4,06 % | **−0,15 %** |

**Ningún círculo se ha movido.** Comprobado sobre 1385 círculos de las dos
rejillas de referencia contra el código de v0.1.91: **cero diferencias**,
delta peor `0.000e+00`.

---

## 1 · Cómo se encontró, y las tres veces que me equivoqué antes

El banco de pruebas no circular de esta versión —dos superficies dibujadas a
mano en el programa de referencia, con su factor de seguridad en los siete
métodos— dio el diagnóstico de golpe: seis métodos dentro del 1 %, Bishop
fuera. Y con un síntoma que señalaba la causa: **Bishop daba casi exactamente
el valor de Spencer** (0,94146 contra 0,94135 en Ej_1), cuando la referencia
los separa un 2 %. Sin brazos, Bishop degenera hacia el equilibrio de fuerzas
y deja de ser Bishop.

En v0.1.91 intenté arreglarlo y **salió peor tres veces**: +6,25 %, −13,55 % y
−8,33 %. Las tres veces por un signo, nunca por la física. Por eso no se
publicó nada entonces.

### Lo que faltaba, y dónde estaba

**En la ayuda local de la referencia**, la página que explica cómo añadir un
eje: se puede fijar **un punto para el equilibrio de momentos** de todas las
superficies de una búsqueda por bloques o por camino; si no, el programa
**calcula uno para cada superficie no circular**.

**En su documentación web**, la pieza que mis intentos omitían: tiene en cuenta
que **la normal no pasa por el centro de giro**, y calcula el brazo de cada una.

En un círculo la normal pasa por el centro y su momento es cero; en una
polilínea no. Yo sólo le daba brazo al cortante.

**Y medido aquí**, porque no está documentado en ninguna parte: cómo se
construye el eje automático. El archivo de resultados de una superficie no circular publica
`xc, yc, r`, y esos campos son el eje:

```
cuerda = salida − entrada
eje    = punto medio de la cuerda + rot90(cuerda)      rot90: (x,y) → (−y,x)
r      = distancia MEDIA del eje a los vértices        (valor de presentación)
```

| | construido | publicado | diferencia |
|---|---|---|---|
| Ej_1 | (82,5 , 72,5) | (82,500000825 , 72,500000825) | 1,2·10⁻⁶ |
| Ej_2 | (2,5 , 105,0) | (2,50000105 , 105,00000105) | 1,5·10⁻⁶ |

El residuo es el **mismo desplazamiento en x y en y** en los dos casos, unos
6,3·10⁻⁹ de la diagonal del modelo: ruido de su código, no otra construcción.
Y `r` no es el radio de ningún círculo por los extremos — eso daría 48,09
frente al 47,21 publicado.

### El error de verdad no era ninguna de esas cosas

Con el eje correcto y el momento de la normal incluido, Ej_2 salía a −0,14 %
y **Ej_1 a −8,33 %**. Un fallo condicional entre un talud que rompe de
izquierda a derecha y otro al revés.

La causa: usaba `s.base_angle` **crudo** en el equilibrio vertical de la
dovela, donde va el ángulo **normalizado por el sentido de deslizamiento**, el
mismo que ya usa `m_α`. Con `sgn = −1` el seno cambia de signo y el término
`S·senα` se suma donde debía restar.

## 2 · Escrito para que no vuelva a torcerse un signo

El equilibrio va como **suma de productos vectoriales**: el momento de una
fuerza `F` aplicada en `P` respecto a `O` es `(P−O) × F`. Los signos salen de
la geometría, no de mi cabeza — que es de donde salieron mal tres veces.

El único signo que aún había que elegir tampoco se elige: **el bloque gira en
el sentido del momento de su propio peso** respecto al eje, la velocidad de
cada base sale de ese giro, y el cortante se opone a ella.

## 3 · Por qué la rama circular no se toca

La forma circular se queda **exactamente como estaba**, y el camino general se
usa sólo cuando la superficie no es un círculo. No es prudencia: las dos **no
son bit a bit iguales** ni deberían serlo. La fórmula circular idealiza la
base de cada dovela como un **arco** de brazo `R`; la general toma la **cuerda
recta** que el rebanador construye de verdad. La diferencia es O(θ²) por
dovela —0,055 a 0,067 % con 25 dovelas— y es una elección de modelo, no un
error. Aplicar la general a los círculos habría movido cada resultado validado
medio por mil a cambio de nada.

Esa comparación sirvió además de auto-verificación: que la forma general
reprodujera la circular **dentro de la diferencia arco-cuerda predicha** fue la
primera señal de que ya estaba bien, antes de mirar ningún valor de
referencia.

## 4 · La puerta, verificada y no argumentada

1. **Identidad en círculos**: 1385 círculos de las dos rejillas, evaluados con
   el código de v0.1.91 y con éste. Cero diferencias.
2. **Las dos superficies** dentro del 0,5 %, la misma tolerancia que los otros
   métodos de momentos.
3. **Ningún otro método empeora**: el banco de los siete pasa entero, y los
   cinco casos publicados y ACADS también.

## 5 · Add Axis, automático y manual

`SearchSettings.axis_x` / `axis_y`, `None` por defecto = automático, uno por
superficie. Fijados, se usan para **todas** las no circulares, como en la
referencia. Acción de menú *Define Moment Axis…* y *Reset Moment Axis*
(regla 3), con su español (regla 2).

Existe porque la construcción automática es un punto **razonable, no
correcto**: no hay tal cosa como «el centro de rotación» de una polilínea.
Quien compare una familia de superficies no circulares las quiere medidas
todas respecto al mismo punto, o los factores de seguridad no son comparables
entre sí.

Tres cosas se comprueban además de que mueve el número (regla 7):

- **Medio eje no es un eje**: fijar sólo `x` deja la superficie en su eje
  automático, en vez de emparejar el valor con una `y` automática — eso sería
  un ajuste que se aplica a medias.
- **Un círculo lo ignora**: tiene centro propio. Si no, teclear un eje para un
  estudio no circular movería todos los resultados circulares validados.
- La acción llega desde el menú.

## 6 · Lo demás

**El banco no circular** (`tests/test_noncircular_validation_v192.py`): los
siete métodos sobre las dos superficies. Es lo que le faltaba a todo el camino
no circular — **lo que v0.1.89 cambió del rebanado no se apoyaba en nada**.
Guarda también, como regresión, que Bishop y Spencer vuelvan a separarse: es
mejor test que el factor de seguridad solo, porque cazaría un cambio que
moviera los dos a la vez.

**La regla de radios, cerrada.** Los modelos con los Slope Limits metidos a
x = 20/100 y −20/85 distinguen por fin las cuatro lecturas posibles:

| lectura | Ej_1 | Ej_2 |
|---|---|---|
| `d_max` a los **puntos límite** | 5·10⁻¹⁴ ✔ | 5·10⁻¹⁴ ✔ |
| `d_max` a los extremos del perfil | error 10,0 m | error 23,5 m |

Sigue sin distinguirse, y se dice: si `d_min` se mide sobre el perfil recortado
o el completo. Aquí da idéntico porque en esas rejillas el punto más cercano
cae dentro de los límites en todos los centros.

**`AutoRefineSearch`**, reportado sin corregir en v0.1.88 por falta de dato:
recortaba los Slope Limits filtrando vértices. Ahora hay medición, así que se
aplica el mismo recorte interpolado que `GridSearch`.

**Una traducción duplicada** que metí en v0.1.91: `'Copy'` estaba dos veces en
el diccionario español.

---

## Archivos

- `ogr_slip2d/surface.py` — `moment_axis()`, con la construcción medida.
- `ogr_slip2d/methods/bishop.py` — `_general_moment_fos()` para superficies no
  circulares; la rama circular intacta.
- `ogr_core/project/settings.py` — `axis_x` / `axis_y`.
- `ogr_gui/main_window.py`, `ogr_gui/i18n/__init__.py` — las dos acciones.
- `ogr_slip2d/search.py` — `AutoRefineSearch` recorta interpolando.
- `tests/test_noncircular_validation_v192.py` — nuevo, 17 casos.
- `tests/test_grid_radius_rule_v188.py` — los modelos de *Define Limits*.

## Probado

- Suite entera sin argumentos.
- La puerta del §4, las tres condiciones.
- El banco no circular y los casos de la regla de radios.

## Sin probar

- **Sísmico, agua y soportes sobre superficies no circulares.** El camino
  general los trata como momentos respecto al eje, que es la misma estática,
  pero las superficies de referencia no llevan ninguno de los tres, así que
  ese término descansa sólo en la deducción. Está dicho en el código, donde
  toca.
- El aspecto del eje en pantalla: no se dibuja todavía. Va con *Add Surface*
  en v0.1.93.
