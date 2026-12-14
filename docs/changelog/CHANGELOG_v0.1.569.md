# OGR Slip2D v0.1.569

**Fija OGR-Core v0.2.28.** Es la respuesta del núcleo a D488. La estratificación de un material
Anisotropic Linear o Snowden modificado que tiene superficie de anisotropía se lee en el segmento
que está en la vertical del punto (`bedding_angle_on_vertical`), y ya no en el más cercano. Desde esta
versión los soportes la leen así (`bedding_angle_at`, que llama el núcleo en `support/bond.py`). El
rebanador cambia en 0.1.570.

## 0. Lo que se encontró

- **La subida de la fijación no rompe ningún test.** En OGR-Core, antes de etiquetar, la suite entera
  de Slip2D (518a5bb, `--jobs 4 --dev-core`) salió sin ningún fallo. Ninguno de los tests que el pedido
  daba por perdidos cayó: `test_anisotropic_surface_v1126`, `test_snowden_bedding_v1218`,
  `test_support_bedding_v1231` y `test_base_on_contact_v1462`. Todas las superficies de anisotropía que
  esos tests llevan a un análisis o a un soporte son un solo segmento recto, y sobre un segmento recto la
  vertical y el más cercano dan el mismo ángulo.
- **Por esa misma razón, la suite no distinguía las dos reglas en los soportes.** Un mutante que
  devolviera `bedding_angle_at` al más cercano sobrevivía. El test de un pliegue entra en 0.1.570.
- **Las juntas del Generalized Anisotropic no cambian** (`surface_angles_at`,
  `joint_surface_angles_at`): siguen con el punto más cercano, porque para ellas la ayuda de la
  referencia lo dice así.

## 1. Qué cambia

- `pyproject.toml`: `ogr-core @ …@v0.2.28`, con su línea en el comentario de la fijación.
- `AGENTS.md`: la etiqueta nueva en sus dos sitios.
- El número de versión en los siete sitios.

## 2. Pruebas

- `.venv` con `ogr-core` 0.2.28 instalado desde la etiqueta (`pip install --no-deps --force-reinstall`).
- `tests/test_version_consistency_v176.py` y los vecinos de la anisotropía y de los soportes, en verde.
  La suite entera se pasa con 0.1.570.
