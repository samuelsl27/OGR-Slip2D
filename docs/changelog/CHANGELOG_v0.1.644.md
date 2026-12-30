# v0.1.644 — en el tema oscuro se ven la superficie consultada y las fuerzas de la dovela

## Qué se encontró

- El tema oscuro cambió el papel del lienzo y dejó el modelo con sus colores, a propósito (v0.1.316). Varias tintas de Interpretar
  no son un color del modelo, sino la tinta del papel blanco, y seguían siendo negras o casi (D578). Contraste mediano con lo que
  tenían debajo: el peso, 2,12; el empuje entre dovelas, 2,81; la normal, 1,20; el cortante entre dovelas, 1,58; el de la base, 1,10;
  los radios de la consulta, 1,94. El rótulo con el factor daba 1,15 sobre el papel desnudo. La referencia es 3 para un trazo y 4,5
  para un texto (WCAG 2.1, criterios 1.4.11 y 1.4.3).
- **Cambiar el color no bastaba.** Una superficie cruza el papel, los materiales y el mapa de centros, y ninguna tinta se lee sobre los
  tres. Por eso cada trazo lleva además un borde fino del tono contrario.

## Qué cambia

Solo en el tema oscuro, y en pantalla:

- **La superficie consultada, sus radios y su rótulo** toman la tinta clara del tema, con un borde oscuro. También la que se ve al pasar
  el ratón, que era gris oscura.
- **Las flechas de las fuerzas** conservan el color que las identifica y llevan un borde claro. También las de las cuñas de Sarma.
- El rótulo de la crítica, cuando se consulta, sigue en rojo, con borde claro.
- Contra lo que tienen debajo, el menor contraste es ahora 3,2, con el material de la demostración.

Cambiar de tema con Interpretar abierta los vuelve a pintar. *Exportar imagen* e *Imprimir* dan lo mismo desde los dos temas, y el tema
claro no cambia: 0 píxeles distintos en la vista, la dovela de cerca, la vista previa de la consulta y la figura exportada.

La pieza es `ogr_gui/canvas/inks.py`. El borde de una superficie es un elemento aparte y solo existe mientras se ve: pintarlo desde
Python se habría ejecutado con cada una de las miles de superficies de una búsqueda.

## Queda fuera

- **En el tema claro**, la normal y el cortante entre dovelas siguen por debajo de 3, y el cortante de la base se confunde con la
  superficie crítica, que también es roja. El borde lo resolvería; ahí decide la propietaria.
- El contorno exterior da 1,18 sobre el papel oscuro. Su color lo elige el usuario en *Opciones de visualización*.
- Con un material muy claro, el borde de las flechas baja a unos 2,5 contra el amarillo de la dovela. La flecha se sigue distinguiendo
  de su propio borde: 3,2 o más las cinco. El verde de U, en Sarma, da 2,9.

## Tests

- `tests/test_dark_result_strokes_v1644.py`: el contraste medido en la imagen, con y sin el trazo; la figura exportada, igual desde los
  dos temas; y el cambio de tema con la ventana abierta.
