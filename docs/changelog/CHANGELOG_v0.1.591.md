# OGR Slip2D v0.1.591

**Fija OGR-Core v0.2.33.** Ningún número cambia: el núcleo nuevo solo corrige texto.

## 0. Lo que trae el núcleo

- **El docstring de `composite_strength`** (`ogr_core/materials/drawdown_envelopes.py`), que Slip2D pidió al cerrar D544
  (0.1.589).
  - **Lo que decía.** Defendía que el tope drenado del Corps of Engineers (1970) se lee con la tensión efectiva de
    *después* del desembalse. Es la lectura que 0.1.589 retiró, porque el EM 1110-2-1902 (apéndice G, G-2b(2) y el
    ejemplo G-5) dice lo contrario.
  - **Lo que dice ahora.** Que la función es puntual y que quien la llama decide la tensión:
    - para el Corps 1970, σ'fc, la tensión de consolidación de la etapa 1, sin tercera etapa;
    - para la tercera etapa de Duncan, Wright y Wong (1990), σ'd = N/l − u (G-3d, ecs. G-13 y G-14).
  - **El cuerpo de la función no cambia**, y el diff v0.2.32 → v0.2.33 lo confirma. Fuera de ese docstring, la
    etiqueta solo trae el número del núcleo, su changelog, el docstring de un test de OGR-Core y la fila de Slip2D en
    su `docs/consumidores.md`.
- **Los comentarios del código** que citan «OGR-Core 0.2.32» se quedan como están: nombran la versión que trajo cada
  campo, y esa no cambia.

## 1. Cambios

- `pyproject.toml` y `AGENTS.md` fijan `v0.2.33`.
- El `.venv` se reinstaló desde la etiqueta, con `--no-deps`.
- Los siete números de versión pasan a 0.1.591.

## 2. Pruebas

- **Suite entera con `--jobs 4`** contra el núcleo 0.2.33: la línea de cabecera dice
  `shared: ogr_core 0.2.33 … (installed)`.
  - Resultado: 8222 tests, 8220 pasados, 0 fallados, 2 omitidos, sin `Leaks` ni `Chunks died`, EXIT=0.
  - La última corrida en serie fue 6316ce1, y la siguiente toca a los 100 commits.
- **Archivos lentos que siguen fuera de `tests/_slow.txt`**, con lo que tardaron en esta corrida:
  - respread_v1573: 330 s;
  - generalized_child_water_v1247: 112 s;
  - optimize_weak_layer_v1528: 107 s;
  - design_pore_pressure_v1244: 103 s;
  - sarma_sweep_v1487: 99 s.

  La lista no se reescribe en esta versión.
