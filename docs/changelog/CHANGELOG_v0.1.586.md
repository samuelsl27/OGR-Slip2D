# OGR Slip2D v0.1.586

**D501: el procedimiento generalizado de dovelas de Janbu** (Janbu 1954, 1973; GPS), método nuevo
`janbu_generalized` con su línea de empujes (`advanced.janbu_gps_thrust_ratio`, 1/3 por defecto, OGR-Core 0.2.32).
Hace el equilibrio de fuerzas de cada dovela y el de momentos de cada dovela con la línea de empujes. Validado
contra Cheng y Lau (2014), fig. 2.4 y tabla 2.6.

## 0. Lo que se encontró

- **La fórmula, rederivada con los signos de este programa.** Duncan, Wright y Brandon (2014) imprimen
  X = −E tan θ_t + h_t dE/dx (ec. 6.82) en su convenio. Con E la fuerza horizontal que la masa de la izquierda
  hace sobre la de la derecha (+x) y X la vertical (+y), los momentos de una dovela sobre el centro de su base
  dan **X = E tan α_t + h_t dE/dx**, con α_t la inclinación de la línea de empujes. Da X = 0 con una línea
  horizontal y E constante. Se aplica en diferencias centradas, como su ec. 6.83.

  En el estado convergido, los momentos de las fuerzas entre dovelas sobre el centro de cada base cierran:
  - al 0,6 % de b·máx|E| en las dovelas del talud;
  - al 7 % en las dos de la arista del ejemplo, donde la diferencia centrada es tosca.

  Duncan, Wright y Brandon lo advierten: el método «satisface el equilibrio de momentos solo de modo
  aproximado».
- **El ejemplo de Cheng y Lau se reproduce dovela a dovela,** con los cortes del libro (ocho de 0,625 m en la
  cara y dos de 1 m en la coronación).
  - Los ángulos, longitudes y presiones de la base coinciden con su tabla.
  - Los pesos coinciden con **γ = 18**, no con el 19 que dice el texto: la tabla está calculada con 18.
  - La única diferencia es la presión de la última dovela: el libro da 0,36 kPa y OGR 0, porque el centro de
    su base queda por encima del freático.

  Con ese modelo los métodos que OGR ya tenía dan las cifras del libro:

  | Método | Libro | OGR |
  |---|---|---|
  | Morgenstern-Price / Spencer | 1,028 | 1,0280 |
  | Bishop | 1,023 | 1,0255 |
  | Janbu simplificado | 0,9971 | 1,0000 |
  | Factor de corrección de Janbu | 1,0402 | 1,0402 |

  **Janbu generalizado da 1,0285 frente a 1,024 (+0,44 %).** Su cociente con Janbu simplificado, 1,0285, es el
  del libro (1,0235/0,9971 = 1,0265) al 0,2 %. Converge en 7 iteraciones exteriores; el libro lista 8 después
  de las tres de Janbu simplificado.
- **La iteración de las fuentes puede diverger.** En el EM08, el manual de ingeniería nº 8 de otra referencia (muro de gravedad, banco G5 002, 50
  dovelas sobre el círculo de Bishop de OGR) el factor fue 1,864, 1,845, 1,880, 1,899, 2,48 y 3,53, y después
  el equilibrio de fuerzas no encontró raíz. Es la «convergencia relativamente pobre» que avisan Cheng y Lau.
  - Se probó primero una relajación adaptativa (dividir ω cuando crecía el cambio del factor) y se descartó:
    ω cayó a su suelo y la iteración se arrastró sin converger en 100 pasos.
  - Lo que se queda son intentos sucesivos desde Janbu simplificado, con ω = 1, 0,5, 0,3 y 0,15, y el primero
    que converge es la respuesta (`RELAXATIONS`).
  - Amortiguar no mueve el punto fijo: en el ejemplo de Cheng, ω = 1 y ω = 0,3 dan el mismo factor a 1e-5.
  - Con la ec. 6.83 tal cual, el EM08 converge en 1,85654 con ω = 0,3 tras 82 pasos.
- **Con dovelas finas, la ec. 6.83 no tiene solución iterable.** El terraplén sin drenaje de
  `test_moment_axis_v1126` (círculo profundo, caras de unos 20 m) da:

  | Dovelas | Spencer | Ec. 6.83 tal cual |
  |---|---|---|
  | 20 | 1,3149 | 1,3128 |
  | 50 | 1,3056 | 1,3053 |
  | 80 y 150 | — | nada, con ningún ω |

  El EM08 con 150 dovelas tampoco converge. Anderson (cuasi-Newton sobre el mismo punto fijo) tampoco lo
  resuelve. La causa es la diferencia centrada entre caras vecinas: X recibe h_t (E_{k+1} − E_{k−1})/2dx, una
  ganancia h_t/2dx sobre los modos cortos de E, que con dovelas de 0,5 m bajo caras de 20 m vale decenas, y
  con autovalores grandes ninguna amortiguación converge.

  Lo que se queda (`THRUST_HEIGHT_STENCIL`) es la misma ecuación continua (6.82), en diferencias centradas
  **entre las caras más próximas separadas al menos una altura de la línea de empujes**. Donde las dovelas son
  así de anchas, que es el caso de los cálculos a mano de las fuentes, es la ec. 6.83: con los cortes de Cheng
  el factor es el mismo al último dígito. Con ella:

  | Caso | Janbu generalizado | Spencer |
  |---|---|---|
  | Terraplén, 20 dovelas | 1,3146 | 1,3149 |
  | Terraplén, 50 dovelas | 1,3075 | 1,3056 |
  | Terraplén, 150 dovelas | 1,3060 | 1,3044 |
  | EM08, 50 dovelas | **1,8445** | — |
  | EM08, 150 dovelas | 1,8450 | — |
  | Cheng, 30 dovelas | 1,02332 | — |
  | Cheng, 100 dovelas | 1,02334 | — |

  El factor deja de depender del corte. Una separación de 2 h_t también es estable, pero se aparta un 1 % de
  la 6.83 en las 20 dovelas altas, donde esta coincide.
- **Converge linealmente.** El EM08 pide 50–80 equilibrios de fuerzas y el ejemplo de Cheng 7, frente a uno de
  Janbu simplificado. Con tolerancia 1e-10 no llega en sus iteraciones; con 1e-8, sí. Una búsqueda de miles de
  superficies con este método es decenas de veces más lenta que con los otros de la familia.
- **G5 002 frente a la cifra publicada.** El manual publica «Janbu» 1,80 sobre su crítico de Bishop (1,82). El
  círculo de OGR es otro (Bishop 1,8593), así que solo se comparan cocientes:
  - Janbu/Bishop, 0,992 en OGR frente a 0,989 publicado;
  - Spencer/Bishop, 0,9863 frente a 0,9835.

  Se anota en el banco; no es un test.
- **Lo que no se incluye.** Los momentos de las cargas exteriores sobre una dovela añaden términos a la
  ec. 6.82 (la nota 5 de Duncan, Wright y Brandon). Su texto los omite y este método también. Esas cargas
  entran exactas en el equilibrio de fuerzas, y en la estimación de X sin su momento.

## 1. Qué cambia

- `ogr_slip2d/methods/janbu_generalized.py`: `JanbuGeneralized`, una subclase de `PrescribedInclinationMethod`.
  - Su recursión de fuerzas es la de la familia con resultantes horizontales (θ = 0, que es Janbu simplificado)
    y con X como carga vertical conocida en cada dovela.
  - Apoyos, agua, sismo y el suelo de una base en tracción se toman como en el resto de la familia.
  - Publica `thrust_ratio`, `outer_iterations`, `relaxation` y `boundary_ratios` = X/E del estado resuelto, de
    donde la ventana de interpretación reconstruye sus fuerzas entre dovelas.
  - Si no converge, falla con su propio código.
- `methods/modified_swedish.py`, dos ganchos que dejan la familia bit a bit:
  - `_known_vertical_loads` (None);
  - `_solved_ctx`, el contexto de la marcha que resolvió la última superficie, con su orientación.
- `messages.THRUST_LINE_NOT_CONVERGED` (−111 en los datos en bruto) y `REASON_THRUST_LINE_NOT_CONVERGED`, con
  su castellano y su muestra.
- **Registro del método.** Se quitan `_PENDING` (`test_methods_page_v178`) y `pending`
  (`test_labels_spanish_v1321`), y la casilla de la página de métodos se enciende sola por el registro.
  Además:
  - `build_method` le pasa la relación;
  - va en `_PRESCRIBED_THETA_METHODS` (las fuerzas entre dovelas efectivas o totales también le valen);
  - va en `FORCE_METHODS` de las notas de soportes;
  - va en los métodos con línea de empujes de la ventana de interpretación;
  - en la CLI, los alias `janbu_gps` y `gps`;
  - en la guía del MCP;
  - en las ayudas de «Fuerzas entre dovelas» y de «Iteraciones máximas».

## 2. Pruebas

`tests/test_janbu_generalized_v1586.py` (15):

- las dovelas son las del libro;
- Janbu riguroso a 1 % de 1,024, su cociente con Janbu simplificado a 0,5 % del libro, y a 0,5 % de Spencer;
- los momentos de cada dovela cierran al 1 %;
- la línea de empujes mueve el factor, `build_method` la pasa y el análisis rechaza 1,0;
- una superficie que no se asienta falla con su código y da −111;
- EM08:
  - la iteración simple diverge, y un intento amortiguado converge entre Spencer y Bishop;
  - la amortiguación no mueve el punto fijo.
- la separación de una h_t: con 80 dovelas, sin ella no hay solución y con ella queda a 0,5 % de Spencer; con
  los cortes del libro es la ec. 6.83.

Tests que cuentan el registro: el «10» pasa a 11 en quince archivos, que ahora recorren también este método y
pasan con él. Además:

- `test_max_iterations_scope_v1173` y `test_steffensen_scope_v1174` lo ponen en sus grupos;
- `test_snowden_reference_v1229` también;
- `test_upward_load_v1241` le da 1e-8 en vez de 1e-10, por la convergencia lineal; la identidad se cumple bit
  a bit con las dos;
- `test_default_names_v1436` quita de la respuesta de `support_set` el campo nuevo `force_at_head` (0.1.584)
  antes de compararla con las palabras de la 0.1.435.

En la 0.1.584 se corrigen dos textos en castellano: «superficie de rotura», que es el término del proyecto, y el
punto decimal en «19.4».

Lista de comprobación de la guía de interfaz:

- **Identidad**: sin cambios.
- **Acción**: no aplica; el método es una casilla más de la página de métodos, alcanzable como las otras.
- **Diálogo**:
  - la casilla y la fila de la línea de empujes (0.1.584) se activan juntas;
  - textos con `tr()` y su español.
- **Resultado**: la línea de empujes y las fuerzas entre dovelas de la ventana de interpretación lo incluyen.
