# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
Internationalization (i18n) manager.

Lightweight in-memory translation system. Dictionaries are loaded at
startup; the user selects the active language via the Preferences dialog
and all ``tr()`` calls pick it up.

Why not use Qt Linguist .ts/.qm files? Because shipping a pure-Python
dict is much simpler for a young project, easier to edit without
compiling, and fully dynamic. We can switch to Qt Linguist later
without touching call-sites (``tr(...)`` signature stays the same).

Author: Samuel Sáez López
"""
from __future__ import annotations

from typing import Callable

_DICTS: dict[str, dict[str, str]] = {
    "en": {},  # English is the reference; keys == values
    "es": {
        # --- v0.1.82: Interpret — Data, Query y leyenda -------------
        # Terminología: «dovela» (slice), «superficie de rotura» (slip
        # surface), «grieta de tracción» (tension crack), «consulta»
        # (query), «línea de empujes» (line of thrust).
        '%d more were discarded before slicing, so they carry no error code and cannot be displayed.': '%d más se descartaron antes del dovelado, así que no llevan código de error y no se pueden mostrar.',
        # v0.1.445 (D420) -- the summary with nothing listed, and the
        # filter's "Error code:" when every rejection left no evaluation
        '%d were discarded before slicing, so they carry no error code and cannot be displayed.': '%d se descartaron antes del dovelado, así que no llevan código de error y no se pueden mostrar.',
        'No rejected surface can be displayed: they were discarded before slicing.': 'No se puede mostrar ninguna superficie rechazada: se descartaron antes del dovelado.',
        '%d surface(s) rejected of %d generated:': '%d superficie(s) rechazada(s) de %d generadas:',
        'A focus object also removed %d candidate(s) before they were analysed. They are in neither count above: the population stays comparable to an unfocused run.': 'Un objeto de foco retiró además %d candidata(s) antes de analizarlas. No están en ninguno de los recuentos anteriores: así la población sigue siendo comparable a la de un cálculo sin foco.',
        'Generation attempts: %d': 'Intentos de generación: %d',
        'Generation attempts: %d (%d rejected by the focus object)': 'Intentos de generación: %d (%d rechazados por el objeto de foco)',
        'All data': 'Todos los datos',
        'Data to plot:': 'Datos a representar:',
        'Error code:': 'Código de error:',
        'Factor of Safety Along Slope': 'Factor de seguridad a lo largo del talud',
        'Filter data:': 'Filtrar datos:',
        'Left slope intercept': 'Punto de corte izquierdo con el talud',
        'Minimum value in each bin': 'Valor mínimo en cada intervalo',
        'Number of bins:': 'Número de intervalos:',
        'Right slope intercept': 'Punto de corte derecho con el talud',
        'Select at least one slope intercept.': 'Selecciona al menos un punto de corte con el talud.',
        'Surfaces discarded before slicing are not counted here.': 'Las superficies descartadas antes del dovelado no se cuentan aquí.',
        'Surfaces with error code': 'Superficies con código de error',
        '%d quer(y/ies)': '%d consulta(s)',
        '%d rows copied to the clipboard': '%d filas copiadas al portapapeles',
        '%d surfaces for method %s. A negative value in place of the factor of safety is an error code.': '%d superficies para el método %s. Un valor negativo en lugar del factor de seguridad es un código de error.',
        '0 to 6': '0 a 6',
        'Add Query cancelled': 'Consulta cancelada',
        'Add Result Table (sortable)...': 'Añadir tabla de resultados (ordenable)...',
        'All Surfaces': 'Todas las superficies',
        'All valid surfaces — %d shown': 'Todas las superficies válidas — %d mostradas',
        'Back Analysis...': 'Retroanálisis...',
        'Base inclination': 'Inclinación de la base',
        'Base normal stress': 'Tensión normal en la base',
        'By factor of safety': 'Por factor de seguridad',
        'Copy': 'Copiar',
        'Data': 'Datos',
        'Data:': 'Datos:',
        'Delete Query...': 'Eliminar consulta...',
        'Distance along surface': 'Distancia a lo largo de la superficie',
        'Every valid slip surface analysed.': 'Todas las superficies de rotura válidas analizadas.',
        'Export Raw Data': 'Exportar datos brutos',
        'Export Raw Data...': 'Exportar datos brutos...',
        'Export Slice Data (CSV)...': 'Exportar datos de dovelas (CSV)...',
        'Filter Surfaces...': 'Filtrar superficies...',
        'Filter active — %d of %d surfaces shown. The global minimum is always kept.': 'Filtro activo — %d de %d superficies mostradas. El mínimo global se conserva siempre.',
        'Fit to results': 'Ajustar a los resultados',
        'Free Body Diagram of Slice...': 'Diagrama de sólido libre de la dovela...',
        'Global minimum surface': 'Superficie del mínimo global',
        'Graph Query': 'Graficar consulta',
        'Graph Query...': 'Graficar consulta...',
        'Graph SF Along Slope...': 'Graficar FS a lo largo del talud...',
        'Graph SF with Time...': 'Graficar FS con el tiempo...',
        'Horizontal axis:': 'Eje horizontal:',
        'Minimum Surfaces': 'Superficies mínimas',
        'Minimum surface at each grid centre — %d shown': 'Superficie mínima en cada centro de la rejilla — %d mostradas',
        'Mobilised shear stress': 'Tensión tangencial movilizada',
        'No queries to delete.': 'No hay consultas que eliminar.',
        'No results to export.': 'No hay resultados que exportar.',
        'No results to query.': 'No hay resultados que consultar.',
        'No valid surfaces.': 'No hay superficies válidas.',
        'Number of surfaces:': 'Número de superficies:',
        'Only the N lowest': 'Solo las N más bajas',
        'Pick the surface to query — Esc to cancel': 'Selecciona la superficie que quieres consultar — Esc para cancelar',
        'Query': 'Consulta',
        'Query %d': 'Consulta %d',
        'Query Invalid Surfaces': 'Consultar superficies no válidas',
        # v0.1.420 (D360) -- un modo, marcado mientras dura
        'Query Slice Data': 'Consultar datos de dovela',
        'Slice query ended.': 'Consulta de dovelas terminada.',
        'Query added — %s': 'Consulta añadida — %s',
        'Restore the default factor-of-safety range: 0 to 6 in 24 intervals of 0.25.': 'Restaurar el rango por defecto del factor de seguridad: 0 a 6 en 24 intervalos de 0,25.',
        'Save...': 'Guardar...',
        'Set the range from the values actually present, once.': 'Fijar el rango a partir de los valores presentes, una sola vez.',
        'Shear strength': 'Resistencia al corte',
        'Show Line of Thrust': 'Mostrar línea de empujes',
        'Show Slices': 'Mostrar dovelas',
        'Show Values Along Surface...': 'Mostrar valores a lo largo de la superficie...',
        'Show the factor of safety, radius and centre in a floating label while picking a query.': 'Mostrar el factor de seguridad, el radio y el centro en una etiqueta flotante al seleccionar una consulta.',
        'Showing %d of %d surfaces.': 'Mostrando %d de %d superficies.',
        'Slice number': 'Número de dovela',
        'Slice weight': 'Peso de la dovela',
        'Summary of Invalid Surfaces...': 'Resumen de superficies no válidas...',
        'Supplemental Contours': 'Isolíneas complementarias',
        'Support Force Analysis...': 'Análisis de la fuerza de soporte...',
        'Surfaces Crossing Point...': 'Superficies que pasan por un punto...',
        'Text during Query': 'Texto durante la consulta',
        'The line of thrust is only defined for methods that resolve the interslice forces (Spencer, GLE/Morgenstern-Price, Lowe-Karafiath, Corps of Engineers, generalized Janbu).': 'La línea de empujes solo está definida para los métodos que resuelven las fuerzas entre dovelas (Spencer, GLE/Morgenstern-Price, Lowe-Karafiath, Corps of Engineers, Janbu generalizado).',
        'The lowest factor of safety at each slip-centre grid point.': 'El menor factor de seguridad en cada punto de la rejilla de centros.',
        'The queried surface has no slice data.': 'La superficie consultada no tiene datos de dovelas.',
        'While picking a query, show the error code of centres where no valid surface could be computed.': 'Al seleccionar una consulta, mostrar el código de error de los centros donde no se ha podido calcular ninguna superficie válida.',
        'X coordinate': 'Coordenada X',
        'no valid slip surface at this centre': 'ninguna superficie de rotura válida en este centro',

        # --- v0.1.57: M6 -------------------------------------------
        '(pick a lithology)': '(elige una litología)',
        '(pick a rock mass description)': '(elige una descripción del macizo)',
        '(pick an excavation method)': '(elige un método de excavación)',
        'Calculate mb, s and a from GSI, the intact rock constant mi and the disturbance factor D.': 'Calcular mb, s y a a partir del GSI, la constante de roca intacta mi y el factor de alteración D.',
        'Calculated': 'Calculado',
        'Close Window': 'Cerrar ventana',
        'Disturbance factor D:': 'Factor de alteración D:',
        'GSI and D are judgement-based: use the descriptions above rather than a remembered number. Equations from Hoek, Carranza-Torres and Corkum (2002).': 'El GSI y D dependen del criterio del técnico: usa las descripciones de arriba en lugar de un número recordado. Ecuaciones de Hoek, Carranza-Torres y Corkum (2002).',
        'GSI...': 'GSI...',
        'GSI:': 'GSI:',
        'Input': 'Entrada',
        'Parameter Calculator': 'Calculador de parámetros',
        'Untitled': 'Sin título',
        'Use these values': 'Usar estos valores',
        'mi:': 'mi:',

        # --- v0.1.56: menús menores ---------------------------------
        '%d support(s) ungrouped; each can now be edited on its own.': '%d soporte(s) desagrupados; ahora cada uno puede editarse por separado.',
        '%d: %s': '%d: %s',
        'Bitmap': 'Mapa de bits',
        'Both': 'Ambos',
        'Check for Updates...': 'Buscar actualizaciones...',
        'Copy Image will use a bitmap.': 'Copiar imagen usará un mapa de bits.',
        'Copy Image will copy an SVG, which stays sharp when the figure is enlarged.': 'Copiar imagen copiará un SVG, que se mantiene nítido al ampliar la figura.',
        # v0.1.638 (D562)
        'Canvas image copied to clipboard as SVG, and as a bitmap for the programs that do not paste SVG.': 'Imagen del lienzo copiada al portapapeles como SVG, y como mapa de bits para los programas que no pegan SVG.',
        'Image exported as SVG to {0}': 'Imagen exportada como SVG en {0}',
        'Could not read the project: %s': 'No se ha podido leer el proyecto: %s',
        'Could not write the image.': 'No se ha podido escribir la imagen.',
        'Displacement in x:': 'Desplazamiento en x:',
        'Displacement in y:': 'Desplazamiento en y:',
        'Distributed %d: %.3g kPa': 'Distribuida %d: %.3g kPa',
        'Export Image': 'Exportar imagen',
        'Image exported: %d × %d px to %s': 'Imagen exportada: %d × %d px a %s',
        'Import Properties': 'Importar propiedades',
        'Import:': 'Importar:',
        # v0.1.439 (D421) -- the numbering said only when it happened
        'Imported %d material(s) and %d support type(s).': 'Importados %d material(es) y %d tipo(s) de soporte.',
        '%d name(s) were numbered so that no two are the same.':
            '%d nombre(s) se han numerado para que no se repitan.',
        'Line %d: %.3g kN/m': 'Lineal %d: %.3g kN/m',
        'Load modified.': 'Carga modificada.',
        'Load:': 'Carga:',
        'Magnitude at the far end:': 'Magnitud en el extremo opuesto:',
        'Modify Load': 'Modificar carga',
        'Modify Load...': 'Modificar carga...',
        'Modify Support': 'Modificar soporte',
        'Modify Support...': 'Modificar soporte...',
        'Move Support': 'Mover soporte',
        'Move Support...': 'Mover soporte...',
        'No support belongs to a pattern. Patterns are created with Add Support Pattern.': 'Ningún soporte pertenece a un patrón. Los patrones se crean con Añadir patrón de soportes.',
        'No support types are defined.': 'No hay tipos de soporte definidos.',
        'Picture Format': 'Formato de imagen',
        'Print Preview...': 'Vista previa de impresión...',
        'Releases are published at opengeorock.org. This command does not contact any server: nothing is sent from your machine.': 'Las versiones se publican en opengeorock.org. Este comando no contacta con ningún servidor: no se envía nada desde su equipo.',
        'Support modified.': 'Soporte modificado.',
        'Support moved by (%.3f, %.3f)': 'Soporte movido (%.3f, %.3f)',
        'Support type:': 'Tipo de soporte:',
        'There are no loads to modify.': 'No hay cargas que modificar.',
        'There are no supports to modify.': 'No hay soportes que modificar.',
        'There are no supports to move.': 'No hay soportes que mover.',
        'There is nothing to export.': 'No hay nada que exportar.',
        'The page could not be drawn: {0}': 'No se ha podido dibujar la página: {0}',
        'This is OGR Suite %s.': 'Esto es OGR Suite %s.',
        'Ungroup Support Pattern': 'Desagrupar patrón de soportes',
        'Vector (SVG)': 'Vectorial (SVG)',
        'Width in pixels:': 'Anchura en píxeles:',

        # --- v0.1.55: foco, optimización y límites ------------------
        # v0.1.432 (D399) -- after the kind of the object, «Ventana de foco»
        # and «Línea de foco» among them: the noun carries the gender
        '  [disabled]': '  [objeto desactivado]',
        '%d focus object(s) defined.': '%d objeto(s) de foco definidos.',
        '%d focus object(s) defined. They narrow the search: a circle must satisfy every one of them.': '%d objeto(s) de foco definidos. Acotan la búsqueda: un círculo debe satisfacerlos todos.',
        '%d: %s (%d points, tolerance %.4g)%s': '%d: %s (%d puntos, tolerancia %.4g)%s',
        # v0.1.432 (D399) -- the singular, for a Focus Point
        '%d: %s (1 point, tolerance %.4g)%s': '%d: %s (1 punto, tolerancia %.4g)%s',
        '(delete all)': '(eliminar todos)',
        'Action:': 'Acción:',
        'Add Focus Line...': 'Añadir línea de foco...',
        'Add Focus Point...': 'Añadir punto de foco...',
        'Add Focus Tangent...': 'Añadir tangente de foco...',
        'Add Focus Window...': 'Añadir ventana de foco...',
        'Add Surface': 'Añadir superficie',
        # v0.1.335 (D142a) — no "...": it enters a canvas mode now
        'Add Surface (centre and radius)': 'Añadir superficie (centro y radio)',
        # v0.1.166 (D102) — «Add Surface» era el rótulo de esta acción,
        # que no añade ninguna superficie: dibuja un objeto de Block
        # Search. El término castellano es el que el propio diccionario
        # ya fijó para esta misma acción (771) y para «Block Search
        # Options» (790).
        # v0.1.232 (D109) — la referencia tiene CUATRO objetos de búsqueda
        # por bloques; la acción de siempre dibuja la ventana y se llama
        # así, y «Add Block Search Object» sale del diccionario.
        'Add Block Search Window': 'Añadir ventana de búsqueda por bloques',
        'Add Block Search Line': 'Añadir línea de búsqueda por bloques',
        'Add Block Search Point': 'Añadir punto de búsqueda por bloques',
        'Add Block Search Polyline':
            'Añadir polilínea de búsqueda por bloques',
        # Los VALORES de los controles se quedan en inglés a propósito:
        # el botón de radio pone «Non-Circular» (grid_dialogs.py:282) y
        # el combo pone «Block Search» (:304), ninguno traducido, así
        # que un nombre castellano mandaría al usuario a buscar un
        # control que no existe con ese nombre. v0.1.232 (D109): la
        # precondición es de los cuatro objetos y ya no nombra una acción.
        'Block Search objects are only available with the Block Search '
        'method. Set Surface Options -> Surface Type = Non-Circular, '
        'Search Method = Block Search.':
            'Los objetos de búsqueda por bloques solo están disponibles con la búsqueda por bloques. Abre Opciones de superficie y pon Tipo de superficie = No circular y Método de búsqueda = Búsqueda por bloques.',
        'Draw a Block Search line: click its two end points.':
            'Dibuja una línea de búsqueda por bloques: pulsa en sus dos '
            'extremos.',
        'Draw a Block Search point: click the point every trial surface '
        'must pass through.':
            'Dibuja un punto de búsqueda por bloques: pulsa en el punto por '
            'el que tiene que pasar toda superficie de tanteo.',
        'Draw a Block Search polyline: click its vertices from one end to '
        'the other, right-click or Enter to finish.':
            'Dibuja una polilínea de búsqueda por bloques: pulsa sus '
            'vértices de un extremo al otro y termina con el botón derecho '
            'o Intro.',
        'Add a Block Search line: every trial surface gets one vertex at '
        'a random place along it':
            'Añadir una línea de búsqueda por bloques: cada superficie de '
            'tanteo recibe un vértice en un punto al azar de ella',
        'Add a Block Search point: every trial surface passes through it':
            'Añadir un punto de búsqueda por bloques: toda superficie de '
            'tanteo pasa por él',
        'Add a Block Search polyline: every trial surface follows it '
        'between two points generated on it':
            'Añadir una polilínea de búsqueda por bloques: cada superficie '
            'de tanteo la sigue entre dos puntos generados sobre ella',
        'Block Search Object...': 'Objeto de búsqueda por bloques...',
        'Block Search Object': 'Objeto de búsqueda por bloques',
        'Point': 'Punto',
        'Kind:': 'Tipo:',
        'Left point:': 'Punto izquierdo:',
        'Right point:': 'Punto derecho:',
        # v0.1.233 (D99, D100): los Multiple Groups de la referencia (un
        # Group ID por objeto) y el contador de bandas de la región implícita,
        # que hasta ahora se llamaba «Number of Groups» sin serlo.
        'Multiple Groups': 'Grupos múltiples',
        'Search each Group ID of the drawn Block Search objects on its own, with Number of Surfaces divided equally between the groups — for example one Block Search Polyline per weak layer, each with its own Group ID. The Group ID is set in the Block Search Object dialog of each object.':
            'Busca por separado cada identificador de grupo de los objetos de búsqueda por bloques dibujados, repartiendo el número de superficies a partes iguales entre los grupos; por ejemplo, una polilínea de bloque por cada capa débil, cada una con su identificador. El identificador se asigna en el diálogo «Objeto de búsqueda por bloques» de cada objeto.',
        'Only used when no Block Search object is drawn: the program then searches a box over the slope face, divided into this many vertical bands with one surface vertex per band. The reference requires at least one drawn object and has no such setting. With objects drawn, this number does nothing.':
            'Solo se usa cuando no hay ningún objeto de búsqueda por bloques dibujado: el programa busca entonces en una caja sobre la cara del talud, dividida en este número de bandas verticales, con un vértice de superficie por banda. La referencia exige al menos un objeto dibujado y no tiene este ajuste. Con objetos dibujados, este número no hace nada.',
        'Implicit Region Bands:': 'Bandas de la región implícita:',
        # v0.1.256 (D237): lo que la búsqueda por bloques hace con los
        # ángulos de proyección, dicho bajo las casillas.
        'Left projection': 'Proyección izquierda',
        'Right projection': 'Proyección derecha',
        '%s: written from %s° to %s° and read as %s° to %s°, the arc between the two that avoids %s°. The reference measures the angles counter-clockwise from the positive x axis, with the Start Angle less than the End Angle.':
            '%s: escrita de %s° a %s° y leída como %s° a %s°, el arco entre los dos que evita los %s°. La referencia mide los ángulos en sentido antihorario desde el semieje x positivo, con el ángulo inicial menor que el final.',
        '%s: %s° to %s° goes outside %s° to %s°, the range the reference gives for kinematically valid surfaces on this slope. The search will use it as given.':
            '%s: de %s° a %s° se sale de %s° a %s°, el rango que da la referencia para superficies cinemáticamente admisibles en este talud. La búsqueda lo usará tal cual.',
        'Objects with the same Group ID are searched together, and each Group ID on its own, with Number of Surfaces divided between them. Only used when Multiple Groups is on in Surface Options.':
            'Los objetos con el mismo identificador de grupo se buscan juntos, y cada identificador por separado, con el número de superficies repartido entre ellos. Solo se usa con «Grupos múltiples» activado en las opciones de superficie.',
        'Group ID:': 'Identificador de grupo:',
        'Turn Multiple Groups on in Surface Options to search the Group IDs separately.':
            'Activa «Grupos múltiples» en las opciones de superficie para buscar por separado cada identificador de grupo.',
        # Los tres modos de cada punto de la polilínea, con los nombres
        # de la referencia: «Any / Left / Right Line Segment» y «Left /
        # Right End Point».
        'Any Line Segment': 'Cualquier segmento',
        'Left Line Segment': 'Segmento izquierdo',
        'Right Line Segment': 'Segmento derecho',
        'Left End Point': 'Extremo izquierdo',
        'Right End Point': 'Extremo derecho',
        'A Block Search Polyline gives every trial surface two points and '
        'the stretch of polyline between them; these options say where '
        'each point is generated.':
            'Una polilínea de búsqueda por bloques da a cada superficie de '
            'tanteo dos puntos y el tramo de polilínea entre ellos; estas '
            'opciones dicen dónde se genera cada punto.',
        'Only a Block Search Polyline has point options.':
            'Solo una polilínea de búsqueda por bloques tiene opciones de punto.',
        # v0.1.167 (D103) — el aviso de la rama deshabilitada REUTILIZA
        # la clave de arriba: misma precondición, mismas palabras. Lo
        # único nuevo es la indicación de dibujo de la rama habilitada,
        # que hasta ahora no pasaba por tr(). «ventana de búsqueda» es el
        # término que el propio diccionario ya fijó para este objeto.
        'Draw a Block Search window: click the corners, '
        'right-click or Enter to close.':
            'Dibuja una ventana de búsqueda por bloques: pulsa en las '
            'esquinas y cierra con el botón derecho o Intro.',
        'Capture tolerance:': 'Tolerancia de captura:',
        # v0.1.157 (D58) — superficies definidas a mano por el usuario.
        'Manage Surfaces...': 'Gestionar superficies...',
        'Manage Surfaces': 'Gestionar superficies',
        'No user-defined surfaces are defined.':
            'No hay ninguna superficie definida por el usuario.',
        '%d: centre (%.3f, %.3f), radius %.3f':
            '%d: centro (%.3f, %.3f), radio %.3f',
        '%d user-defined surface(s) defined.':
            '%d superficie(s) definida(s) por el usuario.',
        # v0.1.427 (D357) — las superficies no circulares dibujadas a mano.
        'Add Non-Circular Surface': 'Añadir superficie no circular',
        'Manage Non-Circular Surfaces...':
            'Gestionar superficies no circulares...',
        'Manage Non-Circular Surfaces': 'Gestionar superficies no circulares',
        'Only available with Surface Options -> Surface Type = Non-Circular.':
            'Solo disponible con Opciones de superficie -> Tipo de '
            'superficie = No circular.',
        'Non-circular slip surfaces drawn by hand, analysed in addition to '
        'the search':
            'Superficies de rotura no circulares dibujadas a mano, '
            'analizadas además de la búsqueda',
        'No user-defined non-circular surfaces are defined.':
            'No hay ninguna superficie no circular definida por el usuario.',
        '%d: %d vertices, from (%.3f, %.3f) to (%.3f, %.3f)':
            '%d: %d vértices, de (%.3f, %.3f) a (%.3f, %.3f)',
        '%d user-defined non-circular surface(s) defined.':
            '%d superficie(s) no circular(es) definida(s) por el usuario.',
        # The reason a drawn polyline is not a surface, by the rule that
        # failed (NotASurface.kind), and what to do about it where it is said.
        'A non-circular slip surface has to advance in x from one end to the '
        'other, always in the same direction: no step back and no vertical '
        'segment.':
            'Una superficie de rotura no circular tiene que avanzar en x de '
            'un extremo al otro, siempre en el mismo sentido: sin '
            'retrocesos y sin tramos verticales.',
        'Every vertex of a non-circular slip surface needs two finite '
        'coordinates.':
            'Cada vértice de una superficie de rotura no circular '
            'necesita dos coordenadas finitas.',
        'A non-circular slip surface needs at least two vertices.':
            'Una superficie de rotura no circular necesita al menos '
            'dos vértices.',
        'Use Undo last vertex (right-click) or press Esc to cancel.':
            'Usa «Deshacer el último vértice» (botón derecho) o pulsa Esc '
            'para cancelar.',
        # v0.1.432 (D399) -- two messages of the canvas that skipped tr()
        'Need at least 3 distinct points to close a boundary.':
            'Hacen falta al menos 3 puntos distintos para cerrar un contorno.',
        'Drawing cancelled.': 'Dibujo cancelado.',
        'The surface was not added.': 'No se ha añadido la superficie.',
        'Non-circular surface added: %d vertices, from (%.3f, %.3f) to '
        '(%.3f, %.3f)':
            'Superficie no circular añadida: %d vértices, de (%.3f, %.3f) a '
            '(%.3f, %.3f)',
        'Slip surfaces defined by hand, analysed in addition to the search':
            'Superficies de rotura definidas a mano, analizadas además de la búsqueda',
        'Only available with Surface Options -> Surface Type = Circular.':
            'Solo disponible con Opciones de superficie -> Tipo de superficie = Circular.',
        'Circle added: centre (%.3f, %.3f), radius %.3f': 'Círculo añadido: centro (%.3f, %.3f), radio %.3f',
        'Could not build the search for this method.': 'No se ha podido construir la búsqueda para este método.',
        'Enable / disable': 'Activar / desactivar',
        'Focus Search': 'Búsqueda enfocada',
        'Left limit (x):': 'Límite izquierdo (x):',
        'Manage Focus Objects': 'Gestionar objetos de foco',
        'Manage Focus Objects...': 'Gestionar objetos de foco...',
        'Maximum evaluations:': 'Evaluaciones máximas:',
        'Define Slope Limits': 'Definir límites del talud',
        'First set of limits': 'Primer juego de límites',
        'Move Slope Limits': 'Mover límites del talud',
        'Move Slope Limits...': 'Mover límites del talud',
        'No focus objects are defined.': 'No hay objetos de foco definidos.',
        'No improvement found: %s': 'No se ha encontrado mejora: %s',
        'The optimised surface has no factor of safety; '
        'the original result is kept.':
            'La superficie optimizada no tiene factor de seguridad; '
            'se conserva el resultado original.',
        'Optimisation applies to NON-CIRCULAR surfaces. The critical surface of this method is a circle; use a Block or Path Search first.': 'La optimización se aplica a superficies NO CIRCULARES. La superficie crítica de este método es un círculo; usa antes una búsqueda por bloques o por caminos.',
        'Optimised: %s': 'Optimizada: %s',
        'Optimize Surfaces...': 'Optimizar superficies...',
        'Radius:': 'Radio:',
        'Reset': 'Restablecer',
        'Reset Slope Limits': 'Restablecer límites del talud',
        'Right limit (x):': 'Límite derecho (x):',
        'Run an analysis first: optimisation refines an existing surface, so it needs one to start from.': 'Ejecuta antes un análisis: la optimización refina una superficie existente, así que necesita una de partida.',
        'Second set of limits': 'Segundo juego de límites',
        'Slip surfaces must daylight within these limits. Positions are X coordinates.': 'Las superficies de rotura deben aflorar dentro de estos límites. Las posiciones son coordenadas X.',
        'Slope Limits': 'Límites del talud',
        'Slope limit at x = %.4f': 'Límite del talud en x = %.4f',
        'Slope limits reset to automatic.': 'Límites del talud restablecidos a automáticos.',
        'Slope limits: %.3f to %.3f': 'Límites del talud: de %.3f a %.3f',
        'Slope limits: %.3f to %.3f and %.3f to %.3f': 'Límites del talud: de %.3f a %.3f y de %.3f a %.3f',
        'The right limit must be greater than the left one.': 'El límite derecho debe ser mayor que el izquierdo.',
        'The second set of limits must lie entirely to the right of the first.': 'El segundo juego de límites debe quedar enteramente a la derecha del primero.',
        'This needs %d point(s).': 'Esto necesita %d punto(s).',
        'Toggle or delete:': 'Alternar o eliminar:',

        'Delete': 'Eliminar',
        'Delete:': 'Eliminar:',

        # --- v0.1.54: capa de anotación y menú Tools ----------------
        '   |   measured: %.4f': '   |   medido: %.4f',
        '#': '#',
        '%d annotation(s) %s': '%d anotación(es) %s',
        '%d annotation(s) deleted': '%d anotación(es) eliminadas',
        'Add Axes': 'Añadir ejes',
        'Add Image': 'Añadir imagen',
        'Add Image...': 'Añadir imagen...',
        # v0.1.370 (D344): con el nombre del tipo de anotación, de cualquier género
        'Added %s': 'Anotación añadida: %s',
        'Annotation:': 'Anotación:',
        'Annotations': 'Anotaciones',
        'Annotations are drawn on the model but take no part in the analysis. Use Convert Tool to Boundary to turn one into geometry.': 'Las anotaciones se dibujan sobre el modelo pero no intervienen en el análisis. Usa Convertir herramienta en contorno para transformar una en geometría.',
        'Arrow': 'Flecha',
        'Bring to front': 'Traer al frente',
        'Circle': 'Círculo',
        'Convert Tool to Boundary': 'Convertir herramienta en contorno',
        'Convert Tool to Boundary...': 'Convertir herramienta en contorno...',
        'Convert to:': 'Convertir en:',
        'Converted to %s (%d vertices). The annotation was kept.': 'Convertida en %s (%d vértices). La anotación se ha conservado.',
        'Copy style to others': 'Copiar estilo a las demás',
        'Copy to clipboard': 'Copiar al portapapeles',
        "Could not read '%s' as x,y": 'No se ha podido leer «%s» como x,y',
        'Delete All Annotations': 'Eliminar todas las anotaciones',
        'Delete all %d annotation(s)? The physical model is not affected.': '¿Eliminar las %d anotación(es)? El modelo físico no se ve afectado.',
        'Dimension X': 'Cota X',
        'Dimension Y': 'Cota Y',
        'Dimensions': 'Cotas',
        'Draw': 'Dibujar',
        'Enter %d point(s) as x,y  x,y ...': 'Introduce %d punto(s) como x,y  x,y ...',
        'Head': 'Cabeza',
        'Hide All Annotations': 'Ocultar todas las anotaciones',
        'Hydraulic Properties Table': 'Tabla de propiedades hidráulicas',
        'Image placed over the model extent; use Manage Annotations to reposition it.': 'Imagen colocada sobre la extensión del modelo; usa Gestionar anotaciones para recolocarla.',
        'K1 angle': 'Ángulo de K1',
        'Line': 'Línea',
        'Manage Annotations...': 'Gestionar anotaciones...',
        'No annotation can become geometry. Dimensions, text and axes annotate the model rather than define it; draw a line, polyline, polygon, rectangle or circle first.': 'Ninguna anotación puede convertirse en geometría. Las cotas, el texto y los ejes anotan el modelo en lugar de definirlo; dibuja antes una línea, polilínea, polígono, rectángulo o círculo.',
        'No material has hydraulic properties. Define them in Groundwater → Define Hydraulic Properties.': 'Ningún material tiene propiedades hidráulicas. Defínelas en Agua subterránea → Definir propiedades hidráulicas.',
        'No materials are defined.': 'No hay materiales definidos.',
        'No supports are defined.': 'No hay soportes definidos.',
        'Nothing to show.': 'Nada que mostrar.',
        'Points': 'Puntos',
        'Polygon': 'Polígono',
        'Polyline': 'Polilínea',
        'Property Tables': 'Tablas de propiedades',
        'Read-only: edit in the dedicated dialogs, where the validation lives. Click a column header to sort and compare.': 'Solo lectura: edita en los diálogos específicos, donde está la validación. Pulsa una cabecera de columna para ordenar y comparar.',
        'Rectangle': 'Rectángulo',
        'Saturated': 'Saturado',
        'Saturated water content': 'Contenido de agua saturado',
        'Send to back': 'Enviar al fondo',
        'Show All Annotations': 'Mostrar todas las anotaciones',
        'Specific storage': 'Almacenamiento específico',
        'Support Properties Table': 'Tabla de propiedades de soportes',
        'Tail': 'Cola',
        'Text': 'Texto',
        'Text:': 'Texto:',
        'There are no annotations.': 'No hay anotaciones.',
        'This annotation has no usable geometry.': 'Esta anotación no tiene geometría utilizable.',
        'This shape needs %d point(s).': 'Esta forma necesita %d punto(s).',
        'Toggle visible': 'Alternar visibilidad',
        'Unit weight': 'Peso específico',
        'Visible': 'Visible',
        'Z': 'Z',
        'hidden': 'ocultas',
        'shown': 'mostradas',

        'Percent of variable range (%)': 'Porcentaje del rango de la variable (%)',
        'User data computed for %d nodes: range %.4f to %.4f': 'Datos de usuario calculados para %d nodos: rango de %.4f a %.4f',

        # --- v0.1.53: menús completos de Interpret ------------------
        '%d distinct global minimum surface(s)': '%d superficie(s) de mínimo global distintas',
        '%d query point(s)': '%d punto(s) de consulta',
        '%d surface(s) rejected of %d evaluated:': '%d superficie(s) rechazadas de %d evaluadas:',
        '%d: circle centre (%.2f, %.2f) r = %.2f': '%d: círculo centro (%.2f, %.2f) r = %.2f',
        '%d: non-circular surface': '%d: superficie no circular',
        '(all)': '(todas)',
        'Add Query': 'Añadir consulta',
        'At (%.3f, %.3f)': 'En (%.3f, %.3f)',
        'Back Analysis': 'Retroanálisis',
        'Back analysis is only available for Bishop, Janbu and Janbu Corrected, and the force must have a moment arm.': 'El retroanálisis solo está disponible para Bishop, Janbu y Janbu Corregido, y la fuerza debe tener brazo de momento.',
        'The strength envelope depends on the normal stress, and on at least one slice the stress it is read at did not settle on the stress the method resolves at the target factor of safety. No support force is reported for this surface.': 'La envolvente de resistencia depende de la tensión normal, y en al menos una dovela la tensión a la que se lee no converge a la que resuelve el método con el factor de seguridad objetivo. No se da fuerza de soporte para esta superficie.',
        'Convergence': 'Convergencia',
        'Could not write the file: %s': 'No se ha podido escribir el archivo: %s',
        'Critical probabilistic surface: PF = %.2f %%, reliability index = %.3f': 'Superficie probabilística crítica: PF = %.2f %%, índice de fiabilidad = %.3f',
        'Critical probabilistic surface: PF = %.2f %%, reliability index = %.3f, defined by the user.': 'Superficie probabilística crítica: PF = %.2f %%, índice de fiabilidad = %.3f, definida por el usuario.',
        'Critical probabilistic surface': 'Superficie probabilística crítica',
        'Define User Data': 'Definir datos de usuario',
        'Delete Query': 'Eliminar consulta',
        'Elevation of the force:': 'Cota de la fuerza:',
        'Enter two numbers: x,y': 'Introduce dos números: x,y',
        'Every surface evaluated successfully.': 'Todas las superficies se evaluaron correctamente.',
        'Export All Nodal Values...': 'Exportar todos los valores nodales...',
        'Export Statistics Data...': 'Exportar datos estadísticos...',
        'Exported %d nodes to %s': 'Exportados %d nodos a %s',
        'Factor of safety at query points': 'Factor de seguridad en los puntos de consulta',
        'Global minima found:': 'Mínimos globales encontrados:',
        'Groundwater Query': 'Consulta de agua subterránea',
        'Iteration': 'Iteración',
        'Iteration history': 'Historial de iteraciones',
        'Iterations: %d': 'Iteraciones: %d',
        'Maximum head change, unrelaxed (m)': 'Cambio máximo de carga, sin relajar (m)',
        'Picard loop': 'Bucle de Picard',
        'Rescue: Anderson acceleration (depth %s)': 'Rescate: aceleración de Anderson (profundidad %s)',
        "Rescue: continuation with Newton's method": 'Rescate: continuación con el método de Newton',
        'Rescue: continuation followed across the kinks of the curves': 'Rescate: continuación seguida a través de los quiebros de las curvas',
        'Stop threshold of the loop (tolerance / relaxation)': 'Umbral de parada del bucle (tolerancia / relajación)',
        'Stop threshold of the rescue (tolerance)': 'Umbral de parada del rescate (tolerancia)',
        'No critical probabilistic surface: it comes from the Overall Slope analysis type.': 'Sin superficie probabilística crítica: proviene del tipo de análisis Talud completo.',
        'No critical surface with slice data.': 'Sin superficie crítica con datos de dovelas.',
        'No critical surface.': 'Sin superficie crítica.',
        'No per-iteration history was recorded for this run.': 'No se registró historial por iteración en este cálculo.',
        'No probabilistic result.': 'Sin resultado probabilístico.',
        'No query points to delete.': 'No hay puntos de consulta que eliminar.',
        'No query points. Use Add Query first.': 'No hay puntos de consulta. Usa primero Añadir consulta.',
        "No stage has a computed factor of safety. Tick 'Calculate SF' on the stages you need and recompute.": 'Ninguna etapa tiene factor de seguridad calculado. Marca «Calcular FS» en las etapas que necesites y vuelve a calcular.',
        'No surface passes near the query points.': 'Ninguna superficie pasa cerca de los puntos de consulta.',
        'Number of samples': 'Número de muestras',
        'Overlay iso-lines of the contoured field on top of the filled bands.': 'Superponer isolíneas del campo de contornos sobre las bandas rellenas.',
        'Pick GM Surfaces': 'Elegir superficies de mínimo global',
        'Point as x,y:': 'Punto como x,y:',
        'Query point': 'Punto de consulta',
        'Remove:': 'Quitar:',
        'Required support force for FS = %g': 'Fuerza de soporte requerida para FS = %g',
        'Requires a computed groundwater analysis.': 'Requiere un análisis de agua subterránea calculado.',
        'Requires a transient groundwater analysis with per-stage factors of safety.': 'Requiere un análisis de agua subterránea transitorio con factores de seguridad por etapa.',
        'Sensitivity': 'Sensibilidad',
        'Statistics exported to %s': 'Estadística exportada a %s',
        'Supports on the critical surface (FS = %.4f):': 'Soportes en la superficie crítica (FS = %.4f):',
        'The expression could not be evaluated: %s': 'No se ha podido evaluar la expresión: %s',
        'The passive value is the larger and therefore the conservative one for design.': 'El valor pasivo es el mayor y por tanto el conservador para diseño.',
        'The point lies outside the mesh.': 'El punto queda fuera de la malla.',
        'This run recorded no convergence history. The seepage solver reports its iteration count and final state instead: %d iterations, converged = %s.': 'Este cálculo no registró historial de convergencia. El solver de filtración informa en su lugar del número de iteraciones y el estado final: %d iteraciones, convergido = %s.',
        'This run recorded no separate global minima. They are produced by the Overall Slope analysis type, which repeats the whole search per sample.': 'Este cálculo no registró mínimos globales separados. Los produce el tipo de análisis Talud completo, que repite toda la búsqueda por muestra.',
        'Time': 'Tiempo',
        'Total head: %.4f': 'Altura total: %.4f',
        'Value': 'Valor',
        # v0.1.87 — panel de datos de dovela (Query Slice Data)
        'Slice Data': 'Datos de la dovela',
        'Property': 'Propiedad',
        'Click on any slice to view its properties (Esc to exit).':
            'Pulsa sobre una dovela para ver sus propiedades (Esc para '
            'salir).',
        'Click was outside the slice range.':
            'La pulsación cayó fuera del rango de dovelas.',
        'Slice %d of %d — x from %.2f to %.2f':
            'Dovela %d de %d — x de %.2f a %.2f',
        '─ Geometry ─': '─ Geometría ─',
        '─ Forces ─': '─ Fuerzas ─',
        '─ Stresses ─': '─ Tensiones ─',
        '─ Material ─': '─ Material ─',
        'Slice Number': 'Número de dovela',
        'X centre (m)': 'X del centro (m)',
        'Width b (m)': 'Ancho b (m)',
        'Base length l (m)': 'Longitud de base l (m)',
        'Base angle α (°)': 'Ángulo de base α (°)',
        'Height h (m)': 'Altura h (m)',
        'Base y left (m)': 'y de base izquierda (m)',
        'Base y right (m)': 'y de base derecha (m)',
        'Weight W (kN/m)': 'Peso W (kN/m)',
        'Weight factor': 'Factor de peso',
        # v0.1.243 (D226b): la acción de una carga
        'Load action:': 'Acción de la carga:',
        'Variable (live load)': 'Variable (sobrecarga de uso)',
        'Permanent (dead load)': 'Permanente (carga muerta)',
        'permanent load': 'carga permanente',
        'variable load': 'carga variable',
        'drives the sliding': 'empuja el deslizamiento',
        'resists the sliding': 'se opone al deslizamiento',
        'Loads on this surface:': 'Cargas en esta superficie:',
        # v0.1.245 (D226d): sismo, anclajes y γγ
        'Seismic coefficients:': 'Coeficientes sísmicos:',
        'Divides the unit weights, as every material factor divides its property.':
            'Divide los pesos específicos, como todo coeficiente de '
            'material divide su propiedad.',
        'Anchors: the permanent-action factor on the effective stress of the bond':
            'Anclajes: el coeficiente de acciones permanentes en la '
            'tensión efectiva de la adherencia',
        'Off by default: a heavier column above a support makes a stronger anchor, so the factor that makes the driving side heavier would make the anchor stronger too. On, it multiplies the soil and the permanent loads above the bond; the variable loads never.':
            'Desmarcada por defecto: una columna más pesada sobre un '
            'soporte da un anclaje más resistente, así que el coeficiente '
            'que hace más pesado el lado que empuja haría también más '
            'fuerte el anclaje. Marcada, multiplica el terreno y las '
            'cargas permanentes sobre la adherencia; las variables, nunca.',
        'With a design standard, a permanent load takes the factors of permanent actions and a variable one those of variable actions, each by whether the whole load drives the sliding of the surface or resists it.':
            'Con una norma de diseño, una carga permanente toma los '
            'coeficientes de las acciones permanentes y una variable los de '
            'las variables, cada una según si la carga entera empuja el '
            'deslizamiento de la superficie o se opone a él.',
        'Pore pressure u (kPa)': 'Presión intersticial u (kPa)',
        'Surface load q (kPa)': 'Carga en superficie q (kPa)',
        'Base normal force N (kN/m)': 'Fuerza normal en la base N (kN/m)',
        'Driving shear W·sinα (kN/m)': 'Cortante motor W·senα (kN/m)',
        'Base normal stress σₙ (kPa)': 'Tensión normal en la base σₙ (kPa)',
        'Effective normal σ′ₙ (kPa)': 'Normal efectiva σ′ₙ (kPa)',
        'Shear strength τ_f (kPa)': 'Resistencia al corte τ_f (kPa)',
        'Mobilised shear τ_m = τ_f/F (kPa)':
            'Cortante movilizado τ_m = τ_f/F (kPa)',
        # v0.1.220 (D211)
        'Equilibrium factor of safety F':
            'Factor de seguridad del equilibrio F',
        # v0.1.221 (D212)
        'T (support)': 'T (soporte)',
        'Material': 'Material',
        'Strength model': 'Modelo de resistencia',
        'Unit weight γ (kN/m³)': 'Peso específico γ (kN/m³)',
        'Base cohesion c (kPa)': 'Cohesión en la base c (kPa)',
        'Base friction angle φ (°)':
            'Ángulo de rozamiento en la base φ (°)',
        # v0.1.91 — el panel de dovelas: fuerzas entre dovelas y los tres
        # botones del diálogo de la referencia.
        '─ Interslice forces ─': '─ Fuerzas entre dovelas ─',
        'Resolved by this method': 'Las resuelve este método',
        'E left (kN/m)': 'E izquierda (kN/m)',
        'E right (kN/m)': 'E derecha (kN/m)',
        'X left (kN/m)': 'X izquierda (kN/m)',
        'X right (kN/m)': 'X derecha (kN/m)',
        # v0.1.468 (D357) — Sarma's method in the PDF report
        'Number of Wedges': 'Número de cuñas',
        # v0.1.488 (D454): the engine does not keep a least number; the
        # English key is OGR-Core's report row since its 0.2.10 (v0.1.489)
        'Number of Wedges Asked For': 'Número de cuñas pedido',
        'Face Angles': 'Ángulo de las caras',
        'Face Strength': 'Resistencia de las caras',
        'Face Cohesion': 'Cohesión de las caras',
        'Face Friction Angle': 'Ángulo de rozamiento de las caras',
        'Boundaries at Material Contacts': 'Fronteras en los contactos de material',
        'At every contact': 'En cada contacto',
        'Not at contacts': 'No en los contactos',
        'Sense of the Face Shear': 'Sentido del cortante en las caras',
        'Kc at F = 1': 'Kc con F = 1',
        'Least |q| of the Faces': 'Menor |q| de las caras',
        'Largest Force / Vertical Load': 'Mayor fuerza / carga vertical',
        'Faces Made Vertical': 'Caras puestas verticales',
        # v0.1.471 (D357) — the optimised faces
        'Faces Optimised From': 'Caras optimizadas desde',
        'Factor Before Optimising': 'Factor antes de optimizar',
        'Optimised, global minimum': 'Optimizados, mínimo global',
        'Optimised, all surfaces': 'Optimizados, todas las superficies',
        'Faces of the Wedges': 'Caras de las cuñas',
        'Length': 'Longitud',
        # v0.1.467 (D357) — the wedges of Sarma's method in Interpret
        'E′ left (kN/m)': 'E′ izquierda (kN/m)',
        'E′ right (kN/m)': 'E′ derecha (kN/m)',
        'Face angle left θ (°)': 'Ángulo de la cara izquierda θ (°)',
        'Face angle right θ (°)': 'Ángulo de la cara derecha θ (°)',
        'Wedge %d of %d — x from %.2f to %.2f':
            'Cuña %d de %d — x de %.2f a %.2f',
        'Wedge number:': 'Número de cuña:',
        'Free Body Diagram — wedge {0} ({1})':
            'Diagrama de sólido libre — cuña {0} ({1})',
        'Wedge {0}: α={1:.1f}°, FoS={2:.4f}':
            'Cuña {0}: α={1:.1f}°, FS={2:.4f}',
        'Wedge {0}: α={1:.1f}°, ODF={2:.4f}':
            'Cuña {0}: α={1:.1f}°, FSD={2:.4f}',
        "Sum of the forces: {0:.2g} kN/m ({1:.1g} of Wv). E and X are drawn "
        "at mid-face: Sarma's method does not give where they act.":
            'Suma de las fuerzas: {0:.2g} kN/m ({1:.1g} de Wv). E y X se '
            'dibujan en el punto medio de la cara: el método de Sarma no da '
            'dónde actúan.',
        "The forces on the wedges of this result could not be recovered, "
        "so there is no free body diagram to draw.":
            'Las fuerzas sobre las cuñas de este resultado no se pudieron '
            'recuperar, así que no hay diagrama de sólido libre que dibujar.',
        "The line of thrust is not computed for Sarma's method: it "
        "balances the forces of each wedge, not their moments, so where "
        "the forces act on a face is not part of its solution.":
            'La línea de empujes no se calcula con el método de Sarma: '
            'equilibra las fuerzas de cada cuña, no sus momentos, así que '
            'dónde actúan las fuerzas sobre una cara no forma parte de su '
            'solución.',
        "This result of Sarma's method has no wedges to draw: it was "
        "computed on vertical slices handed to it as such.":
            'Este resultado del método de Sarma no tiene cuñas que dibujar: '
            'se calculó sobre dovelas verticales dadas como tales.',
        'no — this method does not resolve them':
            'no — este método no las resuelve',
        'Copy the table to the clipboard':
            'Copiar la tabla al portapapeles',
        'Zoom Slice': 'Ampliar dovela',
        # v0.1.92 — el eje de momentos de las superficies no circulares.
        'Define Moment Axis...': 'Definir eje de momentos...',
        'Define Moment Axis': 'Definir eje de momentos',
        'Reset Moment Axis': 'Restablecer eje de momentos',
        'Axis x:': 'Eje x:',
        'Axis y:': 'Eje y:',
        'Moment axis: (%.3f, %.3f)': 'Eje de momentos: (%.3f, %.3f)',
        'Moment axis: automatic (one per surface).':
            'Eje de momentos: automático (uno por superficie).',
        'Centre the view on the selected slice':
            'Centrar la vista en la dovela seleccionada',
        'Hide Geometry': 'Ocultar geometría',
        'Show Geometry': 'Mostrar geometría',
        'Show only the selected slice and its slip surface, for a clean capture':
            'Mostrar solo la dovela seleccionada y su superficie de rotura, para una captura limpia',
        'active: %.2f %s': 'activa: %.2f %s',
        'capacity %.2f kN': 'capacidad %.2f kN',
        'capacity not defined': 'capacidad no definida',
        'converged: %s': 'convergido: %s',
        'did not converge': 'no convergió',
        'mean FoS': 'FS medio',
        'no': 'no',
        'passive: %.2f %s': 'pasiva: %.2f %s',
        'pressure head: %.4f': 'altura de presión: %.4f',
        'probability of failure (%)': 'probabilidad de fallo (%)',
        'total head: %.4f': 'altura total: %.4f',
        'yes': 'sí',

        'Auto': 'Auto',
        'Advanced groundwater options are mutually exclusive: enabling this switches off Excess Pore Pressure and Rapid Drawdown.': 'Las opciones avanzadas de agua subterránea son mutuamente excluyentes: activar esta desactiva Exceso de presión intersticial y Desembalse rápido.',
        'Global Minimum reuses the deterministic critical surface for every sample. Overall Slope repeats the WHOLE search per sample: more rational, substantially slower.': 'Mínimo global reutiliza la superficie crítica determinista en cada muestra. Talud completo repite TODA la búsqueda por muestra: más racional, notablemente más lento.',
        'Latin Hypercube converges markedly faster: around 1000 of its samples match some 5000 Monte Carlo ones.': 'El hipercubo latino converge mucho más rápido: unas 1000 de sus muestras equivalen a unas 5000 de Monte Carlo.',
        'Number of equal intervals each variable range is divided into for the sensitivity sweep.': 'Número de intervalos iguales en que se divide el rango de cada variable para el barrido de sensibilidad.',
        'Number of time steps per stage. Auto derives it from the element size and the storage, so the water front cannot cross more than about one element per step.': 'Número de pasos de tiempo por etapa. Auto lo deduce del tamaño de elemento y del almacenamiento, de forma que el frente de agua no pueda cruzar más de un elemento por paso.',
        'Rejects a surface with tension on a slice base. Applied AFTER the factor of safety converges, over a percentage of slices measured from the toe.': 'Rechaza una superficie con tracción en la base de una dovela. Se aplica DESPUÉS de converger el factor de seguridad, sobre un porcentaje de dovelas contado desde el pie.',
        'Search range for the interslice force scaling factor used by Spencer and GLE / Morgenstern-Price.': 'Rango de búsqueda del factor de escala de las fuerzas interdovela que usan Spencer y GLE / Morgenstern-Price.',

        # --- v0.1.52: páginas nuevas de Project Settings ------------
        '%d stage(s), %d with a factor of safety': '%d etapa(s), %d con factor de seguridad',
        'A pseudo-random stream is reproducible: the same seed gives the same answer, which is what makes a probabilistic result defensible in a report and comparable between runs. A random stream is seeded from the clock, so successive runs explore differently — useful to check that a conclusion is not an artefact of one seed.': 'Un flujo pseudoaleatorio es reproducible: la misma semilla da la misma respuesta, que es lo que hace defendible un resultado probabilístico en un informe y comparable entre cálculos. Un flujo aleatorio toma la semilla del reloj, así que cálculos sucesivos exploran de forma distinta — útil para comprobar que una conclusión no es un artefacto de una semilla concreta.',
        # v0.1.174 (D115) - el rotulo dice el alcance porque el
        # ajuste no tiene UN alcance: seis de los nueve metodos
        # lo guardan y no lo consultan nunca. A diferencia de
        # 'Maximum iterations:' en v0.1.173, la clave vieja
        # -'Accelerate convergence (Steffensen)'- NO la comparte
        # nadie (un solo sitio de uso en todo el repositorio),
        # asi que aqui si se renombra en vez de convivir.
        'Accelerate convergence (Steffensen, scope differs by method)':
            'Acelerar convergencia (Steffensen, el alcance depende del '
            'método)',
        'Aitken extrapolation of the iteration on the factor of '
        'safety. Not every method has one to accelerate, and the '
        'setting is stored for all of them either way.\n\nBishop '
        'simplified: yes, on circular surfaces. Its non-circular '
        'branch relaxes at 50 % instead.\nJanbu simplified and Janbu '
        'corrected: yes.\nLowe-Karafiath and Corps of Engineers #1 '
        'and #2: no. They iterate on the factor of safety but are not '
        'wired to it.\nOrdinary/Fellenius: no, it has no iteration to '
        'accelerate.\nSpencer and GLE/Morgenstern-Price: no. They '
        'solve for the factor and the inter-slice force together, and '
        'extrapolating the factor alone leaves the force behind — '
        'measured, it costs passes and can lose the branch.\n\nWhere '
        'it applies it converges to the same root: on the '
        'reference-validated circle both agree to 1e-11, in 7 passes '
        'instead of 19.':
            'Extrapolación de Aitken de la iteración sobre el factor de seguridad. No todos los métodos tienen una que acelerar, y el ajuste se guarda para todos igualmente.\n\nBishop simplificado: sí, en superficies circulares. Su rama no circular relaja al 50 % en su lugar.\nJanbu simplificado y Janbu corregido: sí.\nLowe-Karafiath y Corps of Engineers #1 y #2: no. Iteran sobre el factor de seguridad pero no están conectados a ella.\nOrdinary/Fellenius: no, no tiene ninguna iteración que acelerar.\nSpencer y GLE/Morgenstern-Price: no. Resuelven a la vez el factor y la fuerza entre dovelas, y extrapolar solo el factor deja la fuerza atrás — medido, cuesta pasadas y puede perder la rama.\n\nDonde sí se aplica converge a la misma raíz: en el círculo validado contra la referencia ambos coinciden hasta 1e-11, en 7 pasadas en vez de 19.',
        'Analysis type:': 'Tipo de análisis:',
        'Apply partial factors': 'Aplicar coeficientes parciales',
        'Cohesion:': 'Cohesión:',
        'Custom': 'Personalizado',
        'Design Standard': 'Norma de diseño',
        'Design standard:': 'Norma de diseño:',
        'Eurocode 7 — DA1 Combination 1': 'Eurocódigo 7 — DA1 Combinación 1',
        'Eurocode 7 — DA1 Combination 2': 'Eurocódigo 7 — DA1 Combinación 2',
        'Eurocode 7 — DA2': 'Eurocódigo 7 — DA2',
        'Eurocode 7 — DA3': 'Eurocódigo 7 — DA3',
        'Generation:': 'Generación:',
        'Global Minimum': 'Mínimo global',
        'Initial factor of safety:': 'Factor de seguridad inicial:',
        'Latin Hypercube': 'Hipercubo latino',
        'Maximum lambda:': 'Lambda máxima:',
        'Minimum lambda:': 'Lambda mínima:',
        # v0.1.102 — the three Surface Filter labels. "Cota" and
        # "profundidad" are the standard Spanish geotechnical terms;
        # "elevación" would be a literal translation of the English
        # rather than the word a Spanish-speaking engineer reads.
        'Minimum elevation': 'Cota mínima',
        'Minimum depth': 'Profundidad mínima',
        'Minimum area': 'Área mínima',
        # v0.1.412 (D369)
        'Unchecked, the default of the selected search method applies. 0 '
        'keeps every surface.':
            'Sin marcar, se aplica el valor por defecto del método de '
            'búsqueda elegido. Con 0 no se descarta ninguna superficie.',
        'Monte Carlo': 'Monte Carlo',
        'Number of samples:': 'Número de muestras:',
        'Off by default: applying partial factors silently would change every factor of safety previously compared against, so it has to be an explicit choice. Selecting a standard loads its factors; choose {0} to enter your own.': 'Desactivado por defecto: aplicar coeficientes parciales en silencio cambiaría todos los factores de seguridad con los que se haya comparado antes, así que debe ser una elección explícita. Elegir una norma carga sus coeficientes; elige {0} para introducir los tuyos.',
        'Overall Slope': 'Talud completo',
        # v0.1.242 (D226a): el peso de la dovela, favorable o desfavorable
        'Permanent actions, unfavourable:':
            'Acciones permanentes, desfavorables:',
        'Permanent actions, favourable:': 'Acciones permanentes, favorables:',
        'Single source: the unfavourable factor on the weight of every slice':
            'Fuente única: el coeficiente desfavorable en el peso de todas '
            'las dovelas',
        'The weight of the soil above the surface is one permanent action: with this on, every slice takes the unfavourable factor. Off, a slice whose base drives the sliding takes the unfavourable factor, and one whose base climbs against it the favourable one.':
            'El peso del terreno sobre la superficie es una sola acción '
            'permanente: con la casilla marcada, todas las dovelas toman el '
            'coeficiente desfavorable. Desmarcada, la dovela cuya base '
            'empuja el deslizamiento toma el coeficiente desfavorable, y la '
            'que tiene la base remontando contra él, el favorable.',
        'Probabilistic analysis': 'Análisis probabilístico',
        'Pseudo-random': 'Pseudoaleatorio',
        'Random': 'Aleatorio',
        'Random Numbers': 'Números aleatorios',
        'Random variables are defined in Statistics → Random Variables.': 'Las variables aleatorias se definen en Estadística → Variables aleatorias.',
        'Resistance:': 'Resistencia:',
        'Sampling method:': 'Método de muestreo:',
        'Seed:': 'Semilla:',
        'Sensitivity analysis': 'Análisis de sensibilidad',
        'Sensitivity intervals:': 'Intervalos de sensibilidad:',
        "Stage times and the per-stage 'Calculate SF' flags are edited in Groundwater → Transient Groundwater, next to the boundary conditions they depend on.": 'Los tiempos de etapa y las casillas «Calcular FS» por etapa se editan en Agua subterránea → Agua subterránea transitoria, junto a las condiciones de contorno de las que dependen.',
        'Stages defined:': 'Etapas definidas:',
        'Tensile stress check': 'Comprobación de tracción',
        'Transient': 'Transitorio',
        'Unit weight:': 'Peso específico:',
        'Variable actions, unfavourable:': 'Acciones variables, desfavorables:',
        'Variable actions, favourable:': 'Acciones variables, favorables:',
        'tan(friction angle):': 'tan(ángulo de rozamiento):',
        # v0.1.225 (D224): las dos categorías nuevas de coeficiente de material
        'Undrained strength cu:': 'Resistencia sin drenaje cu:',
        'Shear strength (other models):':
            'Resistencia al corte (otros modelos):',

        # --- v0.1.51: data tips y diálogo de forzado ----------------
        'Capture tolerances': 'Tolerancias de captura',
        'Constraints': 'Restricciones',
        'DATA TIPS': 'DATOS',
        'Data tips': 'Datos al pasar el cursor',
        'Extension:': 'Extensión:',
        'Grid node:': 'Nodo de rejilla:',
        'Grid snap (F9)': 'Forzar a rejilla (F9)',
        'Grid spacing': 'Espaciado de rejilla',
        'Horizontal:': 'Horizontal:',
        "Hovering over a material, support or load shows its properties. 'Minimum' shows only the identity, enough to tell two objects apart while drawing.": 'Al pasar el cursor sobre un material, soporte o carga se muestran sus propiedades. «Mínimo» muestra solo la identidad, bastante para distinguir dos objetos mientras se dibuja.',
        'Line:': 'Línea:',
        'Object snap (F3)': 'Forzar a objeto (F3)',
        'Orthogonal (F8)': 'Ortogonal (F8)',
        'Orthogonal locks the movement to an axis when the cursor is within this angle of horizontal or vertical.': 'El modo ortogonal fija el movimiento a un eje cuando el cursor está dentro de este ángulo respecto a la horizontal o la vertical.',
        'Orthogonal window:': 'Ventana ortogonal:',
        'Snap...': 'Forzado...',
        'Tolerances are in SCREEN PIXELS. The canvas converts them to model units, which is what keeps snapping equally easy at any zoom; a tolerance in metres would get harder to use the further you zoomed out.': 'Las tolerancias van en PÍXELES DE PANTALLA. El lienzo las convierte a unidades del modelo, que es lo que mantiene el forzado igual de cómodo a cualquier zoom; una tolerancia en metros sería más difícil de usar cuanto más se alejara la vista.',
        'Vertex:': 'Vértice:',
        'Vertical:': 'Vertical:',
        'off': 'desactivado',
        'on': 'activado',

        # --- v0.1.50: motor de contornos ----------------------------
        'Automatic range from the results': 'Rango automático a partir de los resultados',
        'Contour Options': 'Opciones de contorno',
        'Contour Options...': 'Opciones de contorno...',
        'Filled': 'Relleno',
        'Filled (with lines)': 'Relleno con líneas',
        'Interval size:': 'Tamaño del intervalo:',
        'Left on, the range follows the data as results change. The upper bound uses a percentile so a single extreme value cannot squash everything else into one band.': 'Activado, el rango sigue a los datos según cambian los resultados. El límite superior usa un percentil para que un único valor extremo no aplaste todo lo demás en una sola banda.',
        'Lines': 'Líneas',
        'Maximum:': 'Máximo:',
        'Minimum:': 'Mínimo:',
        'Number format': 'Formato numérico',
        'Off': 'Desactivado',
        'Palette:': 'Paleta:',
        'Pore pressure': 'Presión intersticial',
        'Pressure head': 'Altura de presión',
        'Preview:': 'Vista previa:',
        'Range': 'Rango',
        'Reverse colours': 'Invertir colores',
        'Scalar field': 'Campo escalar',
        'Show:': 'Mostrar:',
        'Smooth gradient': 'Degradado continuo',
        'Total head': 'Altura total',

        'Data Tips': 'Datos al pasar el cursor',

        # --- v0.1.49: leyenda e indicadores de Interpret -------------
        '   |   FS = %s': '   |   FS = %s',
        'Click to toggle %s': 'Clic para alternar %s',
        'Decimal places:': 'Decimales:',
        'Factor of safety': 'Factor de seguridad',
        'Legend': 'Leyenda',
        'Legend Options': 'Opciones de leyenda',
        'Legend Options...': 'Opciones de leyenda...',
        'Maximum': 'Máximo',
        'Method: %s': 'Método: %s',
        'Minimum': 'Mínimo',
        'Number of intervals:': 'Número de intervalos:',
        'Scientific notation': 'Notación científica',
        'Show Legend': 'Mostrar leyenda',

        # --- v0.1.48: exportación DXF -------------------------------
        'Appearance': 'Aspecto',
        'Boundaries (geometry)': 'Contornos (geometría)',
        'Contents': 'Contenido',
        'Critical slip surface': 'Superficie de rotura crítica',
        'Export': 'Exportar',
        'Export DXF': 'Exportar DXF',
        'Exported to %s   |   %s': 'Exportado a %s   |   %s',
        'Finite element mesh': 'Malla de elementos finitos',
        'Length of the load arrows, as a percentage of the model diagonal, so they stay legible at any model size.': 'Longitud de las flechas de carga, como porcentaje de la diagonal del modelo, para que sigan siendo legibles a cualquier escala.',
        'Load arrow size:': 'Tamaño de las flechas de carga:',
        'Loads (as arrows)': 'Cargas (como flechas)',
        'Model geometry is written to the layers the importer recognises (%s), so the drawing can be edited in CAD and imported back. Results — loads, mesh, slip surface and annotations — go to separate OGR_X_ layers that the importer ignores, so re-importing cannot turn a load arrow into a material boundary.': 'La geometría del modelo se escribe en las capas que reconoce el importador (%s), de modo que el dibujo puede editarse en CAD y volver a importarse. Los resultados —cargas, malla, superficie de rotura y anotaciones— van a capas OGR_X_ aparte que el importador ignora, así que reimportar no puede convertir una flecha de carga en un contorno de material.',
        'Off by default: a mesh writes one line per element edge, which can be thousands of entities.': 'Desactivado por defecto: una malla escribe una línea por arista de elemento, lo que pueden ser miles de entidades.',
        'The drawing could not be written.': 'No se ha podido escribir el dibujo.',
        'The model is in metres; coordinates are converted to this unit and recorded in the file header.': 'El modelo está en metros; las coordenadas se convierten a esta unidad y se registran en el encabezado del archivo.',
        'Write coordinates in:': 'Escribir coordenadas en:',
        'skipped: %s': 'omitido: %s',

        # --- v0.1.47: informe de problemas DXF ----------------------
        '%d problem(s) found (%d error(s)). The geometry has been imported anyway: select a problem to locate it and correct it in the editor.': '%d problema(s) encontrados (%d error(es)). La geometría se ha importado igualmente: selecciona un problema para localizarlo y corregirlo en el editor.',
        '%s — %s (%d)': '%s — %s (%d)',
        'A material boundary ends without touching anything. If that end is '
        'inside the model, the regions are built with it extended in a '
        'straight line to the external boundary, and it can cut another '
        'layer on the way. Move the end in the editor to where it should '
        'stop, or import again with a larger welding tolerance.':
            'Un contorno de material termina sin tocar nada. Si ese extremo '
            'está dentro del modelo, las regiones se forman prolongándolo en '
            'línea recta hasta el contorno exterior, y por el camino puede '
            'cortar otra capa. Lleva el extremo en el editor hasta donde deba '
            'terminar, o vuelve a importar con una tolerancia de soldadura '
            'mayor.',
        'DXF Import — Problems': 'Importación DXF — Problemas',
        'Error': 'Error',
        'Go to problem': 'Ir al problema',
        'Increase the welding tolerance and import again. If the areas still disagree, look for a boundary that crosses another without sharing a node, or one that stops just short of the external boundary.': 'Aumenta la tolerancia de soldadura y vuelve a importar. Si las áreas siguen sin cuadrar, busca un contorno que cruce a otro sin compartir nodo, o uno que se quede justo antes del contorno exterior.',
        'Location': 'Ubicación',
        'No geometry was assigned to any layer.': 'No se asignó geometría a ninguna capa.',
        'No layer was mapped to the external boundary. Re-run the import and assign one in the layer table: without it the model cannot define regions at all.': 'Ninguna capa se asignó al contorno exterior. Repite la importación y asigna una en la tabla de capas: sin él el modelo no puede definir regiones.',
        'No problems: the imported geometry closes correctly.': 'Sin problemas: la geometría importada cierra correctamente.',
        'Problem': 'Problema',
        "Several closed shapes were mapped to the external boundary. The largest was kept. If the wrong one was chosen, map the others to 'Material Boundary' instead.": "Se asignaron varias formas cerradas al contorno exterior. Se ha conservado la mayor. Si no era la correcta, asigna las demás a 'Contorno de material'.",
        'The external boundary arrived open and was closed with a straight segment. Check that the added segment follows the intended ground surface; if not, close the outline in the CAD drawing and import again.': 'El contorno exterior llegó abierto y se ha cerrado con un segmento recto. Comprueba que el segmento añadido sigue la superficie del terreno prevista; si no, cierra el contorno en el dibujo CAD y vuelve a importar.',
        'The external boundary does not have enough vertices to enclose an area.': 'El contorno exterior no tiene vértices suficientes para encerrar un área.',
        'The regions could not be built from the imported geometry. This usually means boundaries cross without sharing a node; try a larger welding tolerance.': 'No se han podido construir las regiones con la geometría importada. Suele deberse a contornos que se cruzan sin compartir nodo; prueba una tolerancia de soldadura mayor.',
        'Warning': 'Aviso',
        'Zoom all': 'Ver todo',

        'Number of factors of safety compared\nbefore stopping:': 'Número de factores de seguridad comparados\nantes de parar:',

        # --- v0.1.46: importación DXF -------------------------------
        '%d problem(s) reported': '%d problema(s) reportados',
        '%d region(s)': '%d región(es)',
        '(ignore)': '(ignorar)',
        'Curve discretisation:': 'Discretización de curvas:',
        'Douglas-Peucker tolerance, also as a percentage of the model diagonal. Vertices shared with another boundary are never removed.': 'Tolerancia Douglas-Peucker, también como porcentaje de la diagonal del modelo. Los vértices compartidos con otro contorno nunca se eliminan.',
        'Drawdown Line': 'Línea de desembalse',
        'Drawing units:': 'Unidades del dibujo:',
        'Endpoints closer than this are welded together and a node is inserted where one lands on the interior of a segment. Measured as a percentage of the model diagonal, so the same value works whatever the drawing units.': 'Los extremos más cercanos que este valor se sueldan, insertando un nodo cuando uno cae en el interior de un segmento. Se mide como porcentaje de la diagonal del modelo, así que el mismo valor sirve cualquiera que sea la unidad del dibujo.',
        'Entities': 'Entidades',
        'Geometry repair': 'Reparación de geometría',
        'Import': 'Importar',
        'Import DXF': 'Importar DXF',
        'Import as': 'Importar como',
        # v0.1.433 (D411) -- the kinds by their names now, «Contorno
        # exterior: 1»: a dash, not a second colon
        'Imported %s': 'Importado — %s',
        # v0.1.433 (D411) -- the Spanish of the paths no census read: the
        # startup message, the Selection Filter, the boundary conditions'
        # summary, the cleanup report, the random variable's plot, the
        # sensitivity's delta, the default names the program gives, and the
        # support class that is masculine here («User Defined» is feminine as
        # a permeability model)
        "Ready — {0} → {1} to start with a sample model.":
            "Listo — {0} → {1} para empezar con un modelo de muestra.",
        'boundaries': 'contornos',
        'vertices': 'vértices',
        'materials': 'materiales',
        'supports': 'soportes',
        'loads': 'cargas',
        'slip surfaces': 'superficies de rotura',
        'nothing selectable': 'nada seleccionable',
        'no conditions': 'sin condiciones',
        'no problems': 'sin problemas',
        "  [{0}] {1}: {2} vertices — {3}": "  [{0}] {1}: {2} vértices — {3}",
        "  [{0}] {1}: 1 vertex — {2}": "  [{0}] {1}: 1 vértice — {2}",
        "  [{0}] {1} '{2}': 1 vertex — {3}": "  [{0}] {1} «{2}»: 1 vértice — {3}",
        'mean': 'media',
        'Probability density': 'Densidad de probabilidad',
        'ΔFoS': 'ΔFS',
        'Demo slope': 'Talud de ejemplo',
        'Original ground (from Expand/Shrink)':
            'Terreno original (de Expandir / contraer)',
        'User-defined': 'Definido por el usuario',
        # v0.1.436 (D415) -- the names the program gives (ogr_core.naming),
        # shown in Spanish and stored in English
        'Type {0}': 'Tipo {0}',
        '(copy)': '(copia)',
        'Record': 'Registro',
        # v0.1.437 (D414) -- what the readers of a .ogr refuse, and what
        # Import Properties changes in what it copies
        'Unknown support type: {type_id}':
            'Tipo de soporte desconocido: «{type_id}»',
        "Unknown strength model: '{model_id}'. Available: {available}":
            'Modelo de resistencia desconocido: «{model_id}». Los que hay: '
            '{available}',
        "{model_id}: unknown parameter '{key}'. Valid: {valid}":
            '{model_id}: parámetro desconocido «{key}». Los que admite: '
            '{valid}',
        'no parameters': 'ninguno',
        '%d note(s). Those of the last analysis report what the run decided '
        'or could not do; those of Import Properties say what it changed in '
        'what it copied, which can change a factor of safety.':
            '%d nota(s). Las del último análisis informan de lo que el cálculo '
            'decidió o no pudo hacer; las de Importar propiedades dicen qué '
            'cambió en lo que copió, y eso sí puede cambiar un factor de '
            'seguridad.',
        "Unknown boundary type: '{value}'":
            'Tipo de contorno desconocido: «{value}»',
        "'{value}' is not a valid value for {enum}":
            '«{value}» no es un valor válido para {enum}',
        'the unit system': 'el sistema de unidades',
        'the time unit': 'la unidad de tiempo',
        'the permeability unit': 'la unidad de permeabilidad',
        'the failure direction': 'la dirección de rotura',
        'the pore water pressure method': 'el método de presión intersticial',
        'the force application of a support':
            'la aplicación de la fuerza de un soporte',
        'the force orientation of a support':
            'la orientación de la fuerza de un soporte',
        'the water level of the tension crack':
            'el nivel de agua de la grieta de tracción',
        'the load orientation': 'la orientación de la carga',
        'the load action': 'la acción de la carga',
        'the load distribution': 'la distribución de la carga',
        'the kind of random variable': 'el tipo de variable aleatoria',
        'the statistical distribution': 'la distribución estadística',
        'the kind of focus object': 'el tipo de objeto de foco',
        'the soil type of the Simple permeability model':
            'el tipo de suelo del modelo de permeabilidad Simple',
        'the permeability model': 'el modelo de permeabilidad',
        'the acceleration unit of a seismic record':
            'la unidad de aceleración de un registro sísmico',
        'the type of a seepage boundary condition':
            'el tipo de una condición de contorno de la filtración',
        'the value type of the pore pressure grid':
            'el tipo de valor de la rejilla de presiones',
        'the kind of annotation': 'el tipo de anotación',
        'the kind of block search object':
            'el tipo de objeto de búsqueda por bloques',
        'an end of a block search polyline':
            'un extremo de la polilínea de búsqueda por bloques',
        "{name!r} used a water surface of the other project; assign one of "
        "this model to it.":
            '«{name}» usaba una superficie de agua del otro proyecto; '
            'asígnale una de este modelo.',
        "{name!r} lost its anisotropic surface, which belonged to the other "
        "project.":
            '«{name}» ha perdido su superficie anisótropa, que era del otro '
            'proyecto.',
        "{name!r}: {who} now takes the strength of {here!r}, the material of "
        "that name in this model.":
            '«{name}»: {who} toma ahora la resistencia de «{here}», el '
            'material de ese nombre en este modelo.',
        "{name!r}: {who} linked a material this model cannot link; it keeps "
        "the strength it had, unlinked.":
            '«{name}»: {who} enlazaba un material que este modelo no puede '
            'enlazar; conserva la resistencia que tenía, sin enlace.',
        '{n} material(s) not imported: the model already has the maximum of '
        '{limit}.':
            'Materiales no importados ({n}): el modelo ya tiene el máximo de '
            '{limit}.',
        'range {n}': 'el rango {n}',
        # v0.1.438 (D422) -- the shape of a .ogr: a section by its key, as
        # the file names it
        'The file does not hold a project: it is {found}, not an object.':
            'El archivo no contiene un proyecto: es {found}, no un objeto.',
        'The file does not hold a project: it has none of the keys of one.':
            'El archivo no contiene un proyecto: no tiene ninguna de las '
            'claves de un proyecto.',
        "The section '{section}' of the file must be {expected}, not "
        "{found}.":
            'La sección «{section}» del archivo tiene que ser {expected}, no '
            '{found}.',
        "Item {n} of the section '{section}' of the file must be an object, "
        "not {found}.":
            'El elemento {n} de la sección «{section}» del archivo tiene que '
            'ser un objeto, no {found}.',
        # D429 (ogr-core 0.2.11): a value no reader knows, and a field of an
        # item of another type; the field and the section by their keys
        "Unknown value of '{field}': '{value}'. Known: {known}":
            'Valor desconocido de «{field}»: «{value}». Los que conoce: '
            '{known}',
        "The field '{field}' of item {n} of the section '{section}' of the "
        "file must be {expected}, not {found}.":
            'El campo «{field}» del elemento {n} de la sección «{section}» del '
            'archivo tiene que ser {expected}, no {found}.',
        'a list': 'una lista',
        'an object': 'un objeto',
        'a list or null': 'una lista o null',
        'an object or null': 'un objeto o null',
        'a string': 'un texto',
        'a number': 'un número',
        'a boolean': 'un valor lógico',
        # the review of 0.1.436: the quotes of a name in a note, an unnamed
        # support by its class and its head, a varying load by its two ends,
        # and a line load by its magnitude inside a sentence about it
        "'{0}'": '«{0}»',
        '{0} at ({1:.2f}, {2:.2f})': '{0} en ({1:.2f}, {2:.2f})',
        'Distributed Load — {0:.1f}–{1:.1f} kN/m²':
            'Carga distribuida — {0:.1f}–{1:.1f} kN/m²',
        '{0:.1f} kN/m': '{0:.1f} kN/m',
        # the stages that bring their own boundary conditions
        'Conditions': 'Condiciones',
        'captured': 'capturadas',
        'BC': 'CC',
        # the sensitivity tornado and the chart of Graph SF Along Slope
        'Sensitivity Tornado...': 'Tornado de sensibilidad...',
        # the report: a summary's default title
        'Untitled Project': 'Proyecto sin título',
        # the serialised surface types the notes name (F1)
        'circle': 'círculo',
        'polyline': 'polilínea',
        'composite surface': 'superficie compuesta',
        'weak-layer surface': 'superficie de capa débil',
        'Values along critical surface': 'Valores a lo largo de la superficie crítica',
        # v0.1.434 (D412) -- the geometry editions' refusals and notes
        # (ogr_core/geometry/messages.py); «The new overall angle …» had its
        # entry already
        'A vertex is an index or an [x, y] point.':
            'Un vértice es un índice o un punto [x, y].',
        'Vertex index {ref} is outside 0..{last}.':
            'El índice de vértice {ref} está fuera de 0..{last}.',
        '({x:g}, {y:g}) is not a vertex of the External boundary.':
            '({x:g}, {y:g}) no es un vértice del contorno exterior.',
        'The toe and the crest are the same vertex.':
            'El pie y la coronación son el mismo vértice.',
        'The toe must be lower than the crest.':
            'El pie tiene que estar más bajo que la coronación.',
        'The toe and the crest are not joined by the ground surface.':
            'El pie y la coronación no están unidos por la superficie del terreno.',
        'mode is one of {modes}.':
            'mode es uno de {modes}.',
        "A face vertex at the toe's elevation cannot be projected horizontally.":
            'Un vértice de la cara a la cota del pie no se puede proyectar en horizontal.',
        'A vertical face cannot be projected vertically.':
            'Una cara vertical no se puede proyectar en vertical.',
        'A face vertex above the toe cannot be projected vertically.':
            'Un vértice de la cara justo encima del pie no se puede proyectar en vertical.',
        'The model has no External boundary.':
            'El modelo no tiene contorno exterior.',
        "keep_benches is only read by the horizontal and vertical projections, not by 'rotate'.":
            "keep_benches solo lo leen las proyecciones horizontal y vertical, no 'rotate'.",
        'Give exactly one of change_deg or target_deg.':
            'Indica solo uno de change_deg y target_deg.',
        'At that angle the face runs into the rest of the External boundary (past the next vertex of the crest or the toe).':
            'Con ese ángulo la cara choca con el resto del contorno exterior (pasa del vértice siguiente a la '
            'coronación o al pie).',
        # the count in brackets: «(s)» cannot agree in Spanish, and a singular
        # variant would change the English for one support or one load
        '{n} support(s) had their head on the old face and were not moved: {names}.':
            'Soportes con la cabeza en la cara anterior que no se han movido ({n}): {names}.',
        '{n} load(s) were on the old face and were not moved: {names}.':
            'Cargas sobre la cara anterior que no se han movido ({n}): {names}.',
        'the simplification tolerance must be positive':
            'la tolerancia de simplificación tiene que ser positiva',
        'a tolerance of {epsilon:g} leaves {n} vertices; this boundary needs at least {need}':
            'una tolerancia de {epsilon:g} deja {n} vértices; este contorno necesita al menos {need}',
        'External must be a closed polyline.':
            'El contorno exterior tiene que ser una polilínea cerrada.',
        'External has too few vertices.':
            'El contorno exterior tiene muy pocos vértices.',
        'Polyline needs at least 2 vertices.':
            'La polilínea necesita al menos 2 vértices.',
        'Both endpoints of the polyline must lie on the External Boundary (use snap — green cross).':
            'Los dos extremos de la polilínea tienen que estar sobre el contorno exterior (usa el forzado: cruz '
            'verde).',
        'Expand produced a smaller polygon — intermediate points are probably INSIDE the External. Use Shrink, or redraw with points outside.':
            'Expandir ha dado un polígono más pequeño: los puntos intermedios están probablemente DENTRO del '
            'contorno exterior. Usa Contraer, o vuelve a dibujar con los puntos fuera.',
        'offset_polygon requires a closed polygon with ≥3 vertices':
            'offset_polygon necesita un polígono cerrado con ≥3 vértices',
        # the strong-motion reader's notes (ogr_core/loads/messages.py)
        'no numeric data': 'no hay datos numéricos',
        'fewer than two samples': 'menos de dos muestras',
        'non-increasing time column': 'la columna de tiempo no es creciente',
        # OGR Core 0.2.35 (D515) -- a record of irregular step is resampled
        'The time step is not constant: resampled every {step:g} s by linear '
        'interpolation ({read} samples read, {made} made, {duration:g} s).':
            'El paso de tiempo no es constante: el registro se ha remuestreado '
            'cada {step:g} s por interpolación lineal ({read} muestras leídas, '
            '{made} generadas, {duration:g} s).',
        'no reasonable common time step: every {step:g} s it would take '
        '{made} samples, and the limit is {limit}':
            'no hay un paso de tiempo común razonable: cada {step:g} s harían '
            'falta {made} muestras, y el límite es {limit}',
        'single-column file needs a time interval':
            'un archivo de una sola columna necesita un intervalo de tiempo',
        # the undo step names built from values (ogr_core/project/step_names.py)
        'Paint material at ({x:.2f}, {y:.2f})': 'Pintar material en ({x:.2f}, {y:.2f})',
        'Offset External ({distance:+.2f} m)': 'Desplazar contorno exterior ({distance:+.2f} m)',
        'Expand/Shrink (expand)': 'Expandir contorno exterior',
        'Expand/Shrink (shrink)': 'Contraer contorno exterior',
        'Edit boundary ({op})': 'Editar contorno ({op})',
        'Hydraulic properties of {material}': 'Propiedades hidráulicas de {material}',
        'Random variable {key}': 'Variable aleatoria {key}',
        'Delete random variable {key}': 'Eliminar variable aleatoria {key}',
        'Delete random variable all': 'Eliminar todas las variables aleatorias',
        # the operations of boundary_edit (labels.BOUNDARY_EDIT_OP)
        'set vertices': 'fijar vértices',
        'translate': 'trasladar',
        'move vertex': 'mover vértice',
        'insert vertex': 'insertar vértice',
        'delete vertex': 'eliminar vértice',
        'rename': 'renombrar',
        'change type': 'cambiar tipo',
        'delete': 'eliminar',
        'copy': 'copiar',
        'scale': 'escalar',
        'rotate': 'girar',
        'simplify': 'simplificar',
        'block search object': 'objeto de búsqueda por bloques',
        # the parts of a project «(kept, changed since: …)» names
        # (labels.PROJECT_PART); materials, boundaries, supports, boundary
        # conditions, seepage field and the transient's had their entries
        'project name': 'nombre del proyecto',
        'settings': 'ajustes',
        'support types': 'tipos de soporte',
        'distributed loads': 'cargas repartidas',
        'line loads': 'cargas lineales',
        'seismic load': 'carga sísmica',
        'seismic records': 'registros sísmicos',
        'material assignments': 'asignaciones de material',
        'tension crack': 'grieta de tracción',
        # «rejilla», not «malla»: a mesh is the finite elements' (v0.1.324)
        'water pressure grid': 'rejilla de presiones de agua',
        'random variables': 'variables aleatorias',
        'annotations': 'anotaciones',
        'focus objects': 'objetos de foco',
        'user surfaces': 'superficies de usuario',
        'user polylines': 'polilíneas de usuario',
        'finite element mesh': 'malla de elementos finitos',
        # the design standard's names of their own (the owner's decision,
        # 2026-11-09): feminine, as «norma»
        'No design standard': 'Ninguna norma',
        'Custom standard': 'Norma personalizada',
        # the report's units: every member of the enums
        'minutes': 'minutos',
        'months': 'meses',
        'years': 'años',
        'meters/day': 'metros/día',
        'meters/year': 'metros/año',
        # Save and Save As, as Open says it
        'Could not save project:\n{0}': 'No se pudo guardar el proyecto:\n{0}',
        # v0.1.435 (D413) -- the random-variable plot's reasons, the button's
        # status tip (the core's ``Distribution.not_random_reason``)
        'No distribution': 'Sin distribución',
        'Select a random variable first.': 'Selecciona antes una variable aleatoria.',
        'This variable has no distribution: it is not random.':
            'Esta variable no tiene distribución: no es aleatoria.',
        'The range is empty: enter a relative minimum or a relative maximum.':
            'El rango está vacío: introduce un mínimo relativo o un máximo relativo.',
        # v0.1.453 (D416) -- the beta and the gamma need one too
        'This distribution needs a standard deviation greater than zero.':
            'Esta distribución necesita una desviación típica mayor que cero.',
        'This distribution takes only positive values, and the mean is not '
        'positive: choose another distribution.':
            'Esta distribución solo toma valores positivos, y la media no es '
            'positiva: elige otra distribución.',
        # the sensitivity charts name the method they draw
        'Sensitivity — {0}': 'Sensibilidad — {0}',
        'Sensitivity Tornado — {0}': 'Tornado de sensibilidad — {0}',
        'most sensitive ({0}): {1}': 'la más influyente ({0}): {1}',
        # with a design standard, Interpret's charts name the over-design
        # factor («FSD», as the Surfaces table and the summary)
        'Histogram — Over-design factor distribution':
            'Histograma — distribución del factor de sobredimensionamiento',
        'Mark ODF = 1.0': 'Marcar FSD = 1.0',
        'ODF = 1.0': 'FSD = 1.0',
        'Cumulative — ODF CDF': 'Acumulada — función de distribución del FSD',
        'P(ODF<1) = {0:.2%}': 'P(FSD<1) = {0:.2%}',
        'Over-design Factor Along Slope': 'Factor de sobredimensionamiento a lo largo del talud',
        'Centre ({0:.2f}, {1:.2f}) — best ODF at this centre = {2:.3f}':
            'Centro ({0:.2f}, {1:.2f}) — FSD mínimo en este centro = {2:.3f}',
        'Selected surface at ({0:.2f}, {1:.2f}) — ODF = {2:.3f}':
            'Superficie elegida en ({0:.2f}, {1:.2f}) — FSD = {2:.3f}',
        'Supports on the critical surface (ODF = %.4f):':
            'Soportes en la superficie crítica (FSD = %.4f):',
        'Target over-design factor:': 'Factor de sobredimensionamiento objetivo:',
        'Required support force for ODF = %g': 'Fuerza de soporte requerida para FSD = %g',
        '   |   ODF = %s': '   |   FSD = %s',
        'Values along surface (ODF={0:.3f})': 'Valores a lo largo de la superficie (FSD={0:.3f})',
        'Slice {0}: α={1:.1f}°, b={2:.2f} m, ODF={3:.4f}':
            'Dovela {0}: α={1:.1f}°, b={2:.2f} m, FSD={3:.4f}',
        'ODF = {0:.4f}{1}': 'FSD = {0:.4f}{1}',
        'Lowest over-design factor among them: ': 'Menor factor de sobredimensionamiento entre ellas: ',
        'ODF vs Radius — {0} surfaces': 'FSD frente al radio — {0} superficies',
        '<b>Cumulative distribution (text fallback)</b><br>Surfaces with ODF &lt; 1.0 : {0} / {1}<br>P(ODF &lt; 1) ≈ {2:.3%}<br><i>Install matplotlib for an interactive CDF plot.</i>':
            '<b>Distribución acumulada (en texto)</b><br>Superficies con FSD &lt; 1,0: {0} / {1}<br>P(FSD &lt; 1) ≈ {2:.3%}<br><i>Instala matplotlib para un gráfico interactivo de la distribución.</i>',
        # the Statistics entries, each by the result it needs
        'Requires a probabilistic analysis: run Statistics → Compute Statistics in the modeller.':
            'Requiere un análisis probabilístico: ejecuta Estadística → Calcular estadística en el modelador.',
        'Requires a probabilistic analysis, or a search that reports several minima (a multimodal search or an Overall Slope run).':
            'Requiere un análisis probabilístico, o una búsqueda que informe de varios mínimos (una búsqueda multimodal o un análisis de Talud completo).',
        # ... with the analysis switched off in Project Settings (review of 0.1.435)
        'Requires a sensitivity analysis: switch it on in Project Settings > Statistics and run Statistics → Compute Statistics in the modeller.':
            'Requiere un análisis de sensibilidad: actívalo en Ajustes de proyecto > Estadística y ejecuta Estadística → Calcular estadística en el modelador.',
        'Requires a probabilistic analysis: switch it on in Project Settings > Statistics and run Statistics → Compute Statistics in the modeller.':
            'Requiere un análisis probabilístico: actívalo en Ajustes de proyecto > Estadística y ejecuta Estadística → Calcular estadística en el modelador.',
        # the back analysis and the crossing-point form under a standard
        'The strength envelope depends on the normal stress, and on at least one slice the stress it is read at did not settle on the stress the method resolves at the target over-design factor. No support force is reported for this surface.':
            'La envolvente de resistencia depende de la tensión normal, y en al menos una dovela la tensión a la que se lee no converge a la que resuelve el método con el factor de sobredimensionamiento objetivo. No se da fuerza de soporte para esta superficie.',
        'Enter the coordinates of a point. The surfaces whose slip surface passes within the tolerance are counted, and the one with the lowest over-design factor is reported.':
            'Introduce las coordenadas de un punto. Se cuentan las superficies cuya superficie de rotura pasa a menos de la tolerancia, y se indica la de menor factor de sobredimensionamiento.',
        # the drawdown sweep under a standard
        'Over-design factor vs drawdown level':
            'Factor de sobredimensionamiento frente al nivel de desembalse',
        'Critical drawdown level ({0}): {1}, ODF = {2:.4f}':
            'Nivel de desembalse crítico ({0}): {1}, FSD = {2:.4f}',
        # Stretch Support, one text per end (it was filled with head / tail)
        'Support {0} head stretched.': 'Soporte {0} estirado por la cabeza.',
        'Support {0} tail stretched.': 'Soporte {0} estirado por la cola.',
        # Paint region: an id whose material was deleted, a click outside
        'The material picked in the Assign panel no longer exists: pick another.':
            'El material elegido en el panel Asignar ya no existe: elige otro.',
        'The click is outside every region: nothing was painted.':
            'El clic cae fuera de toda región: no se ha pintado nada.',
        # v0.1.632 -- «(None — unassign)» of the Assign panel, and the panel
        # after Esc
        'The click is outside every region: nothing was changed.':
            'El clic cae fuera de toda región: no ha cambiado nada.',
        "Assignment removed: it takes '{0}', the first of the list.":
            'Asignación quitada: toma «{0}», el primero de la lista.',
        "It had no assignment: it takes '{0}', the first of the list.":
            'No tenía asignación: toma «{0}», el primero de la lista.',
        'Paused: click a material to go on painting.':
            'En pausa: haz clic en un material para seguir pintando.',
        'Remove material assignment': 'Quitar asignación de material',
        # the same, as the noun of «a … surface» (stat.case_text_*)
        'circular surface': 'superficie circular',
        'polyline surface': 'superficie poligonal',
        "Range of the factor of safety over the variable's sweep (positive: larger at the variable's maximum)":
            'Rango del factor de seguridad en el barrido de la variable (positivo: mayor en el máximo de la variable)',
        "Range of the over-design factor over the variable's sweep (positive: larger at the variable's maximum)":
            'Rango del factor de sobredimensionamiento en el barrido de la variable (positivo: mayor en el máximo de '
            'la variable)',
        'Requires a sensitivity analysis: run Statistics → Compute Statistics in the modeller.':
            'Requiere un análisis de sensibilidad: ejecuta Estadística → Calcular estadística en el modelador.',
        'Layer': 'Capa',
        'Layers found in the drawing:': 'Capas encontradas en el dibujo:',
        'No problems found.': 'No se han encontrado problemas.',
        'Press Preview to check the geometry before importing.': 'Pulsa Vista previa para comprobar la geometría antes de importar.',
        'Preview': 'Vista previa',
        'Preview failed.': 'La vista previa ha fallado.',
        'REGION AREAS DO NOT MATCH (%.2f vs %.2f): some region did not close. Try a larger welding tolerance.': 'LAS ÁREAS NO COINCIDEN (%.2f frente a %.2f): alguna región no ha cerrado. Prueba una tolerancia de soldadura mayor.',
        'Reading': 'Lectura',
        'Recommended: %.3f – %.3f %% of the model diagonal': 'Recomendado: %.3f – %.3f %% de la diagonal del modelo',
        'Replace existing boundaries of the imported types': 'Sustituir los contornos existentes de los tipos importados',
        'Segments per full circle used to discretise arcs, circles, splines and polyline bulges. An arc receives its proportional share.': 'Segmentos por círculo completo para discretizar arcos, círculos, splines y bulges de polilínea. Un arco recibe su parte proporcional.',
        'Simplification tolerance:': 'Tolerancia de simplificación:',
        'Simplify polylines': 'Simplificar polilíneas',
        'The drawing could not be read.': 'No se ha podido leer el dibujo.',
        "The file suggests '%s'; it is only a hint and is often missing or wrong, so check it.": "El archivo sugiere '%s'; es solo una indicación, a menudo ausente o incorrecta, así que compruébala.",
        'Vertices': 'Vértices',
        'Vertices: %d → %d': 'Vértices: %d → %d',
        'WARNING: region areas do not match the external boundary; some region did not close.': 'AVISO: las áreas de las regiones no coinciden con el contorno exterior; alguna región no ha cerrado.',
        'Welding tolerance:': 'Tolerancia de soldadura:',
        'crossings split: %d': 'cruces partidos: %d',
        'nothing': 'nada',
        'region areas match the external boundary — geometry closes': 'las áreas de las regiones coinciden con el contorno exterior — la geometría cierra',
        'regions: %d': 'regiones: %d',
        'welded: %d (%d nodes inserted)': 'soldados: %d (%d nodos insertados)',


        # --- v0.1.42: menús nuevos ----------------------------------
        'Groundwater': 'Agua subterránea',
        'Statistics': 'Estadística',

        # --- v0.1.41: claves preexistentes sin traducir --------------
        '(no parameters)': '(sin parámetros)',
        '+ Add row': '+ Añadir fila',
        'Add Support Pattern': 'Añadir patrón de soportes',
        'Add row': 'Añadir fila',
        'Air Entry Value': 'Valor de entrada de aire',
        'Allow suction (keep u < 0)': 'Permitir succión (conservar u < 0)',
        'Angle from horizontal:': 'Ángulo desde la horizontal:',
        'Application:': 'Aplicación:',
        'Apply to:': 'Aplicar a:',
        'Assign': 'Asignar',
        'Boundary condition': 'Condición de contorno',
        'Capacity vs Distance from Head (points)': 'Capacidad frente a distancia a la cabeza (puntos)',
        'Clear': 'Limpiar',
        'Color:': 'Color:',
        'Default to compressed format when saving': 'Guardar en formato comprimido por defecto',
        'Define Support Properties': 'Definir soporte',
        'Delete selected': 'Eliminar lo seleccionado',
        'Discharge section…': 'Sección de descarga…',
        'Duplicate': 'Duplicar',
        'Export Data (CSV)...': 'Exportar datos (CSV)...',
        'Export Image...': 'Exportar imagen...',
        'Factor of safety vs time': 'Factor de seguridad frente al tiempo',
        'Field:': 'Campo:',
        'Flip angle 180°': 'Invertir ángulo 180°',
        'FoS vs time…': 'FS frente al tiempo…',
        'Force': 'Fuerza',
        'Force Application:': 'Aplicación de la fuerza:',
        'Force Orientation:': 'Orientación de la fuerza:',
        'Force application': 'Aplicación de la fuerza',
        'Force direction:': 'Dirección de la fuerza:',
        'Free surface (P=0)': 'Superficie freática (P=0)',
        'Generate Report': 'Generar informe',
        'Geometry': 'Geometría',
        'Grid type:': 'Tipo de rejilla:',
        'Head (x, y):': 'Cabeza (x, y):',
        'IDW neighbours:': 'Vecinos IDW:',
        'Import CSV…': 'Importar CSV…',
        'In-plane spacing:': 'Separación en el plano:',
        'Interpolation:': 'Interpolación:',
        'Interpret Groundwater — OGR FEM2D': 'Interpretar agua subterránea — OGR FEM2D',
        'Keep head positions (only adjust length / angle)': 'Mantener las posiciones de cabeza (ajustar solo longitud / ángulo)',
        'Length:': 'Longitud:',
        'Load Demo Slope': 'Cargar talud de ejemplo',
        'Mark file as modified after importing': 'Marcar el archivo como modificado tras importar',
        'Mesh': 'Malla',
        'Mode:': 'Modo:',
        'Modify Support Pattern': 'Modificar patrón de soportes',
        'Name:': 'Nombre:',
        'No results yet.': 'Todavía no hay resultados.',
        'No seepage result.': 'Sin resultado de filtración.',
        'Orientation along boundary': 'Orientación a lo largo del contorno',
        'Pick by:': 'Seleccionar por:',
        'Restore defaults': 'Restaurar valores por defecto',
        'Seepage face': 'Cara de rezume',
        'Set Boundary Conditions': 'Definir condiciones de contorno',
        'Show Tabs for Multiple Windows': 'Mostrar pestañas para varias ventanas',
        'Stage:': 'Etapa:',
        'Support Properties': 'Propiedades del soporte',
        'Support Type:': 'Tipo de soporte:',
        'Support Types': 'Tipos de soporte',
        'Support type': 'Tipo de soporte',
        'Tail (x, y):': 'Cola (x, y):',
        'Unsaturated Shear Strength Angle': 'Ángulo de resistencia al corte no saturada',
        'User Angle (from horizontal):': 'Ángulo de usuario (desde la horizontal):',
        'User Angle:': 'Ángulo de usuario:',
        'Value:': 'Valor:',
        'Vertex Coordinate Table': 'Tabla de coordenadas de vértices',
        'Water Pressure Grid': 'Rejilla de presiones de agua',
        # v0.1.202 — the grid's type is the groundwater method's.
        'Total Head': 'Altura total',
        'Pressure Head': 'Altura de presión',
        '(not a grid method)': '(el método no es de rejilla)',
        'Set by the groundwater method in Project Settings > Groundwater.':
            'Lo fija el método de agua subterránea en Ajustes de proyecto > '
            'Agua subterránea.',
        'Zoom': 'Zoom',
        '− Remove row': '− Quitar fila',

        # --- v0.1.41: cobertura ampliada de la interfaz -------------
        '  Method:  ': '  Método:  ',
        '+ Add': '+ Añadir',
        '+ Row': '+ Fila',
        '<i>No material selected</i>': '<i>Ningún material seleccionado</i>',
        '<i>No results to display.</i>': '<i>No hay resultados que mostrar.</i>',
        '<i>Positive = expand outward. Negative = shrink inward.</i>': '<i>Positivo = expandir hacia fuera. Negativo = contraer hacia dentro.</i>',
        'A:': 'A:',
        'Actual range:': 'Rango real:',
        'Add Drawdown Line': 'Añadir línea de desembalse',
        'Add Row': 'Añadir fila',
        'Add a Block Search object (search window) on the model': 'Añadir un objeto de búsqueda por bloques (ventana de búsqueda) al modelo',
        'Add stage': 'Añadir etapa',
        'Add →': 'Añadir →',
        'Advanced': 'Avanzado',
        'Analysis method:': 'Método de análisis:',
        'Analysis:': 'Análisis:',
        'Angle (CCW):': 'Ángulo (antihorario):',
        'Apply seismic load to compute': 'Aplicar carga sísmica al cálculo',
        'Assign Material': 'Asignar material',
        'Author:': 'Autor:',
        'Auto Hu (compute from water-surface slope)': 'Hu automático (calculado de la pendiente de la superficie de agua)',
        'Auto Refine Search Options': 'Opciones de búsqueda de refinado automático',
        'Auto-generate the slip-circle search grid': 'Generar automáticamente la rejilla de búsqueda de círculos',
        # v0.1.432 (D399) -- the other branch of the same tool tip
        'Define a slip-circle search grid manually':
            'Definir a mano la rejilla de búsqueda de círculos',
        'Available parameters': 'Parámetros disponibles',
        'B:': 'B:',
        'Back Analysis of Support Force': 'Retroanálisis de la fuerza de soporte',
        'Basic': 'Básico',
        'Bins:': 'Intervalos:',
        'Block Search Options': 'Opciones de búsqueda por bloques',
        'Boundary Condition Values': 'Valores de condiciones de contorno',
        'Boundary Conditions': 'Condiciones de contorno',
        'Bubbling pressure:': 'Presión de burbujeo:',
        # v0.1.200 — the hydraulic parameters carry their unit.
        'Bubbling pressure (kPa):': 'Presión de burbujeo (kPa):',
        'A (kPa):': 'A (kPa):',
        'a (1/m^n):': 'a (1/m^n):',
        'alpha (1/m):': 'alfa (1/m):',
        'Suction head (m)': 'Altura de succión (m)',
        'dropped:': 'descartado:',
        # v0.1.201 — statistics, back analysis and optimisation go through
        # the analysis door, whose refusals the window shows through tr().
        'Define at least one random variable first.':
            'Define antes al menos una variable aleatoria.',
        'Enable a probabilistic or sensitivity analysis in Project '
        'Settings first.':
            'Activa antes un análisis probabilístico o de sensibilidad en los ajustes del proyecto.',
        'The deterministic analysis produced no critical surface. Check '
        'the model and the search settings.':
            'El análisis determinista no ha dado ninguna superficie crítica. Revisa el modelo y los ajustes de búsqueda.',
        # v0.1.201 — Interpret: the crossing-point query, the slice export.
        'Enter the coordinates of a point. The surfaces whose slip surface '
        'passes within the tolerance are counted, and the one with the '
        'lowest factor of safety is reported.':
            'Introduce las coordenadas de un punto. Se cuentan las superficies cuya superficie de rotura pasa a menos de la tolerancia, y se indica la de menor factor de seguridad.',
        'Lowest factor of safety among them: ':
            'Menor factor de seguridad entre ellas: ',
        'No slices available — run a compute first.':
            'No hay dovelas: calcula primero.',
        'Export Slice Data': 'Exportar datos de las dovelas',
        'Slice data exported to %s': 'Datos de las dovelas exportados a %s',
        # v0.1.468 (D357) -- Sarma's wedges and their faces, two files.
        'Wedge and face data exported to %s and %s':
            'Datos de las cuñas y de sus caras exportados a %s y %s',
        # v0.1.203 (F4) — the live bridge.
        'Agent bridge (MCP)': 'Puente para agentes (MCP)',
        "Let an AI agent drive this window: start the MCP server with "
        "'ogr-slip2d-mcp --attach'. Local connections only, with a token.":
            "Permite que un agente de IA maneje esta ventana: arranca el servidor MCP con 'ogr-slip2d-mcp --attach'. Solo conexiones locales, con token.",
        'Agent bridge off.': 'Puente para agentes desactivado.',
        'Agent bridge could not start: %s':
            'No se pudo arrancar el puente para agentes: %s',
        "Agent bridge on (pid %d, port %d): start the agent's server with "
        "'ogr-slip2d-mcp --attach'.":
            "Puente para agentes activo (pid %d, puerto %d): arranca el servidor del agente con 'ogr-slip2d-mcp --attach'.",
        # v0.1.200 — the stage checks now live in
        # ``GroundwaterSettings.set_transient``; the dialog shows its
        # message through tr(), so each one is a key.
        "Each stage is an object with a 'time'.":
            "Cada etapa es un objeto con un 'time'.",
        # v0.1.306 (D294) — the transient may be accepted with no stages
        # (the check "Define at least one stage…" is gone); computing it is
        # refused instead, with rules.TRANSIENT_WITHOUT_STAGES.
        "The transient analysis is on and has no stages: there is nothing "
        "to compute. Add a stage in Groundwater > Transient Groundwater, or "
        "switch the transient analysis off.":
            "El análisis transitorio está activado y no tiene etapas: no hay "
            "nada que calcular. Añade una etapa en Agua subterránea > Agua "
            "subterránea transitoria, o desactiva el análisis transitorio.",
        "Store the boundary conditions currently defined in Set Boundary "
        "Conditions into the selected stage. A transient run only evolves "
        "if the stage conditions differ from the initial ones.":
            "Guarda en la etapa seleccionada las condiciones de contorno "
            "definidas ahora en Definir condiciones de contorno. Un "
            "transitorio solo evoluciona si las condiciones de la etapa "
            "difieren de las iniciales.",
        "Store the current boundary conditions as the INITIAL state (the "
        "steady field the transient run starts from).":
            "Guarda las condiciones de contorno actuales como estado INICIAL "
            "(el campo permanente del que parte el transitorio).",
        "Clear initial state": "Borrar estado inicial",
        "Start the transient from the current boundary conditions again, "
        "which means the model starts in equilibrium with them.":
            "El transitorio vuelve a partir de las condiciones de contorno "
            "actuales, es decir, el modelo empieza en equilibrio con ellas.",
        "<i>Enabling transient analysis will switch off the other advanced "
        "groundwater option.</i>":
            "<i>Activar el análisis transitorio desactivará la otra opción "
            "avanzada de agua subterránea.</i>",
        "Initial state: the current boundary conditions (none captured).":
            "Estado inicial: las condiciones de contorno actuales (no se ha "
            "capturado ninguno).",
        "Initial state: captured boundary conditions ({0} nodes, {1} "
        "segments).":
            "Estado inicial: condiciones de contorno capturadas ({0} nodos, "
            "{1} segmentos).",
        "No stages yet: Compute Groundwater will refuse until you add one.":
            "Aún no hay etapas: Calcular agua subterránea se negará hasta que "
            "añadas una.",
        "Select a stage first.": "Selecciona antes una etapa.",
        'Stage times must be positive.':
            'Los tiempos de las etapas deben ser positivos.',
        'Stage times must be distinct.':
            'Los tiempos de las etapas deben ser distintos.',
        'The transient tolerance must be positive.':
            'La tolerancia del transitorio debe ser positiva.',
        'max_iterations must be at least 1.':
            'El número máximo de iteraciones debe ser al menos 1.',
        'time_steps is 0 (automatic) or more.':
            'El número de pasos de tiempo es 0 (automático) o más.',
        'Matric suction (kPa)': 'Succión matricial (kPa)',
        'C:': 'C:',
        'Calculate Excess Pore Pressure (B-bar method)': 'Calcular exceso de presión intersticial (método B-barra)',
        'Capture as initial state': 'Capturar como estado inicial',
        'Capture current BCs': 'Capturar condiciones actuales',
        'Change Slope Angle': 'Cambiar ángulo del talud',
        # v0.1.198 — Change Slope Angle rewritten (toe and crest picked
        # on the canvas; only the face moves).
        'Change Slope Angle...': 'Cambiar ángulo del talud...',
        # v0.1.199 — line loads normal / at an angle to the boundary.
        'A load normal or at an angle to the boundary must sit on the '
        'ground surface; (%.2f, %.2f) is not on it, so the load was not '
        'added.':
            'Una carga normal o con ángulo al contorno debe estar sobre la '
            'superficie del terreno; (%.2f, %.2f) no lo está, así que la '
            'carga no se ha añadido.',
        'Positive angle = counter-clockwise. From the +X axis for Angle '
        'from Horizontal; for Angle to Boundary, from the ground surface '
        'running left to right, so -90° is the normal into the ground.':
            'Ángulo positivo = antihorario. Desde el eje +X en «Ángulo '
            'desde la horizontal»; en «Ángulo al contorno», desde la '
            'superficie del terreno recorrida de izquierda a derecha, así '
            'que −90° es la normal hacia el terreno.',
        'Current overall angle: %.2f°': 'Ángulo global actual: %.2f°',
        'New overall angle: %.2f°': 'Ángulo global nuevo: %.2f°',
        'Angle change:': 'Cambio de ángulo:',
        'Increase the angle (steeper)':
            'Aumentar el ángulo (más empinado)',
        'Decrease the angle (flatter)':
            'Disminuir el ángulo (más tendido)',
        'Vertex rotation type': 'Tipo de giro de los vértices',
        'Project horizontally': 'Proyectar en horizontal',
        'Project vertically': 'Proyectar en vertical',
        'Rotate': 'Girar',
        'Project only the crest and move each vertex relative to it '
        '(keeps bench widths)':
            'Proyectar solo la coronación y mover cada vértice respecto a '
            'ella (conserva el ancho de las bermas)',
        'The new overall angle must be between 0° and 90°.':
            'El ángulo global nuevo debe estar entre 0° y 90°.',
        'Click the toe vertex, then the crest vertex of the External '
        'boundary. Esc to cancel.':
            'Pulsa el vértice del pie y después el de coronación del '
            'contorno exterior. Esc para cancelar.',
        'Click a vertex of the External boundary.':
            'Pulsa un vértice del contorno exterior.',
        'Toe picked; now click the crest vertex.':
            'Pie elegido; ahora pulsa el vértice de coronación.',
        # v0.1.431 (D398) — el pie se guarda como índice del contorno, y una
        # edición entre los dos clics puede renumerarlo
        'The External boundary changed after the toe was picked; click the '
        'toe vertex again.':
            'El contorno exterior cambió después de elegir el pie; pulsa otra '
            'vez el vértice del pie.',
        # v0.1.431 (D398) — Escalar y Rotar guardan el contorno por índice
        'The boundaries changed after the boundary was picked; click it '
        'again, then the pivot.':
            'Los contornos cambiaron después de elegir el contorno; vuelve a '
            'pulsarlo y después el pivote.',
        # v0.1.431 (D398) — la regla del contorno, al terminar el dibujo
        'The boundary was not added.':
            'El contorno no se ha añadido.',
        # v0.1.455 (D410) -- Copy and Convert Boundary ask the rule of the type
        'The boundary was not converted.':
            'El contorno no se ha convertido.',
        'The boundary is no longer in the model: nothing was converted.':
            'El contorno ya no está en el modelo: no se ha convertido nada.',
        'Only one External boundary is allowed.':
            'Solo se permite un contorno exterior.',
        'Only a closed polyline can become the External boundary.':
            'Solo una polilínea cerrada puede convertirse en el contorno '
            'exterior.',
        'The project has no External boundary.':
            'El proyecto no tiene contorno exterior.',
        'Slope angle changed from %.2f° to %.2f°.':
            'Ángulo del talud cambiado de %.2f° a %.2f°.',
        'Circles per division:': 'Círculos por división:',
        'Close': 'Cerrar',
        'Coefficient in temperature reduction:': 'Coeficiente de reducción de temperatura:',
        'Comments:': 'Comentarios:',
        'Company:': 'Empresa:',
        'Composite Surfaces': 'Superficies compuestas',
        'Composite Surfaces (the slip surface follows the base of the External Boundary)': 'Superficies compuestas (la superficie de rotura sigue la base del contorno exterior)',
        'Constant u:': 'u constante:',
        'Convergence Options': 'Opciones de convergencia',
        'Convert Boundary': 'Convertir contorno',
        'Convex Surfaces Only': 'Solo superficies convexas',
        'Coordinates of last vertex': 'Coordenadas del último vértice',
        'Correlated with:': 'Correlacionada con:',
        'Correlation coefficient:': 'Coeficiente de correlación:',
        'Create tension crack for reverse curvature': 'Crear grieta de tracción por curvatura inversa',
        'Custom m': 'm personalizado',
        'Default Hu:': 'Hu por defecto:',
        'Defaults': 'Valores por defecto',
        'Define Hydraulic Properties': 'Definir propiedades hidráulicas',
        'Define Tension Crack': 'Definir grieta de tracción',
        'Define Tension Crack hydraulic properties': 'Definir propiedades hidráulicas de la grieta de tracción',
        'Delete Row': 'Eliminar fila',
        'Delete stage': 'Eliminar etapa',
        'Depth from crack top:': 'Profundidad desde el borde de la grieta:',
        'Discretizations (mesh edges)': 'Discretizaciones (aristas de malla)',
        'Distribution:': 'Distribución:',
        'Divisions along slope:': 'Divisiones a lo largo del talud:',
        'Divisions to use in next iteration:': 'Divisiones para la siguiente iteración:',
        'Drawdown method:': 'Método de desembalse:',
        'Element Numbers': 'Números de elemento',
        'Elevation (Y):': 'Cota (Y):',
        'Elevation (y):': 'Cota (y):',
        'End Angle:': 'Ángulo final:',
        'Enter X,Y:': 'Introducir X,Y:',
        'Expand / Shrink External Boundary': 'Expandir / contraer el contorno exterior',
        'External Boundary': 'Contorno exterior',
        'Failure Direction:': 'Dirección de rotura:',
        'Fill': 'Relleno',
        'Filter Surfaces': 'Filtrar superficies',
        'Filters (apply to all candidate surfaces)': 'Filtros (se aplican a todas las superficies candidatas)',
        'Flow vectors': 'Vectores de flujo',
        'FoS max:': 'FS máx:',
        'FoS min:': 'FS mín:',
        'Function points:': 'Puntos de la función:',
        'Apply cutoff': 'Aplicar límite',
        'The cutoff is a maximum strength; if the rate of change is '
        'negative it is a minimum instead.':
            'El límite es una resistencia máxima; si la tasa de cambio '
            'es negativa, actúa como mínimo.',
        'General': 'General',
        'Geometry Cleanup': 'Limpieza de geometría',
        'Grid Search Options': 'Opciones de búsqueda por rejilla',
        'Hatch pattern': 'Patrón de trama',
        'Initial number of surface vertices:': 'Número inicial de vértices de la superficie:',
        'K1 angle (deg from +X):': 'Ángulo de K1 (grados desde +X):',
        'K2 / K1:': 'K2 / K1:',
        'Left Projection Angle': 'Ángulo de proyección izquierdo',
        'Line Width:': 'Grosor de línea:',
        'Load creates excess pore pressure (B-bar method)': 'La carga genera exceso de presión intersticial (método B-barra)',
        'Loads': 'Cargas',
        'Lower Angle (Initial Angle at Toe):': 'Ángulo inferior (ángulo inicial en el pie):',
        'Lower Angle:': 'Ángulo inferior:',
        'Magnitude (end):': 'Magnitud (final):',
        'Magnitude:': 'Magnitud:',
        'Manual:': 'Manual:',
        'Mark FoS = 1.0': 'Marcar FS = 1.0',
        'Material Boundary': 'Contorno de material',
        'Material:': 'Material:',
        'Materials': 'Materiales',
        'Max Materials:': 'Máx. materiales:',
        'Max Supports:': 'Máx. soportes:',
        # v0.1.173 (D117) — la clave de abajo sigue viva y es de la pagina
        # Groundwater y de transient_stages_dialog (el solver de
        # filtracion). La de la pagina Methods es la nueva: el mismo rotulo
        # gobernaba un bucle distinto en cada familia de metodos y no lo
        # decia.
        'Maximum iterations (scope differs by method):':
            'Iteraciones máximas (el alcance depende del método):',
        'The same number bounds a different loop in each family of '
        'methods.\n\nBishop, Janbu simplified and Janbu corrected: the '
        'iteration on the factor of safety, exactly as set.\n'
        'Lowe-Karafiath and Corps of Engineers #1 and #2: the same '
        'iteration, except that a value below 60 is raised to 60.\n'
        'Ordinary/Fellenius: nothing, because it has no iteration to run.\n'
        'Spencer and GLE/Morgenstern-Price: the search for the inter-slice '
        'inclination, and above %d also the budget of the fixed point '
        'solved inside every sample of that search, which keeps its %d '
        'passes at or below %d.':
            'El mismo número acota un bucle distinto en cada familia de '
            'métodos.\n\nBishop, Janbu simplificado y Janbu corregido: la '
            'iteración sobre el factor de seguridad, tal cual se fija.\n'
            'Lowe-Karafiath y Corps of Engineers #1 y #2: la misma '
            'iteración, salvo que un valor por debajo de 60 se eleva a 60.\n'
            'Ordinary/Fellenius: nada, porque no tiene ninguna iteración '
            'que ejecutar.\n'
            'Spencer y GLE/Morgenstern-Price: la búsqueda de la inclinación '
            'de las fuerzas entre dovelas y, por encima de %d, también el '
            'presupuesto del punto fijo que se resuelve dentro de cada '
            'muestra de esa búsqueda, que conserva sus %d pasadas cuando el '
            'ajuste es %d o menor.',
        'Maximum iterations:': 'Iteraciones máximas:',
        'Mean (deterministic):': 'Media (determinista):',
        'Method:': 'Método:',
        'Methods (enable/disable)': 'Métodos (activar/desactivar)',
        'Miscellaneous': 'Varios',
        'Model:': 'Modelo:',
        'Most influential first — ': 'Más influyente primero — ',
        'Move Down': 'Bajar',
        'Move Up': 'Subir',
        'New type:': 'Nuevo tipo:',
        'No probabilistic result for this method.': 'Sin resultado probabilístico para este método.',
        'No results to display.': 'No hay resultados que mostrar.',
        'No sensitivity result for this method.': 'Sin resultado de sensibilidad para este método.',
        'No sensitivity result.': 'Sin resultado de sensibilidad.',
        'not swept, no longer in the model: ': 'sin barrer, ya no está en el modelo: ',
        # v0.1.423 (D372)
        'not swept, hydraulic (the seepage is not solved again): ':
            'sin barrer, hidráulica (la filtración no se vuelve a '
            'resolver): ',
        'What this run could not do:': 'Lo que este cálculo no pudo hacer:',
        'Node Numbers': 'Números de nodo',
        'Not yet implemented in OGR Slip2D': 'Todavía no implementado en OGR Slip2D',
        'Number of Iterations:': 'Número de iteraciones:',
        'Number of Surfaces:': 'Número de superficies:',
        'Number of Surfaces Computed: %d': 'Número de superficies calculadas: %d',
        'Number of surfaces per iteration: %d': 'Número de superficies por iteración: %d',
        'What the search GENERATES, which is an upper bound on what it '
        'analyses: a circle that cannot be constructed through a pair '
        'of divisions, and one a focus object rejects, never reach the '
        'solver.':
            'Lo que la búsqueda GENERA, cota superior de lo que analiza: '
            'un círculo que no se puede construir por un par de divisiones, '
            'y uno que un foco rechaza, no llegan al solucionador.',
        'Number of annealing generation steps:': 'Número de pasos de generación del recocido:',
        'Number of centres': 'Número de centros',
        'Number of factors of safety compared\\nbefore stopping:': 'Número de factores de seguridad comparados\\nantes de parar:',
        'Number of slices:': 'Número de dovelas:',
        'Number of time steps:': 'Número de pasos de tiempo:',
        'Number of vertices along surface:': 'Número de vértices a lo largo de la superficie:',
        'Each circle is converted into this many vertices, joined by '
        'straight segments, and the factor of safety is computed on '
        'that surface. Every vertex is a mandatory slice boundary, so '
        'asking for more vertices than the analysis has slices makes '
        'the surfaces impossible to slice.':
            'Cada círculo se convierte en este número de vértices, unidos '
            'por segmentos rectos, y el factor de seguridad se calcula sobre '
            'esa superficie. Cada vértice es un límite de dovela obligatorio, '
            'así que pedir más vértices que dovelas tiene el análisis hace '
            'imposible rebanar las superficies.',
        'Offset distance:': 'Distancia de desplazamiento:',
        'Only one Drawdown Line is allowed.': 'Solo se permite una línea de desembalse.',
        'Only one Water Table is allowed.': 'Solo se permite un nivel freático.',
        'Optimize Surfaces': 'Optimizar superficies',
        'All': 'Todas',
        'Applies the Minimum Depth and Minimum Elevation filters, and the concave angle limit, to the surfaces the optimisation produces as well as to those the search generates.': 'Aplica los filtros de profundidad mínima y cota mínima, y el límite de ángulo cóncavo, también a las superficies que produce la optimización, no solo a las que genera la búsqueda.',
        'Explore all vertices before moving surface': 'Explorar todos los vértices antes de mover la superficie',
        'Factor of Safety Less Than:': 'Coeficiente de seguridad menor que:',
        'How far the vertices move on each pass, relative to the previous one. A small value is slow; a large one stops early. 0.5 is the recommended value.': 'Cuánto se mueven los vértices en cada pasada respecto de la anterior. Un valor pequeño va lento; uno grande termina antes de tiempo. Se recomienda 0,5.',
        'Maximum Concave Angle:': 'Ángulo cóncavo máximo:',
        'Maximum Iterations:': 'Iteraciones máximas:',
        'Optimises every surface the search generated. The answer is the same kind of answer; the run takes far longer.': 'Optimiza todas las superficies que generó la búsqueda. La respuesta es de la misma clase; el cálculo tarda mucho más.',
        'Optimization Options': 'Opciones de optimización',
        # v0.1.260 (D259) — the technique selector.
        'Optimization Technique:': 'Técnica de optimización:',
        'Surface Altering': 'Alteración de superficie',
        'Monte Carlo moves one vertex at a time at random. Surface Altering moves the ends along the ground and reshapes the whole surface, keeping it convex.': 'Monte Carlo mueve un vértice cada vez, al azar. La alteración de superficie mueve los extremos por el terreno y rehace la superficie entera, manteniéndola convexa.',
        'Surface Altering does not use this: it configures the Monte Carlo technique.': 'La alteración de superficie no lo usa: configura la técnica de Monte Carlo.',
        'Optimize Surfaces Settings': 'Ajustes de optimización de superficies',
        'Settings...': 'Ajustes...',
        'Snap Shallow Surfaces to Slope': 'Ajustar al terreno las superficies someras',
        'Specify Distance:': 'Especificar distancia:',
        'Step reduction factor (0 to 1):': 'Factor de reducción del paso (0 a 1):',
        'Surfaces to Optimize': 'Superficies a optimizar',
        'Tolerance (factor of safety):': 'Tolerancia (coeficiente de seguridad):',
        'The optimisation has converged when the factor of safety differs from the average of the last five passes by less than this.': 'La optimización ha convergido cuando el coeficiente de seguridad difiere de la media de las cinco últimas pasadas en menos que esto.',
        'Unticked means no concave angle is allowed between adjacent segments of a surface produced by the optimisation.': 'Sin marcar significa que no se admite ningún ángulo cóncavo entre segmentos contiguos de una superficie producida por la optimización.',
        'Unticked, the minimum allowable depth is derived from the model\'s own relief.': 'Sin marcar, la profundidad mínima admisible se deduce del propio desnivel del modelo.',
        'Use checks for depth, elevation, concave surface': 'Usar las comprobaciones de profundidad, cota y superficie cóncava',
        'Orientation:': 'Orientación:',
        'Other settings': 'Otros ajustes',
        'Path Search Options': 'Opciones de búsqueda por caminos',
        'Percent Filled:': 'Porcentaje de relleno:',
        'Permeability': 'Permeabilidad',
        'Permeability Units:': 'Unidades de permeabilidad:',
        'Permeability function': 'Función de permeabilidad',
        'Pick rectangle on canvas (2 clicks)': 'Marcar un rectángulo en el lienzo (2 clics)',
        'Pick…': 'Elegir…',
        'Piezo Line:': 'Línea piezométrica:',
        'Pivot X:': 'Pivote X:',
        'Pivot Y:': 'Pivote Y:',
        'Plot distribution…': 'Graficar distribución…',
        'Plot:': 'Gráfico:',
        'Plot…': 'Graficar…',
        'Ponded water': 'Agua embalsada',
        'Pore Fluid Unit Weight:': 'Peso específico del agua:',
        'Pore size index (lambda):': 'Índice de tamaño de poro (lambda):',
        'Project Title:': 'Título del proyecto:',
        'RELATIVE maximum: actual maximum = mean + this value.': 'Máximo RELATIVO: el máximo real es la media más este valor.',
        'RELATIVE minimum: actual minimum = mean - this value.': 'Mínimo RELATIVO: el mínimo real es la media menos este valor.',
        'Radius Increment:': 'Incremento de radio:',
        'Random variables': 'Variables aleatorias',
        'Rapid Drawdown analysis': 'Análisis de desembalse rápido',
        'Relative maximum:': 'Máximo relativo:',
        'Relative minimum:': 'Mínimo relativo:',
        'Remove': 'Quitar',
        'Reset to Auto': 'Restablecer a automático',
        'Right Projection Angle': 'Ángulo de proyección derecho',
        'Rotate Boundary': 'Rotar contorno',
        'Ru coefficient:': 'Coeficiente Ru:',
        'Saturated permeability Ks:': 'Permeabilidad saturada Ks:',
        'Scale Boundary': 'Escalar contorno',
        'Search Method:': 'Método de búsqueda:',
        'Segment Length:': 'Longitud de segmento:',
        'Seismic Load': 'Carga sísmica',
        # ------------------------------------------------
        # v0.1.127 — Newmark analysis: the seismic records,
        # the Seismic page of Project Settings and what Interpret
        # reports when either seismic mode is on.
        # ------------------------------------------------
        'Seismic Records...': 'Registros sísmicos...',
        'Seismic Records': 'Registros sísmicos',
        'Acceleration-time histories for Newmark displacement analysis.': 'Acelerogramas para el análisis de desplazamiento de Newmark.',
        'Import from file...': 'Importar de un archivo...',
        'Delete record': 'Borrar registro',
        'Time interval (s):': 'Intervalo de tiempo (s):',
        'File units:': 'Unidades del archivo:',
        'Unit of the file being imported. Records are stored in g.': 'Unidad del archivo que se importa. Los registros se guardan en g.',
        'Record:': 'Registro:',
        'No record defined.': 'Ningún registro definido.',
        '%d samples, %.3f s, PGA %.4f g': '%d muestras, %.3f s, PGA %.4f g',
        'Import Seismic Record': 'Importar registro sísmico',
        'Text files (*.txt *.dat *.csv);;All files (*)': 'Archivos de texto (*.txt *.dat *.csv);;Todos los archivos (*)',
        'Could not read the file:': 'No se pudo leer el archivo:',
        'Nothing was imported:': 'No se importó nada:',
        'Compute Ky for all surfaces': 'Calcular Ky para todas las superficies',
        'Report the horizontal seismic coefficient that brings each surface to the target factor of safety, and rank the surfaces by it.': 'Informa del coeficiente sísmico horizontal que lleva cada superficie al factor de seguridad objetivo, y ordena las superficies por él.',
        'Critical acceleration:': 'Aceleración crítica:',
        'Newmark displacements': 'Desplazamientos de Newmark',
        'Permanent displacement of a rigid sliding block, integrated from a seismic record above the critical acceleration.': 'Desplazamiento permanente de un bloque rígido deslizante, integrado de un registro sísmico por encima de la aceleración crítica.',
        'Permanent displacement:': 'Desplazamiento permanente:',
        'Seismic record:': 'Registro sísmico:',
        'Displacements computed using:': 'Desplazamientos calculados con:',
        'Maximum of both polarities': 'Máximo de las dos polaridades',
        'Direct polarity': 'Polaridad directa',
        'Inverse polarity': 'Polaridad inversa',
        'Average of both polarities': 'Media de las dos polaridades',
        'Allow upslope displacement': 'Permitir desplazamiento talud arriba',
        'Off is the usual assumption: the resistance to upslope movement is taken as infinite, so the block moves only downslope.': 'Desactivado es la hipótesis habitual: la resistencia al movimiento talud arriba se toma infinita, así que el bloque solo se mueve talud abajo.',
        'Direction:': 'Sentido:',
        'Scale record by a factor of:': 'Escalar el registro por un factor de:',
        'Multiplies the accelerations of the record. Leave it at 1 to use the record as it was measured.': 'Multiplica las aceleraciones del registro. Déjalo en 1 para usar el registro tal como se midió.',
        'With either option on, the critical surface reported is the one with the LOWEST Ky, which is not in general the one with the lowest factor of safety; with Newmark and upslope displacement allowed, it is the one with the largest net displacement. Records are defined under Loading.': 'Con cualquiera de las dos opciones activa, la superficie crítica que se informa es la de Ky MÁS BAJO, que en general no es la de factor de seguridad más bajo; con Newmark y el desplazamiento talud arriba permitido, es la de mayor desplazamiento neto. Los registros se definen en Cargas.',
        'Critical seismic coefficient': 'Coeficiente sísmico crítico',
        'Newmark displacement': 'Desplazamiento de Newmark',
        'Ky:': 'Ky:',
        # v0.1.369 (D345) -- la cabecera de la columna en una busqueda de Ky
        'Ky': 'Ky',
        'Select one or more loads to delete:': 'Selecciona una o más cargas para eliminar:',
        'Selectable entity types': 'Tipos de entidad seleccionables',
        'Selection Filter (Ctrl+F)': 'Filtro de selección (Ctrl+F)',
        'Show Boundary Vertices': 'Mostrar vértices de contorno',
        'Show Grid': 'Mostrar rejilla',
        'Show Ruler': 'Mostrar regla',
        'Show support face plates and anchorage': 'Mostrar placas y anclajes de los soportes',
        # v0.1.268 (D191) — the hydraulic-properties dialog: model and soil
        # labels (translated through a variable, so tr() needs them here),
        # the water content group and the problems it can show.
        'User Defined': 'Definida por el usuario',
        'Simple': 'Simple',
        'Brooks-Corey': 'Brooks-Corey',
        'Fredlund-Xing': 'Fredlund-Xing',
        'Gardner': 'Gardner',
        'van Genuchten': 'van Genuchten',
        'Sand': 'Arena',
        'Silt': 'Limo',
        'Clay': 'Arcilla',
        'Loam': 'Franco',
        'k = Ks everywhere (fully saturated).': 'k = Ks en todo el dominio (totalmente saturado).',
        'Ks is taken from the first point of the user curve.': 'Ks se toma del primer punto de la curva del usuario.',
        'The van Genuchten permeability uses this alpha and the n and m of the water content function below; with this model the water content function uses this alpha too.':
            'La permeabilidad de van Genuchten usa esta alfa y la n y la m de la función de contenido de agua de abajo; con este modelo, la función de contenido de agua usa también esta alfa.',
        'With van Genuchten the water content function uses the alpha of its page; with the other models it is read only by a transient groundwater analysis.':
            'Con van Genuchten, la función de contenido de agua usa la alfa de su página; con los demás modelos solo la lee un análisis transitorio de agua subterránea.',
        'Water content function (transient analysis)': 'Función de contenido de agua (análisis transitorio)',
        'The transient analysis reads this van Genuchten curve with every permeability model (an OGR convention); below the water table it reads the specific storage.':
            'El análisis transitorio lee esta curva de van Genuchten con cualquier modelo de permeabilidad (un convenio de OGR); bajo el nivel freático lee el almacenamiento específico.',
        'Saturated water content (θs):': 'Contenido de agua saturado (θs):',
        'Residual water content (θr):': 'Contenido de agua residual (θr):',
        'Specific storage Ss (1/m):': 'Almacenamiento específico Ss (1/m):',
        'Read only by a transient groundwater analysis.': 'Solo lo lee un análisis transitorio de agua subterránea.',
        'The water contents need 0 <= wc_res < wc_sat <= 1.': 'Los contenidos de agua deben cumplir 0 <= θr < θs <= 1.',
        'A user-defined curve needs at least two (suction, permeability) points.':
            'Una curva definida por el usuario necesita al menos dos puntos (succión, permeabilidad).',
        # v0.1.275 (D271): la curva de usuario y kr_min en el diálogo, y el
        # resto de los mensajes de HydraulicProperties.problems()/notices()
        'Minimum relative permeability kr_min:': 'Permeabilidad relativa mínima kr_min:',
        'kr is never taken below this floor, so the dry zone keeps some conductivity; points of a user curve below it change nothing.':
            'kr nunca baja de este suelo, así que la zona seca conserva algo de conductividad; los puntos de una curva de usuario por debajo de él no cambian nada.',
        'Permeability (m/s)': 'Permeabilidad (m/s)',
        'Rows of the user curve that are not two numbers: %s': 'Filas de la curva de usuario que no son dos números: %s',
        'Text files (*.csv *.txt);;All files (*)': 'Archivos de texto (*.csv *.txt);;Todos los archivos (*)',
        'No (suction, permeability) pairs were found in the file.': 'El archivo no contiene ningún par (succión, permeabilidad).',
        'Pick representative parameters': 'Elegir parámetros representativos',
        'Soil (values from {0}):': 'Suelo (valores de {0}):',
        'Soil (illustrative values, no published source):': 'Suelo (valores ilustrativos, sin fuente publicada):',
        'Plot': 'Gráfica',
        'Points of the user curve': 'Puntos de la curva de usuario',
        'Permeability k': 'Permeabilidad k',
        'ks must be positive.': 'Ks tiene que ser positiva.',
        'k2_k1 cannot be negative.': 'K2/K1 no puede ser negativo.',
        'kr_min must be in (0, 1].': 'kr_min tiene que estar en (0, 1].',
        'bc_lambda must be positive.': 'El índice de poros λ de Brooks-Corey tiene que ser positivo.',
        'bc_psi_b cannot be negative.': 'La presión de burbujeo de Brooks-Corey no puede ser negativa.',
        'fx_a, fx_b and fx_c must be positive.': 'A, B y C de Fredlund-Xing tienen que ser positivos.',
        'gardner_a cannot be negative.': 'La a de Gardner no puede ser negativa.',
        'gardner_n must be positive.': 'La n de Gardner tiene que ser positiva.',
        'vg_alpha must be positive.': 'La α de van Genuchten tiene que ser positiva.',
        'wc_alpha must be positive.': 'La α de la función de contenido de agua tiene que ser positiva.',
        'vg_n must be greater than 1.': 'La n de van Genuchten tiene que ser mayor que 1.',
        'vg_m must be between 0 and 1.': 'La m de van Genuchten tiene que estar entre 0 y 1.',
        'specific_storage cannot be negative.': 'El almacenamiento específico no puede ser negativo.',
        'Suctions in user_curve cannot be negative.': 'Las succiones de la curva de usuario no pueden ser negativas.',
        'Two points of user_curve have the same suction.': 'Dos puntos de la curva de usuario tienen la misma succión.',
        'Permeabilities in user_curve must be positive (the first one is the saturated value every other is divided by).':
            'Las permeabilidades de la curva de usuario tienen que ser positivas (la primera es el valor saturado entre el que se dividen todas las demás).',
        'Some points of user_curve are below kr_min times the first permeability: kr is never taken below kr_min, so they change nothing. Lower kr_min to use them.':
            'Algunos puntos de la curva de usuario están por debajo de kr_min por la primera permeabilidad: kr nunca baja de kr_min, así que no cambian nada. Baja kr_min para usarlos.',
        'Simple is an OGR convention: the reference does not publish its function. General: kr drops one decade over the first 100 kPa of suction, then stays constant. Ks does not change the shape of the curve.':
            'Simple es un convenio de OGR: la referencia no publica su función. General: kr baja una década en los primeros 100 kPa de succión y después se mantiene constante. Ks no cambia la forma de la curva.',
        'Simplify Boundary': 'Simplificar contorno',
        'Simulated Annealing Search Options': 'Opciones de búsqueda por recocido simulado',
        'Slip surfaces': 'Superficies de rotura',
        'Slope Search Options': 'Opciones de búsqueda de talud',
        'Soil type:': 'Tipo de suelo:',
        'Stages:': 'Etapas:',
        'Standard deviation:': 'Desviación típica:',
        'Start Angle:': 'Ángulo inicial:',
        'Statistical parameters': 'Parámetros estadísticos',
        'Statistics — OGR Slip2D': 'Estadística — OGR Slip2D',
        'Statistics — Random Variables': 'Estadística — Variables aleatorias',
        'Supports': 'Soportes',
        'Surface Options': 'Opciones de superficie',
        'Surface Type & Algorithm': 'Tipo de superficie y algoritmo',
        'Surface Type:': 'Tipo de superficie:',
        'Surfaces Crossing Point': 'Superficies que pasan por un punto',
        'Sx:': 'Sx:',
        'Sy:': 'Sy:',
        'Target factor of safety:': 'Factor de seguridad objetivo:',
        'Tension Crack': 'Grieta de tracción',
        'The mean is the deterministic value defined in the model.': 'La media es el valor determinista definido en el modelo.',
        'Time Units:': 'Unidades de tiempo:',
        'Tolerance (ε):': 'Tolerancia (ε):',
        'Tolerance for stopping criterion:': 'Tolerancia del criterio de parada:',
        'Tolerance:': 'Tolerancia:',
        'Total population size N for the random slope-tangent search.': 'Tamaño total N de la población para la búsqueda aleatoria de tangentes al talud.',
        'Transient FEA options': 'Opciones del transitorio por elementos finitos',
        'Transient Groundwater': 'Agua subterránea transitoria',
        'Transient groundwater analysis': 'Análisis de agua subterránea transitorio',
        'Type:': 'Tipo:',
        'Uniform scaling': 'Escalado uniforme',
        'Units': 'Unidades',
        'Units:': 'Unidades:',
        'Unsaturated permeability model': 'Modelo de permeabilidad no saturada',
        'Upper Angle (Initial Angle at Toe):': 'Ángulo superior (ángulo inicial en el pie):',
        'Upper Angle:': 'Ángulo superior:',
        'Vertices (Nodes)': 'Vértices (nodos)',
        'Water Level:': 'Nivel de agua:',
        'Water pressure grid values': 'Valores de la rejilla de presiones de agua',
        'X max:': 'X máx:',
        'X min:': 'X mín:',
        'X range': 'Rango X',
        'X: 0.000   Y: 0.000': 'X: 0.000   Y: 0.000',
        'Y max:': 'Y máx:',
        'Y min:': 'Y mín:',
        'Y range (above slope)': 'Rango Y (sobre el talud)',
        'a:': 'a:',
        'alpha:': 'alfa:',
        'k_h (horizontal):': 'k_h (horizontal):',
        'k_v (vertical):': 'k_v (vertical):',
        'matplotlib is not installed.': 'matplotlib no está instalado.',
        'n:': 'n:',
        'nx:': 'nx:',
        'ny:': 'ny:',
        'tolerance:': 'tolerancia:',
        'x:': 'x:',
        'y:': 'y:',
        '− Remove': '− Quitar',
        '− Row': '− Fila',

        # --- Menus ----------------------------------------------------
        "File": "Archivo",
        "Edit": "Editar",
        "View": "Vista",
        "Analysis": "Análisis",
        "Boundaries": "Contornos",
        "Loading": "Cargas",
        "Support": "Soporte",
        "Surfaces": "Superficies",
        "Properties": "Propiedades",
        "Tools": "Herramientas",
        "Window": "Ventana",
        "Help": "Ayuda",
        # --- File -----------------------------------------------------
        "New Project": "Nuevo proyecto",
        "Open Project...": "Abrir proyecto...",
        "Close Project": "Cerrar proyecto",
        "Save": "Guardar",
        "Save As...": "Guardar como...",
        "Import DXF...": "Importar DXF...",
        "Export DXF...": "Exportar DXF...",
        "Import Properties...": "Importar propiedades...",
        "Print Preview": "Vista previa de impresión",
        # v0.1.624 (spec 012, RF-6)
        "Add to Report": "Añadir al informe",
        "Keeps this figure, without its title block and its scale, for "
        "File > Generate Report of the main window.":
            "Guarda esta figura, sin su cajetín ni su escala, para Archivo > "
            "Generar informe de la ventana principal.",
        "The main window no longer has this model open, and the report is of "
        "the model it has.":
            "La ventana principal ya no tiene abierto este modelo, y el "
            "informe es del que tiene.",
        "Added to the report: «{0}». File > Generate Report of the main "
        "window prints it, and lets you change its caption.":
            "Añadida al informe: «{0}». Archivo > Generar informe de la "
            "ventana principal la imprime, y allí puedes cambiarle el pie.",
        "Figure {0}": "Figura {0}",
        "Views from Interpret": "Vistas de Interpretar",
        "Double-click a caption to change it.":
            "Haz doble clic en un pie para cambiarlo.",
        "In Interpret, File > Print Preview > Add to Report keeps the view "
        "here.":
            "En Interpretar, Archivo > Vista previa de impresión > Añadir al "
            "informe guarda aquí la vista.",
        "The unticked ones are of an earlier computation.":
            "Las que no están marcadas son de un cálculo anterior.",
        # v0.1.635 (D533)
        "Slice Tables": "Tablas de dovelas",
        "Besides the critical surface of each method, which is always there. "
        "In Interpret, Data > Add Slice Table to Report keeps a surface "
        "here.":
            "Además de la superficie crítica de cada método, que va siempre. "
            "En Interpretar, Datos > Añadir tabla de dovelas al informe "
            "guarda aquí una superficie.",
        "Add Slice Table to Report": "Añadir tabla de dovelas al informe",
        "This is the critical surface of its method, and the report always "
        "prints its slices. Click another surface first.":
            "Esta es la superficie crítica de su método, y el informe trae "
            "siempre sus dovelas. Pulsa antes otra superficie.",
        "The slices of this surface are already in the report.":
            "Las dovelas de esta superficie ya están en el informe.",
        "Slices added to the report: «{0}». File > Generate Report of the "
        "main window prints them.":
            "Dovelas añadidas al informe: «{0}». Archivo > Generar informe "
            "de la ventana principal las imprime.",
        "Slices kept for the report: «{0}». File > Generate Report of the "
        "main window prints them if you tick them there.":
            "Dovelas guardadas para el informe: «{0}». Archivo > Generar "
            "informe de la ventana principal las imprime si las marcas allí.",
        "This surface was defined by the user, and Generate Report already "
        "offers its slices.":
            "Esta superficie la definió el usuario, y Generar informe ya "
            "ofrece sus dovelas.",
        "Surfaces defined by the user that could not be divided into "
        "slices: {0}. The analysis notes say why.":
            "Superficies del usuario que no se han podido dividir en "
            "dovelas: {0}. Las notas del análisis dicen por qué.",
        # what the report calls a surface (``ogr_api.report_surfaces``)
        "centre ({0:.3f}, {1:.3f}) m, radius {2:.3f} m":
            "centro ({0:.3f}, {1:.3f}) m, radio {2:.3f} m",
        "from ({0:.3f}, {1:.3f}) to ({2:.3f}, {3:.3f}) m":
            "de ({0:.3f}, {1:.3f}) a ({2:.3f}, {3:.3f}) m",
        "following a weak layer": "siguiendo una capa débil",
        "cut by the bottom of the model": "cortado por el fondo del modelo",
        "without a valid result": "sin resultado válido",
        "of an earlier computation": "de un cálculo anterior",
        "Print...": "Imprimir...",
        "Page Setup...": "Configurar página...",
        "Print Scale...": "Escala de impresión...",
        "Preferences...": "Preferencias...",
        # v0.1.421 (D363) -- los títulos de las ventanas, sin los «...» del menú
        "Preferences": "Preferencias",
        "Recent Projects": "Proyectos recientes",
        "Exit": "Salir",
        # --- Edit -----------------------------------------------------
        "Undo": "Deshacer",
        "Redo": "Rehacer",
        "Copy Image": "Copiar imagen",
        # --- View -----------------------------------------------------
        "Zoom All": "Zoom total",
        "Zoom In": "Aumentar zoom",
        "Zoom Out": "Reducir zoom",
        "Pan": "Desplazar",
        "Zoom Window": "Zoom ventana",
        "Ruler": "Regla",
        "Grid": "Rejilla",
        "Snap": "Snap",
        "Display Options...": "Opciones de visualización...",
        "Display Options": "Opciones de visualización",
        "Grayscale": "Escala de grises",
        # --- Analysis -------------------------------------------------
        "Project Settings...": "Ajustes de proyecto...",
        "Project Settings": "Ajustes de proyecto",
        "Compute": "Calcular",
        "Interpret": "Interpretar",
        "Info Viewer": "Visor de información",
        "Slope Stability Mode": "Modo de estabilidad de taludes",
        "Steady State Groundwater Mode": "Modo de flujo en régimen permanente",
        "Transient Groundwater Mode": "Modo de flujo transitorio",
        # --- Boundaries -----------------------------------------------
        "Add External Boundary": 'Añadir contorno exterior',
        "Add Material Boundary": "Añadir contorno de material",
        "Add Water Table": "Añadir nivel freático",
        "Add Piezometric Line": "Añadir línea piezométrica",
        "Add Tension Crack": "Añadir grieta de tracción",
        # v0.1.121 — capa débil. El término geotécnico castellano es
        # "capa débil" (una junta o interfaz con resistencia propia), no
        # "capa floja", que en obra significa otra cosa.
        "Add Weak Layer": "Añadir capa débil",
        # v0.1.190 (D110) — el rótulo y la ayuda dicen A QUÉ ALCANZA el
        # ajuste, porque hay dos techos de ángulo de base y éste es el
        # que llega a menos. Las entradas viejas se SUSTITUYEN y no se
        # duplican: una clave huérfana en el diccionario es un sitio
        # donde una afirmación retirada sobrevive, que es D107.
        "Maximum base angle on weak-layer clips:":
            "Ángulo máximo de base en recortes de capa débil:",
        "A slice base steeper than this is not a shear plane, and the "
        "limit-equilibrium equations lose their conditioning against "
        "it. It applies ONLY to surfaces a weak layer has clipped, "
        "where a layer that simply stops leaves a near-vertical step. "
        "Every other surface is capped instead by the m-alpha check, "
        "which in purely cohesive soil is a ceiling of 78.5 deg on "
        "the base angle.":
            'Una base de dovela más inclinada que esto no es un plano de corte, y las ecuaciones de equilibrio límite pierden su condicionamiento frente a ella. Se aplica SOLO a las superficies recortadas por una capa débil, donde una capa que simplemente termina deja un escalón casi vertical. Al resto lo limita en su lugar la comprobación de m-alfa, que en suelo puramente cohesivo es un techo de 78.5° sobre el ángulo de base.',
        # v0.1.158 — lo que el valor tecleado hace de verdad. El motor lo
        # lee como ``0 < limite < 90``, así que los dos extremos del rango
        # no aflojan el techo: lo quitan. v0.1.190 añade la tercera rama:
        # entre 78,5 y 90 el techo tecleado es MÁS FLOJO que el de m-alfa,
        # así que no llega a actuar.
        "At 90 deg this ceiling is switched off: no surface a weak "
        "layer clips is discarded for the steepness of its base. The "
        "m-alpha check still caps every screened surface at 78.5 deg "
        "where phi = 0.":
            "A 90° este techo queda desactivado: ninguna superficie "
            "recortada por una capa débil se descarta por la "
            "inclinación de su base. La comprobación de m-alfa sigue "
            "limitando a 78.5° toda superficie cribada con φ = 0.",
        "Applies only to surfaces a weak layer has clipped. Where phi "
        "= 0 the m-alpha check caps the base at 78.5 deg, which is "
        "tighter than this value, so this one never bites there.":
            'Se aplica solo a las superficies recortadas por una capa débil. Con φ = 0 la comprobación de m-alfa limita la base a 78.5°, más estricto que este valor, así que aquí este no llega a actuar.',
        "Applies only to surfaces a weak layer has clipped, and there "
        "it is the tighter of the two ceilings. Every other surface "
        "is capped at 78.5 deg by the m-alpha check where phi = 0.":
            'Se aplica solo a las superficies recortadas por una capa débil, y allí es el más estricto de los dos techos. Al resto lo limita a 78.5° la comprobación de m-alfa con φ = 0.',
        "Weak Layer": "Capa débil",
        "Weak layer material assigned.": "Material de la capa débil asignado.",
        # v0.1.615 (D525)
        "Adopt This Form": "Adoptar esta forma",
        "Replaces the old strength of this material with what is shown "
        "above. OK alone keeps the old one, which the analysis refuses.":
            "Sustituye la resistencia antigua de este material por la que se enseña arriba. Aceptar sin más conserva la antigua, que el cálculo rechaza.",
        "Still in their old form, which the analysis refuses: {0}. Adopt or "
        "edit them in Define Materials.":
            "Siguen en su forma antigua, que el cálculo rechaza: {0}. Adóptalos o edítalos en Definir materiales.",
        # v0.1.614 (D524) -- las etiquetas de los ángulos de Snowden
        "Bedding orientation": "Orientación de la estratificación",
        "A1, bedding up to (clockwise)":
            "A1, estratificación hasta (horario)",
        "B1, rock mass beyond (clockwise)":
            "B1, macizo rocoso desde (horario)",
        "A2, bedding up to (counter-clockwise)":
            "A2, estratificación hasta (antihorario)",
        "B2, rock mass beyond (counter-clockwise)":
            "B2, macizo rocoso desde (antihorario)",
        # v0.1.612 (D516)
        "The weak layer has no material, so it has no strength of its own. "
        "Give it one with Properties → Assign Material by Clicking.":
            "La capa débil no tiene material, así que no aporta resistencia propia. Asígnale uno con Propiedades → Asignar material con clic.",
        "Material removed from the boundary.":
            "Material quitado del contorno.",
        "The boundary has no material.":
            "El contorno no tiene material.",
        # v0.1.126 — búsqueda por enjambre de partículas y mínimos
        # múltiples. "Enjambre de partículas" es el término asentado en
        # castellano para Particle Swarm Optimization.
        "Particle Swarm Search": "Búsqueda por enjambre de partículas",
        "Particle Swarm Search Options":
            "Opciones de la búsqueda por enjambre",
        "Number of particles:": "Número de partículas:",
        "Number of iterations:": "Número de iteraciones:",
        "Number of Mins:": "Número de mínimos:",
        "Report several minima": "Informar de varios mínimos",
        "A slope may have several critical regions. With this on the "
        "search reports the most critical surface of each region "
        "instead of the single global minimum.":
            "Un talud puede tener varias regiones críticas. Con esto "
            "activado la búsqueda informa de la superficie más crítica "
            "de cada región en vez del único mínimo global.",
        "Grouping radius:": "Radio de agrupación:",
        # (v0.1.347, D335: the Particle Swarm note moved to the block of the
        # analysis notes, where it is shown at last; it was translated here
        # and never passed through ``tr``)
        "Two minima closer together than this are the same minimum. "
        "As a percentage of the span of the search space, so it means "
        "the same whatever the model measures.":
            "Dos mínimos más próximos que esto son el mismo mínimo. En "
            "porcentaje de la extensión del espacio de búsqueda, así que "
            "significa lo mismo mida lo que mida el modelo.",
        "Use enhanced particle swarm algorithm":
            "Usar el algoritmo de enjambre mejorado",
        "At the end of each iteration the particles sitting on the "
        "highest factors are scattered again. It keeps a swarm that "
        "has collapsed onto one region still looking elsewhere.":
            "Al final de cada iteración se vuelven a esparcir las "
            "partículas que están sobre los factores más altos. Mantiene "
            "buscando en otras zonas a un enjambre que se ha juntado "
            "todo en una.",
        "Draws every minimum the result reports: the regions a "
        "multimodal search told apart, or the per-sample global "
        "minima of an Overall Slope run.":
            "Dibuja todos los mínimos que informa el resultado: las "
            "regiones que una búsqueda multimodal ha sabido separar, o "
            "los mínimos globales de cada muestra de un cálculo "
            "Overall Slope.",
        "Show GM Surfaces": "Ver superficies de mínimo global",
        "%d distinct minimum surface(s)":
            "%d superficie(s) de mínimo distintas",
        "This search reported no separate minima. They come from the "
        "Particle Swarm search with several minima requested.":
            "Esta búsqueda no ha informado de mínimos separados. Los "
            "produce la búsqueda por enjambre con varios mínimos pedidos.",
        # v0.1.126 — superficie anisótropa. En castellano geotécnico el
        # rumbo/buzamiento de la estratificación es el "buzamiento", y la
        # polilínea que lo orienta es una "superficie anisótropa".
        "Add Anisotropic Surface": "Añadir superficie anisótropa",
        "Anisotropic Surface": "Superficie anisótropa",
        "Anisotropic Surface:": "Superficie anisótropa:",
        "Anisotropic Surface %d": "Superficie anisótropa %d",
        "(none - use the angle above)": "(ninguna: usar el ángulo de arriba)",
        "Polyline that gives the bedding orientation point by point, "
        "for folded anisotropy. The angle is read at the CLOSEST point "
        "of the polyline, not the one directly above.":
            "Polilínea que da la orientación del buzamiento punto a "
            "punto, para anisotropía plegada. El ángulo se lee en el "
            "punto MÁS CERCANO de la polilínea, no en el que queda "
            "justo encima.",
        "Weak Layer Handling": "Tratamiento de capas débiles",
        "Always snap to highest layer": "Pegar siempre a la capa más alta",
        "Automatic case generation": "Generación automática de casos",
        "When a surface touches several layers:":
            "Cuando una superficie toca varias capas:",
        "Most layers to combine (n in 2^n):":
            "Máximo de capas a combinar (n en 2^n):",
        "Snapping to the highest layer costs one analysis per surface. "
        "Automatic case generation tries every combination of the layers "
        "a surface touches and keeps the worst, which is rigorous and "
        "costs 2^n analyses of that surface.":
            "Pegarse a la capa más alta cuesta un análisis por superficie. "
            "La generación automática de casos prueba todas las "
            "combinaciones de las capas que la superficie toca y se queda "
            "con la peor: es rigurosa y cuesta 2^n análisis de esa "
            "superficie.",
        "Above this many layers on one surface, that surface falls back "
        "to snapping to the highest, and the run says so.":
            "Por encima de este número de capas sobre una misma "
            "superficie, esa superficie pasa a pegarse a la más alta, y "
            "el análisis lo advierte.",
        "Simplify Boundary...": "Simplificar contorno...",
        "Geometry Cleanup...": "Limpiar geometría...",
        "Delete Boundary": "Eliminar contorno",
        "Move Vertex": "Mover vértice",
        "Insert Vertex": "Insertar vértice",
        "Delete Vertex": "Eliminar vértice",
        # --- Loading --------------------------------------------------
        "Add Distributed Load...": "Añadir carga distribuida...",
        "Add Line Load...": "Añadir carga lineal...",
        "Seismic Load...": "Carga sísmica...",
        "Delete Load": "Eliminar carga",
        # --- Support --------------------------------------------------
        "Add Support": "Añadir soporte",
        "Add Support Pattern...": "Añadir patrón de soportes...",
        "Delete Support": "Eliminar soporte",
        # --- Surfaces -------------------------------------------------
        "Surface Options...": "Opciones de superficie...",
        "Auto Grid": "Rejilla automática",
        "Add Grid": "Añadir rejilla",
        # v0.1.166 (D102) — la etiqueta ganó puntos suspensivos y la
        # traducción dejó de casar en silencio: tr() cae a la clave, así
        # que el menú decía «Add Grid...» en español. No lo vio nadie
        # porque _mk pasa una VARIABLE a tr() y el escáner AST de
        # test_i18n_coverage_v141 sólo recoge literales constantes.
        "Add Grid...": "Añadir rejilla...",
        # v0.1.168 (D101) — huérfana desde 0.1.157 hasta aquí: la acción
        # que la usa nace en esta versión. Sin puntos suspensivos porque
        # entra en modo de dibujo y no abre ningún diálogo, que es la
        # convención que v0.1.166 midió — y por eso la clave casa tal cual.
        "Add Surface (three points)": "Añadir superficie (tres puntos)",
        # v0.1.168 (D101) — el texto de estado del modo. Hasta esta versión
        # set_tool_mode emitía los hints SIN tr(); ahora los envuelve, y
        # éste es el único con entrada española porque es el único que esta
        # versión hace visible. Los otros 33 siguen cayendo a la clave.
        "Click three points to define a circular surface":
            "Pulsa en tres puntos para definir una superficie circular",
        # v0.1.168 (D101) — una precondición, una frase: la misma clave la
        # emiten el lienzo (al rechazar el tercer clic) y main_window (si
        # el motor se adelanta con su propia guarda), porque el usuario no
        # puede distinguir cuál saltó y no tiene por qué.
        "Those three points are too close to a straight line to define a "
        "circle. Click a third point further from the line through the "
        "first two.":
            "Los tres puntos están casi alineados y no definen ningún "
            "círculo. Pulsa en un tercer punto más alejado de la recta que "
            "pasa por los dos primeros.",
        "Define Limits...": "Definir límites...",
        # --- Properties -----------------------------------------------
        "Define Materials...": "Definir materiales...",
        "Define Materials": "Definir materiales",
        "Define Support...": "Definir soporte...",
        "Assign Materials": "Asignar materiales",
        # v0.1.418 (D355) -- las dos entradas de Propiedades: el modo solo y
        # el panel, cada una con un nombre que dice cuál es
        "Assign Material by Clicking": "Asignar material con clic",
        "Assign Materials Panel...": "Panel de asignar materiales...",
        # --- Water surfaces (v0.1.62) ---------------------------------
        "Assign Water Surface...": "Asignar superficie de agua...",
        "Assign Water Surface": "Asignar superficie de agua",
        "Water Surface:": "Superficie de agua:",
        "Water Table": "Nivel freático",
        "Piezometric Line": "Línea piezométrica",
        "(first of this type)": "(la primera de este tipo)",
        "Apply to materials": "Aplicar a los materiales",
        # --- v0.1.95: panel Assign Water Surface ---------------------
        # Terminología: «superficie de agua» cubre nivel freático y
        # línea piezométrica, como en la referencia.
        "Assign to Materials:": "Asignar a los materiales:",
        # --- v0.1.97: busqueda en paralelo -------------------------
        "Search surfaces in parallel": "Buscar superficies en paralelo",
        "Processors to use:": "Procesadores a usar:",
        "On this computer:": "En este equipo:",
        "of": "de",
        # v0.1.540 (D137): solo la búsqueda por rejilla reparte procesos.
        "Splits the circles of a Grid Search across several processes. The circles are independent, so the result is identical to the last bit; only the clock changes. The other searches run in one process: they draw their surfaces in sequence, each depending on the ones before.":
            "Reparte los círculos de una búsqueda por rejilla entre varios procesos. Los círculos son independientes, así que el resultado es idéntico hasta el último bit; solo cambia el reloj. Las demás búsquedas corren en un solo proceso: generan sus superficies en secuencia, cada una dependiente de las anteriores.",
        "Share of the processors a Grid Search may occupy. Measured on the reference grid, the speed-up is flat from two processes upwards, so taking the whole machine buys nothing and freezes everything else you have open. The other searches use one process whatever this says.":
            "Porcentaje de procesadores que puede ocupar una búsqueda por rejilla. Medido sobre la rejilla de referencia, la aceleración es plana a partir de dos procesos, así que tomar el equipo entero no aporta nada y bloquea todo lo demás que tengas abierto. Las demás búsquedas usan un solo proceso, diga lo que diga este valor.",
        "{search} runs in one process; only the Grid Search splits its surfaces":
            "{search} corre en un solo proceso; solo la búsqueda por rejilla reparte sus superficies",
        "Current Water Surface": "Superficie de agua actual",
        "Select All": "Seleccionar todo",
        "Clear All": "Desmarcar todo",
        "Unticking a material removes its assignment to this surface. Materials assigned to a different water surface are not changed.":
            "Desmarcar un material elimina su asignación a esta superficie. Los materiales asignados a otra superficie de agua no se modifican.",
        "This project has no materials yet.":
            "Este proyecto todavía no tiene materiales.",
        "Draw a water table or a piezometric line first.":
            "Dibuja antes un nivel freático o una línea piezométrica.",
        "Water surface this material takes its pore pressure from. "
        "It must span every abscissa the material occupies.":
            "Superficie de agua de la que este material toma su presión "
            "intersticial. Debe estar definida en toda la abscisa que "
            "ocupa el material.",
        "Hu coefficient": "Coeficiente Hu",
        "u = γw · Hu · h, with h the vertical distance up to the "
        "water surface. Unchecked, the project default applies.":
            "u = γw · Hu · h, siendo h la distancia vertical hasta la "
            "superficie de agua. Sin marcar, se usa el valor por defecto "
            "del proyecto.",
        "Auto Hu (cos²α from the water-surface slope)":
            "Hu automático (cos²α de la pendiente de la superficie)",
        "Assumes the equipotential through the slice base is straight, "
        "which is exact only for an infinite slope.":
            "Supone que la equipotencial que pasa por la base de la dovela "
            "es recta, lo que solo es exacto en talud infinito.",
        "Ordinary/Fellenius: %d of %d slices had a negative "
        "effective normal force; its FoS is underestimated.":
            "Ordinary/Fellenius: %d de %d dovelas tuvieron fuerza normal "
            "efectiva negativa; su FS está subestimado.",
        # --- Multi-stage rapid drawdown (v0.1.68) ---------------------
        "Effective Stress using B-bar": "Tensiones efectivas con B-barra",
        "Duncan, Wright, Wong 3 Stage (1990)":
            "Duncan, Wright, Wong 3 etapas (1990)",
        "Army Corp. Eng. 2 Stage (1970)":
            "Cuerpo de Ingenieros 2 etapas (1970)",
        "Lowe and Karafiath (1960)": "Lowe y Karafiath (1960)",
        "Rapid Drawdown": "Desembalse rápido",
        "Undrained envelope:": "Envolvente no drenada:",
        "Total Stress R Envelope": "Envolvente R en tensiones totales",
        "Kc = 1 Envelope": "Envolvente Kc = 1",
        "(none)": "(ninguna)",
        "Cr:": "Cr:",
        "Angle:": "Ángulo:",
        "d:": "d:",
        "Psi:": "Psi:",
        "All four procedures require the groundwater method to be "
        "Water Surfaces and at least one material marked as "
        "undrained. The three multi-stage ones also need an R or "
        "Kc=1 envelope on it; B-bar needs its B-bar coefficient.":
            "Los cuatro procedimientos exigen que el método de agua sea "
            "superficies de agua y que al menos un material esté marcado "
            "como no drenado. Los tres multietapa necesitan además una "
            "envolvente R o Kc=1 en él; B-barra, su coeficiente B-barra.",
        "Undrained envelope from isotropically consolidated undrained "
        "tests. Needed by the multi-stage drawdown procedures.":
            "Envolvente no drenada de ensayos consolidados isótropos no "
            "drenados. La necesitan los procedimientos multietapa.",
        "Excess pore pressure from loading, on materials marked as "
        "undrained. This is a separate analysis from Rapid Drawdown, "
        "not a prerequisite for it: the two are mutually exclusive.":
            "Exceso de presión intersticial por carga, en materiales "
            "marcados como no drenados. Es un análisis distinto del "
            "desembalse rápido, no un requisito: son excluyentes.",
        "Enables the Drawdown Line tool and computes the factor of "
        "safety after the drawdown. The water table is the INITIAL "
        "level and the drawdown line the final, lower one.":
            "Habilita la herramienta de línea de desembalse y calcula el "
            "factor de seguridad tras el desembalse. El nivel freático es el "
            "nivel INICIAL y la línea de desembalse el final, más bajo.",
        # --- Excess pore pressure, B-bar method (v0.1.75) -------------
        "Excess Pore Pressure": "Exceso de presión intersticial",
        "Material weight creates excess pore pressure":
            "El peso del material genera exceso de presión intersticial",
        "Skempton's B̄: Δu = B̄ · Δσv. Use 0 for a free-draining "
        "material, which then develops no excess however much load "
        "arrives.":
            "B̄ de Skempton: Δu = B̄ · Δσv. Usa 0 para un material "
            "drenante libre, que entonces no desarrolla exceso por mucha "
            "carga que le llegue.",
        "This material's weight loads the materials BENEATH it. It "
        "is a separate question from whether this material develops "
        "excess itself, which is its own B-bar: an embankment over a "
        "clay foundation usually has this on and B-bar = 0.":
            "El peso de este material carga a los materiales que tiene "
            "DEBAJO. Es una pregunta distinta de si este material "
            "desarrolla exceso él mismo, que es su propio B-barra: un "
            "terraplén sobre cimiento arcilloso suele llevar esto "
            "activado y B-barra = 0.",
        # --- Project Settings wiring (v0.1.74) -------------------------
        "Check m-alpha < 0.2": "Comprobar m-alfa < 0.2",
        "Rejects surfaces whose base normal denominator falls below "
        "0.2 (Whitman and Bailey, 1967). In purely cohesive soil that "
        "denominator is the cosine of the base angle exactly, so the "
        "check becomes a ceiling of 78.5 deg on it. Applied to Bishop "
        "simplified, both Janbu, Spencer and GLE / Morgenstern-Price; "
        "the other methods are not screened by it.":
            "Rechaza las superficies cuyo denominador de la normal de "
            "base baja de 0.2 (Whitman y Bailey, 1967). En suelo "
            "puramente cohesivo ese denominador es exactamente el "
            "coseno del ángulo de base, así que la comprobación se "
            "convierte en un techo de 78.5° sobre él. Se aplica a "
            "Bishop simplificado, los dos Janbu, Spencer y GLE / "
            "Morgenstern-Price; los demás métodos no se criban con "
            "ella.",
        # v0.1.418 (D355) -- sin el código de error de la referencia
        "The m-alpha check is ON by default, as in the reference, "
        "which screens surfaces with it. Surfaces it rejects are "
        "marked inadmissible: they keep their factor of safety and "
        "stay in the results; they are only barred from being the "
        "critical surface, unless the next box says otherwise.":
            "La comprobación de m-alfa está ACTIVADA por defecto, como en "
            "la referencia, que filtra superficies con ella. Las "
            "superficies que rechaza se marcan como no admisibles: "
            "conservan su factor de seguridad y siguen en los resultados; "
            "solo se les impide ser la superficie crítica, salvo que la "
            "casilla siguiente diga otra cosa.",
        # v0.1.634 (D492)
        "Let an inadmissible surface be the critical one":
            "Permitir que una superficie inadmisible sea la crítica",
        "Off, the critical surface is the lowest of the admissible ones, "
        "and the analysis notes say when a lower inadmissible surface was "
        "passed over. On, it is the lowest of all the valid ones, "
        "whichever check rejects it (m-alpha, tension on the bases or "
        "between slices), and the notes say so and give the critical one "
        "among the admissible, if any. The statistics, the sensitivity and the back analysis "
        "follow it. Optimize Surfaces still walks through admissible "
        "surfaces only.":
            "Desactivada, la superficie crítica es la más baja de las "
            "admisibles, y las notas del análisis dicen cuándo se dejó a un "
            "lado una inadmisible más baja. Activada, es la más baja de "
            "todas las válidas, la rechace la comprobación que la rechace "
            "(m-alfa, tracción en las bases o entre dovelas), y las notas lo "
            "dicen y dan la crítica entre las admisibles, si hay alguna. La estadística, la sensibilidad y el "
            "retroanálisis la siguen. Optimizar superficies sigue pasando "
            "solo por superficies admisibles.",
        "Percentage of slices:": "Porcentaje de dovelas:",
        "Percentage of slices, counted from the toe, over which the "
        "tensile check applies.":
            "Porcentaje de dovelas, contado desde el pie, sobre el que se "
            "aplica la comprobación de tracción.",
        "First trial value of the factor of safety. A starting "
        "point, not a floor.":
            "Primer valor de tanteo del factor de seguridad. Un punto de "
            "partida, no un mínimo.",
        # v0.1.543 (D473)
        "Lower end of the lambda range of Spencer and GLE / "
        "Morgenstern-Price. Their search starts at {0:g}, the low end of its "
        "calibrated grid, so a lower value would change nothing and the "
        "analysis refuses it.":
            "Extremo inferior del rango de lambda de Spencer y GLE / "
            "Morgenstern-Price. Su búsqueda empieza en {0:g}, el extremo "
            "inferior de su rejilla calibrada, así que un valor menor no "
            "cambiaría nada y el análisis lo rechaza.",
        "Search range for the interslice force scaling factor used by "
        "Spencer and GLE / Morgenstern-Price. It clips a calibrated "
        "grid rather than replacing it; narrowing it below 1.5 can "
        "exclude the solution, as the reference circle of the "
        "validation case needs lambda = 1.49.":
            "Rango de búsqueda del factor de escala de las fuerzas entre "
            "dovelas que usan Spencer y GLE / Morgenstern-Price. Recorta "
            "una rejilla calibrada en lugar de sustituirla; estrecharlo "
            "por debajo de 1.5 puede excluir la solución, ya que el "
            "círculo de referencia del caso de validación necesita "
            "lambda = 1.49.",
        "Interslice force function:": "Función de fuerzas entre dovelas:",
        "Half Sine": "Medio seno",
        "Trapezoidal": "Trapezoidal",
        "Clipped Sine": "Seno recortado",
        "Shape of the interslice force function used by GLE / "
        "Morgenstern-Price. Constant makes GLE equivalent to "
        "Spencer. x runs from 0 at the LEFT end of the surface to 1 "
        "at the right, whatever the failure direction.":
            "Forma de la función de fuerzas entre dovelas que usa GLE / "
            "Morgenstern-Price. Constante hace GLE equivalente a Spencer. "
            "x va de 0 en el extremo IZQUIERDO de la superficie a 1 en el "
            "derecho, sea cual sea la dirección de rotura.",
        "Interslice forces:": "Fuerzas entre dovelas:",
        "Effective (water thrust separated)":
            "Efectivas (empuje del agua aparte)",
        "Total (water thrust included)": "Totales (empuje del agua incluido)",
        "Whether the interslice resultant whose inclination is "
        "prescribed represents the effective force between slices, "
        "with the water pressure on the vertical faces applied "
        "separately, or the total force including it. USACE EM "
        "1110-2-1902 treats both as valid and states that the factor "
        "of safety differs between them. Total is the default and the "
        "convention the published values of these methods are in. "
        "Choose Effective for a slope with water standing over it, "
        "where the total-force assumption makes the factor of safety "
        "depend on the depth of the water. Read by Lowe-Karafiath, "
        "Corps of Engineers #1 and #2 and Janbu Generalized.":
            'Si la resultante entre dovelas cuya inclinación se impone representa la fuerza efectiva entre dovelas, con la presión de agua sobre las caras verticales aplicada aparte, o la fuerza total que la incluye. La EM 1110-2-1902 del USACE da las dos por válidas y advierte de que el factor de seguridad difiere entre ellas. Totales es la opción por defecto y es el convenio en el que están publicados los valores de estos métodos. Elige Efectivas en un talud con agua embalsada encima, donde la hipótesis en fuerzas totales hace que el factor de seguridad dependa del calado. La leen Lowe-Karafiath, Corps of Engineers #1 y #2 y Janbu generalizado.',
        "Transient groundwater": "Filtración transitoria",
        "Staged transient seepage. Its solver options are on the "
        "Transient page, which this switch enables.":
            "Filtración transitoria por etapas. Sus opciones de solver "
            "están en la página Transitorio, que este selector habilita.",
        "Transient groundwater:": "Filtración transitoria:",
        "On": "Activada",
        "Off — switch it on under Groundwater → Advanced":
            "Desactivada — actívala en Agua subterránea → Avanzado",
        "Share one Latin Hypercube stratification across variables":
            "Compartir una estratificación de hipercubo latino entre "
            "variables",
        "Sample i then sits in the same stratum of every variable, so "
        "they move together. It answers a different question from the "
        "independent case and usually widens the spread. No effect on "
        "Monte Carlo, which has no strata to share.":
            "La muestra i queda entonces en el mismo estrato de todas las "
            "variables, así que se mueven juntas. Responde a una pregunta "
            "distinta del caso independiente y suele ampliar la "
            "dispersión. No afecta a Monte Carlo, que no tiene estratos "
            "que compartir.",
        "Applies to the probabilistic and sensitivity analyses and "
        "to the random surface searches (Slope, Block, Path and "
        "Simulated Annealing). Grid and Auto Refine enumerate their "
        "surfaces, so nothing there is drawn at random.":
            "Se aplica a los análisis probabilístico y de sensibilidad y "
            "a las búsquedas aleatorias de superficies (talud, bloque, "
            "trayectoria y recocido simulado). Rejilla y refinado "
            "automático enumeran sus superficies, así que ahí no se "
            "sortea nada.",
        # --- Failure direction, with a picture of it (v0.1.73) ---------
        "Right to Left": "De derecha a izquierda",
        "Left to Right": "De izquierda a derecha",
        "The sliding mass moves towards decreasing x: the crest is "
        "on the right and the toe on the left.":
            "La masa deslizante se mueve hacia x decreciente: la coronación "
            "queda a la derecha y el pie a la izquierda.",
        "The sliding mass moves towards increasing x: the crest is "
        "on the left and the toe on the right.":
            "La masa deslizante se mueve hacia x creciente: la coronación "
            "queda a la izquierda y el pie a la derecha.",
        # --- Water parameters, where the reference puts them (v0.1.72) -
        "Water Parameters": "Parámetros de agua",
        "Use the water pressure grid": "Usar la rejilla de presiones",
        "With the grid off, this material takes its pore pressure "
        "from its own water parameters instead of the grid.":
            "Con la rejilla desactivada, este material toma su presión "
            "intersticial de sus propios parámetros de agua en lugar de "
            "la rejilla.",
        "Define Strength...": "Definir resistencia...",
        "Define Strength": "Definir resistencia",
        "Undrained envelope from isotropically consolidated undrained "
        "tests. Either form is accepted: the conversion between them "
        "is exact, and each procedure is given the one it needs.":
            "Envolvente no drenada de ensayos consolidados isótropos no "
            "drenados. Se admite cualquiera de las dos formas: la "
            "conversión entre ellas es exacta, y a cada procedimiento se "
            "le da la que necesita.",
        "R: Cr = %.4g, φR = %.4g°": "R: Cr = %.4g, φR = %.4g°",
        "Kc = 1: d = %.4g, ψ = %.4g°": "Kc = 1: d = %.4g, ψ = %.4g°",
        # --- Rapid drawdown parameters (v0.1.62) ----------------------
        "Rapid Drawdown Parameters": "Parámetros de desembalse rápido",
        "Undrained Behaviour": "Comportamiento no drenado",
        "B-bar:": "B-barra:",
        "Skempton's B̄: Δu = B̄ · Δσv. Only a material that behaves "
        "undrained retains excess pore pressure after drawdown.":
            "B̄ de Skempton: Δu = B̄ · Δσv. Solo un material de "
            "comportamiento no drenado retiene exceso de presión "
            "intersticial tras el desembalse.",
        "Enable Rapid Drawdown analysis in Project Settings "
        "→ Groundwater → Advanced first.":
            "Activa antes el análisis de desembalse rápido en Ajustes del "
            "proyecto → Agua subterránea → Avanzado.",
        # --- Drawdown level sweep (v0.1.70) ---------------------------
        "Drawdown Level Sweep...": "Barrido de niveles de desembalse...",
        "Drawdown Level Sweep": "Barrido de niveles de desembalse",
        "Number of levels:": "Número de niveles:",
        "Include total drawdown": "Incluir desembalse total",
        "Drawdown level (y)": "Nivel de desembalse (y)",
        "Factor of safety vs drawdown level":
            "Factor de seguridad frente al nivel de desembalse",
        # v0.1.127 — el encabezado del panel de Interpret. Se coló sin
        # traducción porque va dentro de una f-string con comillas
        # simples, que es justo la forma que un rastreador ingenuo no ve;
        # lo cazó el test de cobertura, que sí la ve.
        "Critical surface": "Superficie crítica",
        # v0.1.443 (D401) — la crítica que dibujó el usuario dice de quién
        # es: los contadores de al lado son los de la búsqueda. Y el
        # retroanálisis de Interpretar dice qué superficie tasó: «del
        # cálculo», que es la forma del término desde v0.1.325 («corrida»
        # está retirada; el texto que se decidió la llevaba).
        "Critical surface, defined by the user":
            "Superficie crítica, definida por el usuario",
        "Method: <b>{0}</b>   Valid: {1}   {2}: <b>{3:.3f}</b> (surface "
        "defined by the user)":
            "Método: <b>{0}</b>   Válidas: {1}   {2}: <b>{3:.3f}</b> "
            "(superficie definida por el usuario)",
        "Defined by the user": "Definida por el usuario",
        "Defined by the user: {0}": "Definida por el usuario: {0}",
        "Back-analysed on the critical surface of the run ({0}).":
            "Retroanálisis sobre la superficie crítica del cálculo ({0}).",
        "Back-analysed on the critical surface of the run ({0}), defined by "
        "the user.":
            "Retroanálisis sobre la superficie crítica del cálculo ({0}), "
            "definida por el usuario.",
        "Critical drawdown level": "Nivel de desembalse crítico",
        "total drawdown": "desembalse total",
        "the total drawdown alone would overstate it by":
            "analizar solo el desembalse total lo sobrestimaría en un",
        "No level produced a valid factor of safety.":
            "Ningún nivel produjo un factor de seguridad válido.",
        "Reservoir levels between the initial water table and the "
        "lowest ground in the model. Each one is a full search, so "
        "this is the cost of the run.":
            "Niveles del embalse entre el nivel freático inicial y la cota "
            "de terreno más baja del modelo. Cada uno es una búsqueda "
            "completa, así que es lo que cuesta el cálculo.",
        "Search at a range of reservoir levels. The total "
        "drawdown is not always the critical one.":
            "Busca en un rango de niveles del embalse. El desembalse total "
            "no siempre es el crítico.",
        "Enable Rapid Drawdown analysis in Project Settings "
        "> Groundwater > Advanced first.":
            "Activa antes el análisis de desembalse rápido en Ajustes del "
            "proyecto > Agua subterránea > Avanzado.",
        # --- Tools ----------------------------------------------------
        "Add Text": "Añadir texto",
        "Measure": "Medir",
        "Dimension Length": "Acotar longitud",
        "Dimension Angle": "Acotar ángulo",
        "Material Properties Table": "Tabla de propiedades de materiales",
        # --- Window ---------------------------------------------------
        "New Window": "Nueva ventana",
        "Cascade": "Cascada",
        "Tile Horizontally": "Mosaico horizontal",
        "Tile Vertically": "Mosaico vertical",
        # --- Help -----------------------------------------------------
        "Help Topics": "Temas de ayuda",
        # v0.1.250 — Help Topics opens the online documentation.
        "Opening the documentation in your browser: %s":
            "Abriendo la documentación en el navegador: %s",
        "No browser could be opened; the documentation is at %s":
            "No se pudo abrir el navegador; la documentación está en %s",
        "About OGR Slip2D": "Acerca de OGR Slip2D",
        "Check for Updates": "Buscar actualizaciones",
        # --- Common UI ------------------------------------------------
        "OK": "Aceptar",
        "Cancel": "Cancelar",
        "Apply": "Aplicar",
        "Defaults...": "Valores por defecto...",
        "Name": "Nombre",
        "Color": "Color",
        "Type": "Tipo",
        "Cohesion": "Cohesión",
        "Friction Angle": "Ángulo de rozamiento",
        "Unit Weight": "Peso específico",
        "Saturated Unit Weight": "Peso específico saturado",
        # v0.1.60 — casilla de peso específico saturado
        "Different unit weights above and below the water table. "
        "Requires a water table in the model.":
            "Pesos específicos distintos por encima y por debajo del nivel "
            "freático. Requiere un nivel freático en el modelo.",
        "Saturated bulk unit weight, used below the water table. "
        "It is not the submerged (buoyant) unit weight, so it "
        "should be greater than the unit weight above.":
            "Peso específico aparente saturado, aplicado por debajo del "
            "nivel freático. No es el peso específico sumergido, así que "
            "debe ser mayor que el peso específico por encima.",
        "The saturated unit weight should be greater than the "
        "unit weight above the water table.":
            "El peso específico saturado debería ser mayor que el peso "
            "específico por encima del nivel freático.",
        "Strength Type": "Tipo de resistencia",
        "Pore Pressure": "Presión intersticial",
        "Water Surface": "Superficie de agua",
        "Ready": "Listo",
        "Computing...": "Calculando...",
        "Critical FoS": "FS crítico",
        # v0.1.165 (D96) — con una norma activa los coeficientes
        # parciales se aplican a los DATOS, así que lo que sale no es
        # un factor de seguridad.
        "Over-design factor": "Factor de sobredimensionamiento",
        # v0.1.418 (D355) -- con su punto final, en los dos idiomas.
        # v0.1.430 (D405) -- con código (``reported.*``), y una frase por lo
        # que se da: con Ky o Newmark el valor no es un factor de
        # sobredimensionamiento ni tiene que ser mayor que 1.
        "Design standard applied: {summary} — the reported value is an over-design factor, not a factor of safety, and must exceed 1.":
            "Norma de diseño aplicada: {summary} — el valor indicado es un factor de sobredimensionamiento, no un factor de seguridad, y debe ser mayor que 1.",
        "Design standard applied: {summary} — the reported value is the critical seismic coefficient with the partial factors applied, not an over-design factor.":
            "Norma de diseño aplicada: {summary} — el valor indicado es el coeficiente sísmico crítico con los coeficientes parciales aplicados, no un factor de sobredimensionamiento.",
        "Design standard applied: {summary} — the reported value is the Newmark displacement with the partial factors applied, not an over-design factor.":
            "Norma de diseño aplicada: {summary} — el valor indicado es el desplazamiento de Newmark con los coeficientes parciales aplicados, no un factor de sobredimensionamiento.",
        # la ventana enseña además el factor de la crítica (la barra y el
        # panel de resultados), y su frase dice las dos cosas
        "Design standard applied: {summary} — the critical seismic coefficient is computed with the partial factors applied, and the factor shown for the critical surface is an over-design factor, not a factor of safety, and must exceed 1.":
            "Norma de diseño aplicada: {summary} — el coeficiente sísmico crítico se calcula con los coeficientes parciales aplicados, y el factor que se indica de la superficie crítica es un factor de sobredimensionamiento, no un factor de seguridad, y debe ser mayor que 1.",
        "Design standard applied: {summary} — the critical seismic coefficient and the Newmark displacement are computed with the partial factors applied, and the factor shown for the critical surface is an over-design factor, not a factor of safety, and must exceed 1.":
            "Norma de diseño aplicada: {summary} — el coeficiente sísmico crítico y el desplazamiento de Newmark se calculan con los coeficientes parciales aplicados, y el factor que se indica de la superficie crítica es un factor de sobredimensionamiento, no un factor de seguridad, y debe ser mayor que 1.",
        # v0.1.236 (D93) — la estadística dice lo mismo: con una norma
        # activa cada muestra se factoriza, y lo que se cuenta es el factor
        # de sobredimensionamiento.
        "Design standard applied to every sample: %s — the statistics describe the over-design factor, not the factor of safety.":
            "Norma de diseño aplicada a cada muestra: %s — la estadística describe el factor de sobredimensionamiento, no el factor de seguridad.",
        "Histogram of FoS": "Histograma del FS",
        "Histogram of the over-design factor":
            "Histograma del factor de sobredimensionamiento",
        "failure threshold (FS = 1)": "umbral de rotura (FS = 1)",
        "failure threshold (over-design factor = 1)":
            "umbral de rotura (factor de sobredimensionamiento = 1)",
        "deterministic FoS": "FS determinista",
        "deterministic over-design factor":
            "factor de sobredimensionamiento determinista",
        "mean over-design factor": "factor de sobredimensionamiento medio",
        "Mean factor of safety": "Factor de seguridad medio",
        "Mean over-design factor": "Factor de sobredimensionamiento medio",
        "over-design factor = 1": "factor de sobredimensionamiento = 1",
        "Δ over-design factor": "Δ factor de sobredimensionamiento",
        # v0.1.237 (D87) — una fila de «Pick GM Surfaces» dice qué
        # superficie es, con sus extremos: las dos masas de un círculo, o
        # una compuesta y su círculo, se leían igual.
        "%d: circle centre (%.2f, %.2f) r = %.2f, x from %.2f to %.2f":
            "%d: círculo centro (%.2f, %.2f) r = %.2f, x de %.2f a %.2f",
        "%d: composite surface, circle centre (%.2f, %.2f) r = %.2f, "
        "x from %.2f to %.2f":
            "%d: superficie compuesta, círculo centro (%.2f, %.2f) "
            "r = %.2f, x de %.2f a %.2f",
        "%d: non-circular surface, x from %.2f to %.2f":
            "%d: superficie no circular, x de %.2f a %.2f",
        # v0.1.252 (D251)
        "%d: weak-layer surface, x from %.2f to %.2f":
            "%d: superficie de capa débil, x de %.2f a %.2f",
        # v0.1.255 (D128) — la ventana de estadísticas dice sobre qué
        # superficie se muestreó Global Minimum, y aparta los avisos de
        # cambio de masa o de caso de «lo que no pudo hacer».
        "Sampled surface: %s": "Superficie muestreada: %s",
        "circle of centre (%.2f, %.2f) and radius %.2f":
            "círculo de centro (%.2f, %.2f) y radio %.2f",
        "composite surface clipped from the circle of centre "
        "(%.2f, %.2f) and radius %.2f":
            "superficie compuesta recortada del círculo de centro "
            "(%.2f, %.2f) y radio %.2f",
        "polyline of %d vertices": "poligonal de %d vértices",
        "along the weak layer %s": "por la capa débil %s",
        "its base: %s": "su base: %s",
        ", from x = %.2f to %.2f": ", de x = %.2f a %.2f",
        "a layer with no material": "una capa sin material",
        "Samples that answered for another mechanism:":
            "Muestras que contestaron por otro mecanismo:",
        "Optimisation moves the vertices of a polyline. The critical "
        "surface of this method runs along a weak layer, and the base it "
        "is clipped from is not a polyline either.":
            "La optimización mueve los vértices de una poligonal. La "
            "superficie crítica de este método va por una capa débil, y la "
            "base de la que se recorta tampoco es una poligonal.",
        # Las cuatro frases son del MOTOR (``probabilistic.py``, constantes
        # ``_CPS_*``) y Interpret las busca por su valor: si cambian allí,
        # cambian aquí (lo comprueba test_surface_key_endpoints_v1237).
        "No critical probabilistic surface: this search steers on the "
        "factors of safety it computes, so it analyses different surfaces "
        "in every sample and none of them has a probability of failure of "
        "its own. It is computed for the Grid, Slope, Path and Block "
        "searches.":
            "Sin superficie probabilística crítica: esta búsqueda se guía "
            "por los factores de seguridad que calcula, así que analiza "
            "superficies distintas en cada muestra y ninguna tiene una "
            "probabilidad de rotura propia. Solo se calcula con las "
            "búsquedas por rejilla, de talud, por caminos y por bloques.",
        "No critical probabilistic surface: the search minimised the "
        "critical seismic coefficient Ky, and the critical probabilistic "
        "surface is defined on the factor of safety.":
            "Sin superficie probabilística crítica: la búsqueda minimizó el "
            "coeficiente sísmico crítico Ky, y la superficie probabilística "
            "crítica se define sobre el factor de seguridad.",
        "No critical probabilistic surface: too few valid samples to "
        "estimate one.":
            "Sin superficie probabilística crítica: demasiado pocas muestras "
            "válidas para estimarla.",
        "No critical probabilistic surface: no surface of the search had a "
        "factor of safety in every sample, and a probability of failure "
        "counted over some of the samples only is not comparable with the "
        "others.":
            "Sin superficie probabilística crítica: ninguna superficie de la "
            "búsqueda tuvo factor de seguridad en todas las muestras, y una "
            "probabilidad de rotura contada solo sobre algunas de ellas no "
            "es comparable con las demás.",
        "Language": "Idioma",
        "Theme": "Tema",
        "Light": "Claro",
        "Dark": "Oscuro",
        # Status bar
        "Coordinates": "Coordenadas",
        "SNAP": "SNAP",
        "GRID": "REJILLA",
        "ORTHO": "ORTO",
        "OSNAP": "OSNAP",
        # --- v0.1.116: arrancamiento del refuerzo -------------------
        # Terminologia: «arrancamiento» (pullout), «descabezamiento»
        # (stripping), «adherencia» (bond/adhesion), «coeficiente de
        # interaccion» (coefficient of interaction), «anclaje»
        # (anchorage), «paramento» (slope face).
        "Adhesion and friction angle": "Adhesión y ángulo de rozamiento",
        "Coefficient of interaction (Ci)": "Coeficiente de interacción (Ci)",
        "Friction factor (F*)": "Factor de rozamiento (F*)",
        "Linear (Mohr-Coulomb)": "Lineal (Mohr-Coulomb)",
        "Hyperbolic": "Hiperbólica",
        "None": "Ninguno",
        "Slope face": "Paramento",
        "Embedded end": "Extremo embebido",
        "Both ends": "Ambos extremos",
        "Constant": "Constante",
        "Function of depth": "Función de la profundidad",

        # --- v0.1.122 · muro de contención por presión fluida equivalente
        # Terminología: el empuje se cuantifica con una PRESIÓN FLUIDA
        # EQUIVALENTE, que es el término castellano corriente para el peso
        # específico ficticio del que se deduce el empuje; el diagrama que
        # resulta es el DIAGRAMA DE PRESIONES, y su resultante actúa en el
        # CENTROIDE. «Trasdós» es la cara del muro contra el terreno.
        "Retaining Wall (EFP)": "Muro de contención (presión fluida)",
        "Retaining wall defined by an equivalent fluid pressure profile. "
        "The profile is integrated from the crest down to the slip "
        "surface, so the force depends on where the surface cuts the wall.":
            "Muro de contención definido por un perfil de presión fluida "
            "equivalente. El perfil se integra desde la coronación hasta la "
            "superficie de rotura, así que la fuerza depende de por dónde la "
            "superficie corta el muro.",
        "Uniform": "Uniforme",
        # "Triangular" y "Trapezoidal" se escriben igual en castellano; van
        # en la lista blanca del test de traducciones perezosas, con
        # "Horizontal" y las demás cognadas que ya estaban.
        "Triangular": "Triangular",
        "At the slip surface": "En la superficie de rotura",
        "At the centroid of the pressure diagram":
            "En el centroide del diagrama de presiones",
        "Custom Pressure Profile (points)":
            "Perfil de presión personalizado (puntos)",
        "Relative distance from crest":
            "Distancia relativa desde la coronación",
        "Pressure": "Presión",
        "(no support type in this model can be patterned)":
            "(ningún tipo de soporte de este modelo admite fila)",
        "Distance (m)": "Distancia (m)",
        "Force (kN)": "Fuerza (kN)",

        # --- v0.1.123 · pilote de Ito y Matsui
        # Terminología: el modo de rotura por CORTANTE es el que ya había
        # -la resistencia de la sección-, y el de ITO Y MATSUI es la
        # presión que el terreno en fluencia ejerce sobre la fila. El
        # nombre de los autores no se traduce, como «Monte Carlo».
        "Shear": "Cortante",
        "Ito & Matsui": "Ito & Matsui",
        "Pile or micropile providing transverse shear resistance. In "
        "Shear mode the applied force is constant along the pile = pile "
        "shear ÷ spacing; in Ito & Matsui mode it is the integrated soil "
        "pressure on the row, which grows with depth.":
            "Pilote o micropilote que resiste transversalmente. En modo "
            "cortante la fuerza aplicada es constante a lo largo del "
            "pilote = cortante del pilote ÷ separación; en modo Ito & "
            "Matsui es la presión del terreno integrada sobre la fila, que "
            "crece con la profundidad.",

        # --- v0.1.124 · ancla helicoidal y diagrama de fuerza -----------
        # Terminología: «arrancamiento» (pullout) y «descabezamiento»
        # (stripping) ya venían de v0.1.116; se añaden los tres tipos de
        # rotura de cada uno. «Rotura somera» es la que rompe hasta la
        # superficie, «corte cilíndrico» la que moviliza el cilindro de
        # suelo entre placas, y «hundimiento» la capacidad portante de una
        # placa, que en castellano geotécnico es hundimiento y no
        # «apoyo». «Hélice» y «fuste» son los términos corrientes.
        "Helical Anchor": "Anclaje helicoidal",
        "Screw anchor with helical plates. The capacity is computed from "
        "the soil, not entered: shallow failure, cylindrical shear and "
        "individual bearing compete for pullout and for stripping, and "
        "the diagram steps as the slip surface passes each plate.":
            "Anclaje de hélices atornillado. La capacidad no se escribe, "
            "se calcula del terreno: la rotura somera, el corte cilíndrico "
            "y el hundimiento individual compiten en arrancamiento y en "
            "descabezamiento, y el diagrama escalona al pasar cada placa.",
        "Round": "Redondo",
        "Square": "Cuadrado",
        # v0.1.629 (spec 013)
        "Capped at 2 diameters": "Con tope a 2 diámetros",
        "Whole vertical stress": "Con toda la tensión vertical",

        "Support Force Diagram...": "Diagrama de fuerza del soporte...",
        # v0.1.513 (D456) -- Interpret's vertex menu
        "Copy Coordinates": "Copiar coordenadas",
        "Coordinates copied: ({0}, {1}).": "Coordenadas copiadas: ({0}, {1}).",
        "Support Force Diagram": "Diagrama de fuerza del soporte",
        "Requires at least one support in the model.":
            "Requiere al menos un soporte en el modelo.",
        "Support:": "Soporte:",
        "Distance from head (m)": "Distancia desde la cabeza (m)",
        # v0.1.254 (D97): un tipo medido desde la coronación se dibuja desde
        # ella, y uno a nivel no tiene coronación y el análisis lo deja fuera.
        "Distance from crest (m)": "Distancia desde la coronación (m)",
        "This support is level and its type is measured from the crest: it "
        "has no crest, and the analysis leaves it out.":
            "Este soporte está a nivel y su tipo se mide desde la "
            "coronación: no tiene coronación, y el análisis lo deja fuera.",
        "Force per metre of slope (kN/m)":
            "Fuerza por metro de talud (kN/m)",
        "Applied": "Aplicada",
        "At the slip surface: %.4f kN/m":
            "En la superficie de rotura: %.4f kN/m",
        "Pullout": "Arrancamiento",
        "Stripping": "Descabezamiento",
        "Tensile": "Tracción",
        "Pullout - shallow failure": "Arrancamiento - rotura somera",
        "Pullout - cylindrical shear": "Arrancamiento - corte cilíndrico",
        "Pullout - individual bearing":
            "Arrancamiento - hundimiento individual",
        "Stripping - shallow failure": "Descabezamiento - rotura somera",
        "Stripping - cylindrical shear":
            "Descabezamiento - corte cilíndrico",
        "Stripping - individual bearing":
            "Descabezamiento - hundimiento individual",
        "This support type publishes no failure modes; only the applied "
        "force is shown.":
            'Este tipo de soporte no publica modos de rotura; solo se muestra la fuerza aplicada.',
        # v0.1.163, defecto D95 -- un perfil de adherencia que no se
        # construye deja al soporte con su envolvente a tensión nula, y
        # hasta esta versión ni el lienzo ni el diagrama lo decían.
        "The bond profile of this support could not be built (%s): the "
        "capacities below are its envelope at zero effective stress, not "
        "the ones the stress state would give.":
            "No se ha podido construir el perfil de adherencia de este "
            "soporte (%s): las capacidades de abajo son su envolvente a "
            "tensión efectiva nula, no las que daría el estado tensional.",
        # v0.1.231 (D227): un soporte cuyo suelo no se puede leer se declara.
        "This support cannot be priced (%s): the analysis leaves it out.":
            "Este soporte no se puede calcular (%s): el análisis lo deja "
            "fuera.",
        "Bond profile could not be built (%s): the forces above are the "
        "envelope at zero effective stress.":
            "No se ha podido construir el perfil de adherencia (%s): las "
            "fuerzas de arriba son la envolvente a tensión efectiva nula.",

        "The helix spacing of support '%s' is %.2f times the average "
        "helix diameter. Design guides recommend 5 to 12.":
            "La separación entre hélices del soporte «%s» es %.2f veces "
            "el diámetro medio. Las guías de diseño recomiendan de 5 a 12.",
        "The shaft of support '%s' is not narrower than its helices, so "
        "the plates have no bearing area and the anchor carries nothing "
        "in pullout.":
            "El fuste del soporte «%s» no es más estrecho que sus "
            "hélices, así que las placas no tienen área de apoyo y el "
            "anclaje no resiste nada al arrancamiento.",
        "The %d helices of support '%s' do not fit at %.2f m: the spacing "
        "used is %.2f m, the anchor length divided by the number of gaps.":
            "Las %d hélices del soporte «%s» no caben a %.2f m: la "
            "separación empleada es %.2f m, la longitud del anclaje "
            "dividida entre el número de huecos.",

        # --- v0.1.125 · filtración transitoria acoplada -----------------
        # Terminología: «embalse» para el agua prescrita por condiciones
        # de contorno, «perímetro mojado» para la parte del contorno que
        # toca, «desembalse» para bajarlo (el término ya está en el
        # programa desde v0.1.7, en la línea de desembalse) y «succión
        # matricial» para la presión intersticial negativa. «Corte» de la
        # succión y no «recorte»: es un tope, no una poda.
        "Reservoir on the left, at Value":
            "Embalse por la izquierda, a la cota de Valor",
        "Reservoir on the right, at Value":
            "Embalse por la derecha, a la cota de Valor",
        "Select a boundary to assign to.":
            "Elige un contorno al que asignar.",
        "No boundary node is below that level on that side: "
        "nothing was assigned.":
            "Ningún nodo del contorno queda bajo esa cota por ese lado: "
            "no se ha asignado nada.",
        "Reservoir at %.3f: %d node(s) submerged.  ":
            "Embalse a %.3f: %d nodo(s) sumergido(s).  ",

        "Groundwater analysis: %s": "Análisis de filtración: %s",
        "Cannot compute: %s": "No se puede calcular: %s",
        # v0.1.301 (D292) — Undo and Redo name their step. The steps keep
        # their English name in the stack (the agent reads it in
        # project_history); these are what the Edit menu shows.
        "Undo {0}": "Deshacer «{0}»",
        "Redo {0}": "Rehacer «{0}»",
        "Nothing to undo.": "No hay nada que deshacer.",
        "Nothing to redo.": "No hay nada que rehacer.",
        "Undone: {0}": "Deshecho: {0}",
        "Redone: {0}": "Rehecho: {0}",
        "{0}: what it had to take away was not in the model.":
            "{0}: lo que había que quitar no estaba en el modelo.",
        "(kept, changed since: {0})": "(se conserva lo cambiado después: {0})",
        "Finish the edit in progress first.": "Termina antes la edición en curso.",
        "Remove Boundary": "Eliminar contorno",
        "Add Material": "Añadir material",
        "Add Distributed Load": "Añadir carga distribuida",
        "Add Line Load": "Añadir carga lineal",
        "Edit Boundary": "Editar contorno",
        "Macro": "Macro",
        "Add Block Search Object": "Añadir objeto de búsqueda por bloques",
        "Change slope angle": "Cambiar ángulo del talud",
        "Geometry cleanup": "Limpieza de geometría",
        "Set annotation": "Definir anotación",
        "Delete annotations": "Eliminar anotaciones",
        "Import properties": "Importar propiedades",
        "Set load": "Definir carga",
        "Delete loads": "Eliminar cargas",
        "Set seismic load": "Definir carga sísmica",
        "Set seismic record": "Definir registro sísmico",
        "Delete seismic record": "Eliminar registro sísmico",
        "Set material": "Definir material",
        "Delete material": "Eliminar material",
        "Assign material": "Asignar material",
        "Define model": "Definir modelo",
        "Reshape External boundary": 'Remodelar contorno exterior',
        "Python script": "Script de Python",
        "Change settings": "Cambiar ajustes",
        "Set tension crack": "Definir grieta de tracción",
        "Set focus object": "Definir objeto de foco",
        "Delete focus objects": "Eliminar objetos de foco",
        "Add user surface": "Añadir superficie de usuario",
        "Delete user surfaces": "Eliminar superficies de usuario",
        "Set support type": "Definir tipo de soporte",
        "Delete support type": "Eliminar tipo de soporte",
        "Set support": 'Colocar soporte',
        "Add support pattern": "Añadir patrón de soportes",
        "Delete supports": "Eliminar soportes",
        "Ungroup support pattern": "Desagrupar patrón de soportes",
        "Generate FE mesh": "Generar malla de elementos finitos",
        "Reset FE mesh": "Borrar la malla de elementos finitos",
        "Set boundary conditions": "Definir condiciones de contorno",
        "Restore default boundary conditions":
            "Restaurar las condiciones de contorno por defecto",
        "Water pressure grid": "Rejilla de presiones de agua",
        "Delete water pressure grid": "Eliminar rejilla de presiones de agua",
        "Compute groundwater": "Calcular agua subterránea",
        # v0.1.303 (D292) — the window's own steps of this family
        "Define materials": "Definir materiales",
        "Assign water surface": "Asignar superficie de agua",
        "Hydraulic properties": "Propiedades hidráulicas",
        # v0.1.304 (D292) — loads and supports
        "Seismic records": "Registros sísmicos",
        "Define support types": "Definir tipos de soporte",
        "Stretch support": "Estirar soporte",
        "Modify support pattern": "Modificar patrón de soportes",
        "Move support": "Mover soporte",
        # v0.1.305 (D292)
        "Edit annotations": "Editar anotaciones",
        # v0.1.298 (D298) — rules.ORPHAN_ASSIGNMENT and the question
        "The region at ({0:.2f}, {1:.2f}) is assigned a material that no longer exists. Assign it another material (Properties > Assign Materials); a surface through it cannot be analysed.":
            "La región en ({0:.2f}, {1:.2f}) tiene asignado un material que ya no existe. Asígnale otro material (Propiedades > Asignar materiales); una superficie que la cruce no se puede analizar.",
        "Compute anyway? Every surface through that region will be discarded.":
            "¿Calcular de todos modos? Se descartará toda superficie que cruce esa región.",
        # v0.1.297 (D304) — the results panel of an earlier model
        "Results of an earlier model: compute again.":
            "Resultados de un modelo anterior: vuelve a calcular.",
        # v0.1.294 (D289b) — the reasons of the disabled menu actions
        "Needs a probabilistic or sensitivity analysis: enable one in Project Settings > Statistics.":
            "Necesita un análisis probabilista o de sensibilidad: actívalo en Ajustes de proyecto > Estadística.",
        "Needs random variables: Statistics > Random Variables.":
            "Necesita variables aleatorias: Estadística > Variables aleatorias.",
        "Needs a statistics result: compute the statistics first.":
            "Necesita un resultado estadístico: calcula primero la estadística.",
        "Drawdown Line is only available when Project Settings > Groundwater > Advanced > Rapid Drawdown is enabled.":
            "La línea de desembalse solo está disponible con el desembalse rápido activado en Ajustes de proyecto > Agua subterránea > Avanzado.",
        "Drawdown Level Sweep is only available when Project Settings > Groundwater > Advanced > Rapid Drawdown is enabled.":
            "El barrido de niveles de desembalse solo está disponible con el desembalse rápido activado en Ajustes de proyecto > Agua subterránea > Avanzado.",
        # v0.1.293 (D291b) — what D291 left in English in the main window
        "FE mesh: {0} elements, {1} nodes, min angle {2:.1f} deg":
            "Malla de elementos finitos: {0} elementos, {1} nodos, ángulo mínimo {2:.1f}°",
        "boundary conditions":
            "condiciones de contorno",
        "seepage field":
            "campo de filtración",
        "transient results":
            "resultados transitorios",
        "initial conditions of the transient":
            "condiciones iniciales del transitorio",
        # v0.1.318 (D300, family a) — the interpretation windows, the
        # statistics window, the charts and the two dialogs whose messages
        # were the last ones outside tr()
        "closure |E_n|/max|E| = {0:.1f} % — expected for moment-only "
        "methods":
            "cierre |E_n|/max|E| = {0:.1f} % — esperable en los métodos "
            "que solo equilibran momentos",
        " (x {0:.2f} to {1:.2f})": " (x de {0:.2f} a {1:.2f})",
        "<b>Cumulative distribution (text fallback)</b><br>Surfaces with FoS "
        "&lt; 1.0 : {0} / {1}<br>P(FoS &lt; 1) ≈ {2:.3%}<br><i>Install "
        "matplotlib for an interactive CDF plot.</i>":
            "<b>Distribución acumulada (en texto)</b><br>Superficies con FS "
            "&lt; 1,0: {0} / {1}<br>P(FS &lt; 1) ≈ {2:.3%}<br><i>Instala "
            "matplotlib para un gráfico interactivo de la distribución.</i>",
        "<b>matplotlib is required for interactive charts.</b><br>Install it "
        "with:<br><code>pip install matplotlib</code>":
            "<b>Los gráficos interactivos necesitan matplotlib.</b><br>"
            "Instálalo con:<br><code>pip install matplotlib</code>",
        "<b>{0}</b> surfaces pass within {1} m of ({2:.2f}, {3:.2f}).<br>":
            "<b>{0}</b> superficies pasan a menos de {1} m de ({2:.2f}, "
            "{3:.2f}).<br>",
        "A flat tail means the sample count is sufficient; a curve still "
        "drifting means more samples are needed.":
            "Una cola plana indica que el número de muestras basta; una curva "
            "que aún se mueve indica que hacen falta más.",
        "Area (m²)": "Área (m²)",
        "CDF over {0} surfaces": "Distribución acumulada de {0} superficies",
        "Centre ({0:.2f}, {1:.2f}) — best FoS at this centre = {2:.3f}":
            "Centro ({0:.2f}, {1:.2f}) — FS mínimo en este centro = {2:.3f}",
        "Centre X": "Centro X",
        "Centre Y": "Centro Y",
        "Convergence Plot...": "Gráfico de convergencia...",
        "Correlation coefficient. A negative value is the usual case for "
        "cohesion and friction angle.":
            "Coeficiente de correlación. Lo habitual entre la cohesión y el "
            "ángulo de rozamiento es un valor negativo.",
        "Critical Probabilistic Surface": "Superficie probabilística crítica",
        "Critical surface — {0} slices — global FoS = {1:.3f}":
            "Superficie crítica — {0} dovelas — FS global = {1:.3f}",
        "Cumulative Plot...": "Gráfico acumulado...",
        "Define User Data...": "Definir datos de usuario...",
        "Discharge section": "Sección de descarga",
        "Distribution over {0} valid surfaces":
            "Distribución de {0} superficies válidas",
        "Enter four numbers: x0,y0,x1,y1":
            "Introduce cuatro números: x0,y0,x1,y1",
        "Flow Vectors": "Vectores de flujo",
        "FoS": "FS",
        "FoS = {0:.4f}{1}": "FS = {0:.4f}{1}",
        "FoS vs Radius — {0} surfaces": "FS frente al radio — {0} superficies",
        "Free Body Diagram — slice {0} ({1})":
            "Diagrama de sólido libre — dovela {0} ({1})",
        "Histogram Plot...": "Histograma...",
        "Iteration History...": "Historial de iteraciones...",
        # v0.1.651 (D574)
        "Another program has it open: {0}":
            "Lo tiene abierto otro programa: {0}",
        "It is a folder, not a file: {0}": "Es una carpeta, no un archivo: {0}",
        "There is no permission, or another program has it open: {0}":
            "No hay permiso, o lo tiene abierto otro programa: {0}",
        "The folder does not exist: {0}": "La carpeta no existe: {0}",
        "The file does not exist: {0}": "El archivo no existe: {0}",
        "The disk is full: {0}": "El disco está lleno: {0}",
        # v0.1.650 (D573)
        "Expression of the nodal values, for example  H - 25\n"
        "H: total head ({0})\nP: pressure head ({0})\n"
        "u: pore pressure ({1})":
            "Expresión con los valores de los nodos, por ejemplo  H - 25\n"
            "H: altura total ({0})\nP: altura de presión ({0})\n"
            "u: presión intersticial ({1})",
        "it has no finite value": "no tiene un valor finito",
        "{0}, at node {1} ({2:.3f}, {3:.3f})":
            "{0}, en el nodo {1} ({2:.3f}, {3:.3f})",
        # v0.1.649 (D572)
        "The slip centres are painted one cell each, in one colour, so there "
        "are no iso-lines to draw between them. They are for the groundwater "
        "fields: choose one in Contour Options.":
            "Cada centro se pinta con una celda de un solo color, así que no "
            "hay isolíneas que dibujar entre ellos. Son para los campos del "
            "agua subterránea: elige uno en Opciones de contorno.",
        "Line of thrust unavailable for this result":
            "La línea de empuje no está disponible para este resultado",
        # v0.1.648 (D569)
        "There is no line of thrust to draw":
            "No hay línea de empuje que dibujar",
        "There is no free body diagram to draw":
            "No hay diagrama de cuerpo libre que dibujar",
        "{0}: {1}. Those the method left on this surface do not balance over "
        "the whole mass; another method may give them.":
            "{0}: {1}. Las que dejó el método en esta superficie no "
            "equilibran la masa entera; puede que otro método sí las dé.",
        "  (the iteration of the method leaves {0:.1f} % of the largest E at "
        "the end)":
            "  (la iteración del método deja al final un {0:.1f} % de la E "
            "mayor)",
        "the iteration of the method leaves {0:.1f} % of the largest E at "
        "the last slice":
            "la iteración del método deja un {0:.1f} % de la E mayor en la "
            "última dovela",
        "Method": "Método",
        "Method: <b>{0}</b><br><i>No valid surfaces ({1} invalid)</i>":
            "Método: <b>{0}</b><br><i>Ninguna superficie válida ({1} no "
            "válidas)</i>",
        "Method: <b>{0}</b><br><i>{1} valid surfaces, none with a critical "
        "seismic coefficient: no coefficient within the search range brings "
        "them to the target factor of safety.</i>":
            "Método: <b>{0}</b><br><i>{1} superficies válidas, ninguna con "
            "coeficiente sísmico crítico: ningún coeficiente del intervalo de "
            "búsqueda las lleva al factor de seguridad objetivo.</i>",
        "Method: <b>{0}</b><br>Valid surfaces: <b>{1}</b> / {2}<br>{3}<br>"
        "<b>{4}</b><br>{5} = <span style='color:{6}; font-size:14pt;'><b>{7}"
        "</b></span>{8}<br>Iterations: {9}<br>Centre: ({10}, {11})"
        "<br>Radius: {12}":
            "Método: <b>{0}</b><br>Superficies válidas: <b>{1}</b> / {2}<br>"
            "{3}<br><b>{4}</b><br>{5} = <span style='color:{6}; "
            "font-size:14pt;'><b>{7}</b></span>{8}<br>Iteraciones: {9}<br>"
            "Centro: ({10}, {11})<br>Radio: {12}",
        "No (x, y, value) rows could be parsed from the file.":
            "No se pudo leer ninguna fila (x, y, valor) del archivo.",
        "No results.": "Sin resultados.",
        "No slices available.": "No hay dovelas.",
        "No valid surfaces to scatter.":
            "No hay superficies válidas para el gráfico de dispersión.",
        "Normal flux through the section:\n\nQ = {0:.6e}  (per unit width)\n\n"
        "Sign convention: positive when the flow crosses towards the section "
        "normal, i.e. the tangent rotated +90 deg. Reversing the section "
        "reverses the sign.":
            "Caudal normal a través de la sección:\n\nQ = {0:.6e}  (por "
            "unidad de anchura)\n\nConvenio de signos: positivo cuando el "
            "flujo cruza hacia la normal de la sección, es decir, la "
            "tangente girada +90°. Invertir la sección invierte el signo.",
        "OGR Slip2D — Interpret — {0}": "OGR Slip2D — Interpretar — {0}",
        "P(FoS<1) = {0:.2%}": "P(FS<1) = {0:.2%}",
        "Phreatic Surface": "Superficie freática",
        "Piezometric Lines": "Líneas piezométricas",
        "Post-processing — read-only view. Close this window to return to "
        "the model.":
            "Posproceso — vista de solo lectura. Cierra esta ventana para "
            "volver al modelo.",
        "Query...": "Consulta...",
        "Radius": "Radio",
        "Result Table — {0} surfaces":
            "Tabla de resultados — {0} superficies",
        "Row {0} is not numeric.": "La fila {0} no es numérica.",
        "Scatter Plot...": "Gráfico de dispersión...",
        "Selected surface at ({0:.2f}, {1:.2f}) — FoS = {2:.3f}":
            "Superficie elegida en ({0:.2f}, {1:.2f}) — FS = {2:.3f}",
        "Sensitivity Plot...": "Gráfico de sensibilidad...",
        "Slice {0}: α={1:.1f}°, b={2:.2f} m, FoS={3:.4f}":
            "Dovela {0}: α={1:.1f}°, b={2:.2f} m, FS={3:.4f}",
        "Slices": "Dovelas",
        "Streamlines": "Líneas de corriente",
        "Values along surface (FoS={0:.3f})":
            "Valores a lo largo de la superficie (FS={0:.3f})",
        "iterations: {0}": "iteraciones: {0}",
        "matplotlib not installed.": "matplotlib no está instalado.",
        "matplotlib not installed. Run <code>pip install matplotlib</code> "
        "to enable interactive charts.":
            "matplotlib no está instalado. Ejecuta <code>pip install "
            "matplotlib</code> para tener gráficos interactivos.",
        "mean = {0:.4f}": "media = {0:.4f}",
        "nodes: {0}": "nodos: {0}",
        "samples: {0}   |   mean: {1:.4f}   |   std dev: {2:.4f}   |   min: "
        "{3:.4f}   |   max: {4:.4f}\nprobability of failure: {5:.2f} %   |   "
        "reliability index: {6:.3f} (lognormal {7:.3f})   |   ":
            "muestras: {0}   |   media: {1:.4f}   |   desv. típica: {2:.4f}"
            "   |   mín: {3:.4f}   |   máx: {4:.4f}\nprobabilidad de rotura: "
            "{5:.2f} %   |   índice de fiabilidad: {6:.3f} (lognormal "
            "{7:.3f})   |   ",
        "seepage-face nodes: {0}": "nodos de la cara de rezume: {0}",
        "support {0}": "soporte {0}",
        "value": "valor",
        "{0}  —  no valid surface": "{0}  —  ninguna superficie válida",
        "{0} points": "{0} puntos",
        "Free Body Diagram": "Diagrama de sólido libre",
        "Section as x0,y0,x1,y1:": "Sección como x0,y0,x1,y1:",
        # v0.1.420 (D360) -- se pide desde 1, como se numeran en pantalla
        "Slice number:": "Número de dovela:",
        # v0.1.319 (D300, family b) — the canvas, its tool tips and context
        # menus, the data tips, the results panel and the status bar
        # v0.1.418 (D355) -- the canvas tip of a region: the data tip's head
        # (``data_tips.region_heading``) and the area under it
        "area: {0:.2f} m²": "área: {0:.2f} m²",
        "<b>Support force</b><br>Magnitude: {0:.1f} kN/m<br>Angle: "
        "{1:.1f}°<br>Mode: {2}":
            '<b>Fuerza del soporte</b><br>Magnitud: {0:.1f} kN/m<br>Ángulo: {1:.1f}°<br>Modo: {2}',
        "<b>{0}</b><br><i>Type:</i> {1}<br><i>Length:</i> {2:.2f} m<br>"
        "<i>Axis:</i> {3:.1f}°<br><i>Application:</i> {4}<br>"
        "<i>Orientation:</i> {5}":
            "<b>{0}</b><br><i>Tipo:</i> {1}<br><i>Longitud:</i> {2:.2f} m"
            "<br><i>Eje:</i> {3:.1f}°<br><i>Aplicación:</i> {4}<br>"
            "<i>Orientación:</i> {5}",
        "<br><i>Force at head:</i> {0:.1f} kN/m<br><i>Force at midpoint:</i> "
        "{1:.1f} kN/m":
            "<br><i>Fuerza en la cabeza:</i> {0:.1f} kN/m<br><i>Fuerza en el "
            "punto medio:</i> {1:.1f} kN/m",
        "<br><i>Force at midpoint:</i> {0:.1f} kN/m<br><i>Force at the "
        "foot:</i> {1:.1f} kN/m":
            "<br><i>Fuerza en el punto medio:</i> {0:.1f} kN/m<br><i>Fuerza "
            "en el pie:</i> {1:.1f} kN/m",
        "Active: <b>{0}</b>": "Activo: <b>{0}</b>",
        # v0.1.500 (D438) -- the centre map of a Ky or Newmark run
        "Centre ({0:.2f}, {1:.2f}) — Ky = {2:.4f}":
            "Centro ({0:.2f}, {1:.2f}) — Ky = {2:.4f}",
        "Centre ({0:.2f}, {1:.2f}) — {2} = {3:.3f}":
            "Centro ({0:.2f}, {1:.2f}) — {2} = {3:.3f}",
        # v0.1.502 -- the 0 to 6 button of Contour Options on a seismic run
        "0 to 6 is the range of a factor of safety, and this run reports a critical seismic coefficient or a Newmark displacement. Restore Defaults gives the scale of what it reports.":
            "De 0 a 6 es el rango de un factor de seguridad, y este cálculo informa de un coeficiente sísmico crítico o de un desplazamiento de Newmark. El botón de restaurar los valores por defecto da la escala de lo que informa.",
        "Centre ({0:.2f}, {1:.2f}) — FoS = {2:.3f}":
            "Centro ({0:.2f}, {1:.2f}) — FS = {2:.3f}",
        "Close Boundary": "Cerrar contorno",
        "Coordinate Table...": "Tabla de coordenadas...",
        "Define Tension Crack…": "Definir grieta de tracción…",
        "Distributed Load — {0:.1f} kN/m²":
            'Carga distribuida — {0:.1f} kN/m²',
        "Done": "Hecho",
        "Line Load — {0:.1f} kN/m": "Carga lineal — {0:.1f} kN/m",
        "Method: <b>{0}</b>   Valid: {1}   {2}: <b>{3:.3f}</b>":
            "Método: <b>{0}</b>   Válidas: {1}   {2}: <b>{3:.3f}</b>",
        "Method: {0}. No valid surfaces found ({1} invalid).":
            "Método: {0}. Ninguna superficie válida ({1} no válidas).",
        "Modify…": "Modificar…",
        "OGR Slip2D — embedded Python terminal\nPython {0}\nAvailable: "
        "project, canvas, mainwindow, ogr_*, np\nType 'help_ogr()' for "
        "tips.\n":
            "OGR Slip2D — terminal de Python integrada\nPython {0}\n"
            "Disponibles: project, canvas, mainwindow, ogr_*, np\nEscribe "
            "'help_ogr()' para ver consejos.\n",
        "Pick a material below, then click on a region of the canvas\nto "
        "paint it.  Close this panel to exit.":
            "Elige un material abajo y haz clic en una región del lienzo\n"
            "para pintarla.  Cierra este panel para salir.",
        "Support — {0}": "Soporte — {0}",
        "Undo last vertex": "Deshacer el último vértice",
        "Vertex ({0:.3f}, {1:.3f})": "Vértice ({0:.3f}, {1:.3f})",
        "Vertex {0}/{1} — ({2:.3f}, {3:.3f})":
            "Vértice {0}/{1} — ({2:.3f}, {3:.3f})",
        "While drawing a boundary, type X,Y and press Enter to add\nthat "
        "exact vertex to the in-progress polyline.":
            "Mientras dibujas un contorno, escribe X,Y y pulsa Intro para "
            "añadir\nese vértice exacto a la polilínea en curso.",
        "at ({0:.3f}, {1:.3f})": "en ({0:.3f}, {1:.3f})",
        "from ({0:.3f}, {1:.3f}) to ({2:.3f}, {3:.3f})":
            "de ({0:.3f}, {1:.3f}) a ({2:.3f}, {3:.3f})",
        "pore pressure: {0}": "presión intersticial: {0}",
        "region {0}": "región {0}",
        "region {0}\nno material assigned":
            "región {0}\nsin material asignado",
        "strength: {0}": "resistencia: {0}",
        "vertices: {0}": "vértices: {0}",
        # v0.1.320 (D300, families c and d) — the groundwater and search dialogs, the rest
        # of the dialogs, and what the main window's own tests did not see
        # The search methods of Surface Options, as the titles of their
        # option pages already named them; «rejilla» is the grid of centres
        # and «malla» the finite-element mesh (D240, decision of the owner).
        "Grid Search": "Búsqueda por rejilla",
        "Slope Search": "Búsqueda de talud",
        "Auto Refine Search": "Búsqueda de refinado automático",
        "Block Search": "Búsqueda por bloques",
        "Path Search": "Búsqueda por caminos",
        "Simulated Annealing": "Recocido simulado",
        "\n            <table>\n            <tr><td><b>Version:</b></td><td>{0}</td></tr>\n            <tr><td><b>Core:</b></td><td>ogr-core {9}</td></tr>\n            <tr><td><b>Build:</b></td><td>{1}</td></tr>\n            <tr><td><b>License:</b></td><td>{2}</td></tr>\n            <tr><td><b>Developer:</b></td><td>{3}</td></tr>\n            <tr><td><b>Website:</b></td><td><a href='{4}'>{5}</a></td></tr>\n            </table>\n            <hr>\n            <p><b>{6}</b> is an open-source 2D slope-stability\n            analysis tool based on the Limit Equilibrium Method (LEM).\n            It is part of the <b>{7}</b>, a modular family of\n            geotechnical analysis programs developed as part of a PhD\n            research project.</p>\n            <p>{8}, released under the <b>GNU Affero General\n            Public License v3.0 or later</b>.</p>\n            <p>You may use this software freely, including for commercial\n            engineering work. If you modify it and let others use your\n            version remotely over a network, you must offer them its\n            source. There is no warranty of any kind: results must be\n            checked against independent calculations before being relied\n            on.</p>\n            ":
            "\n            <table>\n            <tr><td><b>Versión:</b></td><td>{0}</td></tr>\n            <tr><td><b>Núcleo:</b></td><td>ogr-core {9}</td></tr>\n            <tr><td><b>Compilación:</b></td><td>{1}</td></tr>\n            <tr><td><b>Licencia:</b></td><td>{2}</td></tr>\n            <tr><td><b>Desarrollo:</b></td><td>{3}</td></tr>\n            <tr><td><b>Web:</b></td><td><a href='{4}'>{5}</a></td></tr>\n            </table>\n            <hr>\n            <p><b>{6}</b> es un programa de código abierto de análisis\n            bidimensional de estabilidad de taludes por equilibrio\n            límite. Forma parte de <b>{7}</b>, una familia modular de\n            programas de análisis geotécnico desarrollada en un proyecto\n            de investigación doctoral.</p>\n            <p>{8}, publicado bajo la <b>GNU Affero General\n            Public License v3.0 or later</b>.</p>\n            <p>Puedes usarlo libremente, también en trabajos de\n            ingeniería comerciales. Si lo modificas y dejas que otros\n            usen tu versión a través de una red, tienes que ofrecerles su\n            código fuente. No hay garantía de ningún tipo: los resultados\n            deben contrastarse con cálculos independientes antes de\n            confiar en ellos.</p>\n            ",
        '(no materials defined)':
            '(no hay materiales definidos)',
        '(no piezometric line in model)':
            '(no hay ninguna línea piezométrica en el modelo)',
        '(no support types — open Define Support first)':
            '(no hay tipos de soporte — abre antes Definir soporte)',
        '<b>Define the slip-circle centre grid.</b><br>Each cell of the grid is a candidate circle centre. For each centre, the radius is swept from a minimum to the maximum geometric extent in steps defined by the Radius Increment (Surface Options).':
            '<b>Define la rejilla de centros de los círculos de rotura.</b><br>Cada nodo de la rejilla es un centro candidato. En cada centro, el radio se barre desde un mínimo hasta la máxima extensión geométrica, en pasos del incremento de radio (Opciones de superficie).',
        '<b>Failure surface generation & optimization.</b><br>Configure the algorithm used to enumerate slip surfaces and the global filters that prune candidate results.':
            '<b>Generación y optimización de superficies de rotura.</b><br>Configura el algoritmo que enumera las superficies de rotura y los filtros globales que descartan candidatas.',
        '<b>Tension Crack hydraulic properties.</b><br>Defines the water level inside the tension crack zone, used to compute the hydrostatic force on slip surfaces.<br><i>γ_w = {0:.2f} kN/m³ (from Project Settings)</i>':
            '<b>Propiedades hidráulicas de la grieta de tracción.</b><br>Define el nivel de agua dentro de la zona de la grieta de tracción, con el que se calcula el empuje hidrostático sobre las superficies de rotura.<br><i>γ_w = {0:.2f} kN/m³ (de Ajustes de proyecto)</i>',
        '<b>{0}</b><br>Magnitude in {1}. Always positive — direction is set by Orientation.':
            '<b>{0}</b><br>Magnitud en {1}. Siempre positiva: el sentido lo da la orientación.',
        # v0.1.640 (D566)
        'A number is drawn where it fits: zoom in to see them all.':
            'Un número se dibuja donde cabe: acércate con el zoom para verlos todos.',
        "In the dark theme the default colour is drawn light, to be seen. Another colour is drawn as chosen.":
            "En el tema oscuro, el color por defecto se dibuja claro para que se vea. Otro color se dibuja tal como se elige.",
        'The numbers of the mesh do not fit at this zoom: zoom in and they appear.':
            'Los números de la malla no caben a este zoom: acércate y aparecerán.',
        'While a boundary is being drawn: the coordinates of its last point, beside it.':
            'Mientras se dibuja un contorno: las coordenadas de su último punto, junto a él.',
        'Those of the finite-element groundwater analysis: a mark at each node, by its type, and an arrow on each segment of infiltration.':
            'Las del análisis de flujo por elementos finitos: una marca en cada nodo, según su tipo, y una flecha en cada tramo de infiltración.',
        '<i>Vertices whose deviation from the simplified line is below ε will be removed (Ramer-Douglas-Peucker).</i>':
            '<i>Se eliminarán los vértices cuya desviación respecto a la línea simplificada sea menor que ε (Ramer-Douglas-Peucker).</i>',
        'Advanced groundwater options are mutually exclusive: enabling this disables Excess Pore Pressure and Rapid Drawdown.':
            'Las opciones avanzadas de agua subterránea son excluyentes: activar esta desactiva el exceso de presión intersticial y el desembalse rápido.',
        'Angle from horizontal':
            'Ángulo respecto a la horizontal',
        'Calculate SF':
            'Calcular FS',
        'Click this, then click two opposite corners of the desired grid rectangle directly on the canvas.':
            'Pulsa aquí y después haz clic en el lienzo en dos esquinas opuestas del rectángulo de la rejilla.',
        'Default Hu coefficient (0..1) — multiplies the vertical distance to a Water Surface to obtain the pressure head.':
            'Coeficiente Hu por defecto (0..1): multiplica la distancia vertical a una superficie de agua para obtener la altura de presión.',
        'Define Materials…':
            'Definir materiales…',
        'Edit Coordinates — {0}':
            'Editar coordenadas — {0}',
        # v0.1.441 (D418) — it said "Only affects Bishop": the elevation
        # decides which surfaces are analysed with either method
        'Elevation of the horizontal force, on the slope face. A surface whose sliding mass does not reach the ground at this elevation is left out. With Bishop it also sets the moment arm; with Janbu, which uses force equilibrium, the force a surface needs does not depend on it.':
            'Cota de la fuerza horizontal, sobre la cara del talud. Una superficie cuya masa deslizante no llega al terreno a esta cota se deja fuera. Con Bishop fija además el brazo del momento; con Janbu, que usa el equilibrio de fuerzas, la fuerza que necesita una superficie no depende de ella.',
        'Horizontal seismic coefficient. Typical values:\n  0.05 — light shaking\n  0.10 — moderate (Eurocode 8 zone 2-3)\n  0.15-0.20 — strong (zone 4)\n  0.25+ — severe (Japan, California rural)':
            'Coeficiente sísmico horizontal. Valores típicos:\n  0,05 — sacudida leve\n  0,10 — moderada (Eurocódigo 8, zona 2-3)\n  0,15-0,20 — fuerte (zona 4)\n  0,25+ — severa (Japón, California rural)',
        'Hu = cos²(α), where α is the inclination of the water surface above the slice. For a horizontal water table α=0 and Hu=1.':
            'Hu = cos²(α), donde α es la inclinación de la superficie de agua sobre la dovela. Con un nivel freático horizontal, α=0 y Hu=1.',
        'Insert a tension crack automatically when the slip surface\nexhibits a concave segment (κ < 0) at the up-slope side.':
            'Inserta una grieta de tracción automáticamente cuando la superficie de rotura\ntiene un tramo cóncavo (κ < 0) en el lado de aguas arriba.',
        'Inverse Distance (IDW)':
            'Inverso de la distancia (IDW)',
        'Label':
            'Etiqueta',
        'Length: {0:.2f} m   Axis: {1:.1f}°':
            'Longitud: {0:.2f} m   Eje: {1:.1f}°',
        'Line segments':
            'Segmentos',
        'Main':
            'Principal',
        'Nodes':
            'Nodos',
        'Non-Circular':
            'No circular',
        'Number of radius increments swept at each grid centre.\nMore = more candidate circles per centre = slower but\nmore thorough.':
            'Número de incrementos de radio que se barren en cada centro de la rejilla.\nMás = más círculos candidatos por centro = más lento pero\nmás exhaustivo.',
        'Only the vertical component of the load contributes to\nexcess pore pressure on undrained materials with B-bar > 0.':
            'Solo la componente vertical de la carga contribuye\nal exceso de presión intersticial en los materiales sin drenaje con B-barra > 0.',
        'Pattern detected: <b>{0} supports</b> of type <b>{1}</b>':
            'Patrón detectado: <b>{0} soportes</b> del tipo <b>{1}</b>',
        'Perpendicular to boundary':
            'Perpendicular al contorno',
        'Stress':
            'Tensión',
        'The current Search Method does not use a\nslip-circle centre grid.\nSwitch to Surface Options → Grid Search to\nuse this action.':
            'El método de búsqueda actual no usa una\nrejilla de centros de círculos.\nCambia a Opciones de superficie → Búsqueda por rejilla para\nusar esta acción.',
        'Vertical (depth)':
            'Vertical (profundidad)',
        'Vertical seismic coefficient. Often taken as 1/2 or 2/3 of k_h, or zero. Positive downward.':
            'Coeficiente sísmico vertical. Suele tomarse como 1/2 o 2/3 de k_h, o cero. Positivo hacia abajo.',
        'Water':
            'Agua',
        'infiltration segments: {0}':
            'segmentos de infiltración: {0}',
        '{0}  ({1} nodes)':
            '{0}  ({1} nodos)',
        # v0.1.321 (D300, the labels) — the strength models, the description of each
        # parameter (the row label of Define Materials) and the USDA soil textures
        'Undrained (φ=0)':
            'Sin drenaje (φ=0)',
        'Infinite Strength':
            'Resistencia infinita',
        'No Strength (water)':
            'Sin resistencia (agua)',
        'Generalized Hoek-Brown':
            'Hoek-Brown generalizado',
        'Power Curve':
            'Curva potencial',
        'Vertical Stress Ratio':
            'Razón de tensión vertical',
        'Drained-Undrained':
            'Drenado-sin drenaje',
        'Anisotropic Linear':
            'Anisótropo lineal',
        'Shear/Normal Function':
            'Función tangencial/normal',
        'Step Function (σ′ₙ)':
            'Función escalonada (σ′ₙ)',
        'Discrete Function':
            'Función discreta',
        'C/Phi Function':
            'Función c/φ',
        'Anisotropic Strength Function':
            'Función de resistencia anisótropa',
        'Generalized Anisotropic':
            'Anisótropo generalizado',
        'Snowden Modified Anisotropic Linear':
            'Anisótropo lineal modificado de Snowden',
        'Undrained, c(depth below layer top)':
            'Sin drenaje, c(profundidad bajo el techo de la capa)',
        'Undrained, c(depth below datum)':
            'Sin drenaje, c(profundidad bajo la cota de referencia)',
        'Undrained, c(distance to slope)':
            'Sin drenaje, c(distancia al talud)',
        'Angular distance beyond which max strength applies':
            'Distancia angular a partir de la cual rige la resistencia máxima',
        'Bedding strength only up to this angle, on the clockwise side of the bedding (negative angles)':
            'Resistencia de la estratificación solo hasta este ángulo, del lado horario de la estratificación (ángulos negativos)',
        'Bedding strength only up to this angle, on the counter-clockwise side of the bedding':
            'Resistencia de la estratificación solo hasta este ángulo, del lado antihorario de la estratificación',
        'Cap on (φr + JRC·log₁₀(JCS/σ)) to avoid σ→0 blow-up':
            'Tope de (φr + JRC·log₁₀(JCS/σ)) para que no diverja cuando σ→0',
        'Cohesion across bedding (maximum-strength dir.)':
            'Cohesión transversal a la estratificación (dir. de resistencia máxima)',
        'Cohesion along bedding (minimum-strength dir.)':
            'Cohesión según la estratificación (dir. de resistencia mínima)',
        "Cohesion at σ'ₙ = ∞":
            "Cohesión con σ'ₙ = ∞",
        'Cohesion intercept c':
            'Ordenada en el origen c (cohesión)',
        'Cutoff: a maximum, or a minimum when the rate is negative (applied only when enabled)':
            'Límite: un máximo, o un mínimo si la tasa es negativa (solo si está activado)',
        'Datum elevation':
            'Cota de referencia',
        "Effective cohesion c'":
            "Cohesión efectiva c'",
        "Effective friction angle φ'":
            "Ángulo de rozamiento efectivo φ'",
        'Friction angle across bedding':
            'Ángulo de rozamiento transversal a la estratificación',
        'Friction angle along bedding':
            'Ángulo de rozamiento según la estratificación',
        "Friction angle at σ'ₙ = 0":
            "Ángulo de rozamiento con σ'ₙ = 0",
        'Half-width of the minimum-strength band':
            'Semiancho de la banda de resistencia mínima',
        'Hoek-Brown constant m':
            'Constante m de Hoek-Brown',
        'Hoek-Brown constant s':
            'Constante s de Hoek-Brown',
        'Intact UCS, σci':
            'Resistencia a compresión simple de la roca intacta, σci',
        'Joint roughness coefficient (0–20)':
            'Coeficiente de rugosidad de la junta (0–20)',
        'Joint wall compressive strength':
            'Resistencia a compresión de la pared de la junta',
        'Minimum shear strength':
            'Resistencia al corte mínima',
        'Minimum undrained strength floor':
            'Suelo de la resistencia sin drenaje',
        'Normal stress above which the undrained cap applies':
            'Tensión normal a partir de la cual rige el tope sin drenaje',
        'Normal-stress offset d':
            'Desplazamiento d de la tensión normal',
        "Normally-consolidated strength ratio su/σ'v":
            "Razón de resistencia normalmente consolidada su/σ'v",
        'Orientation of bedding/anisotropy from horizontal':
            'Orientación de la estratificación o anisotropía respecto a la horizontal',
        'Orientation of the bedding (the 1-direction), counter-clockwise from horizontal':
            'Orientación de la estratificación (la dirección 1), en sentido antihorario desde la horizontal',
        'Over-consolidation ratio':
            'Razón de sobreconsolidación',
        'Power-curve coefficient a':
            'Coeficiente a de la curva potencial',
        'Power-curve exponent b':
            'Exponente b de la curva potencial',
        'Rate of change of cohesion with (y_datum − y)':
            'Variación de la cohesión con (y_ref − y)',
        'Rate of change of cohesion with depth below the layer top':
            'Variación de la cohesión con la profundidad bajo el techo de la capa',
        'Rate of change of cohesion with distance from the slope':
            'Variación de la cohesión con la distancia al talud',
        'Residual friction angle φr':
            'Ángulo de rozamiento residual φr',
        'Rock mass strength only beyond this angle, on the clockwise side of the bedding':
            'Resistencia del macizo rocoso solo más allá de este ángulo, del lado horario de la estratificación',
        'Rock mass strength only beyond this angle, on the counter-clockwise side of the bedding':
            'Resistencia del macizo rocoso solo más allá de este ángulo, del lado antihorario de la estratificación',
        'Rock-mass constant mb':
            'Constante mb del macizo rocoso',
        'Rock-mass constant s':
            'Constante s del macizo rocoso',
        'Rock-mass exponent a':
            'Exponente a del macizo rocoso',
        'SHANSEP exponent':
            'Exponente de SHANSEP',
        "Strength added to σ'v·S·OCR^m (the published formula's 'minimum undrained strength')":
            "Resistencia que se suma a σ'v·S·OCR^m (la «resistencia sin drenaje mínima» de la fórmula publicada)",
        "Strength ratio K = τ/σ'v":
            "Razón de resistencia K = τ/σ'v",
        'Undrained cohesion at the datum':
            'Cohesión sin drenaje en la cota de referencia',
        'Undrained cohesion at the layer top':
            'Cohesión sin drenaje en el techo de la capa',
        'Undrained cohesion at the slope surface':
            'Cohesión sin drenaje en la superficie del talud',
        'Undrained shear strength cu':
            'Resistencia al corte sin drenaje cu',
        'Waviness angle W (joint roughness)':
            'Ángulo de ondulación W (rugosidad de la junta)',
        'Loamy sand':
            'Arena franca',
        'Sandy loam':
            'Franco arenoso',
        'Silt loam':
            'Franco limoso',
        'Sandy clay loam':
            'Franco arcillo-arenoso',
        'Clay loam':
            'Franco arcilloso',
        'Silty clay loam':
            'Franco arcillo-limoso',
        'Sandy clay':
            'Arcilla arenosa',
        'Silty clay':
            'Arcilla limosa',
        # v0.1.321 (D300, the tables) — ogr_gui.labels, the label tables of the interface,
        # the Hoek-Brown calculator and the texts the AST census could not see
        'Bishop Simplified':
            'Bishop simplificado',
        # v0.1.464 (D357)
        'Sarma (non-vertical)':
            'Sarma (dovelas no verticales)',
        'Janbu Simplified':
            'Janbu simplificado',
        'Janbu Corrected':
            'Janbu corregido',
        # OGR-Core 0.2.32 (D501)
        'Janbu Generalized':
            'Janbu generalizado',
        # v0.1.584 (D544, D500, D501): la pagina de metodos y los soportes
        'Corps of Engineers #1: user-defined interslice angle':
            'Corps of Engineers #1: ángulo entre dovelas del usuario',
        'Corps of Engineers #1 inclines the interslice forces at the chord '
        'from the entry to the exit of each surface. With this on, at the '
        'angle below for every surface instead: the average embankment slope '
        'of USACE EM 1110-2-1902 (19.4 degrees in its Appendix G example). '
        'Positive, mirrored with the direction of failure.':
            'Corps of Engineers #1 inclina las fuerzas entre dovelas según la '
            'cuerda que une la entrada y la salida de cada superficie. '
            'Activado, según el ángulo de abajo para todas las superficies: '
            'la pendiente media del terraplén de USACE EM 1110-2-1902 (19.4 '
            'grados en el ejemplo de su apéndice G). Positivo; se refleja con '
            'el sentido de la rotura.',
        'Turnbull-Hvorslev (u·l·cos²α)':
            'Turnbull y Hvorslev (u·l·cos²α)',
        'Water thrusts on the slice sides':
            'Empujes del agua en las caras de la dovela',
        'How Ordinary / Fellenius takes the pore water. Turnbull-Hvorslev: '
        'N′ = W cos α − u·l·cos²α, no force on the sides of the slice (the '
        'default). Water thrusts on the sides: N′ = W cos α − u·l + (U_L − '
        'U_R) sin α, the equilibrium normal to the base with every water '
        'force on the slice and only the effective interslice forces '
        'neglected. The two coincide under a horizontal water table.':
            'Cómo toma el agua intersticial el método ordinario / Fellenius. '
            'Turnbull-Hvorslev: N′ = W cos α − u·l·cos²α, sin fuerzas en las '
            'caras de la dovela (por defecto). Empujes del agua en las caras: '
            'N′ = W cos α − u·l + (U_L − U_R) sen α, el equilibrio normal a '
            'la base con todas las fuerzas del agua sobre la dovela y solo '
            'las fuerzas efectivas entre dovelas despreciadas. Las dos '
            'coinciden con un nivel freático horizontal.',
        'Ordinary / Fellenius pore water:':
            'Agua intersticial en Ordinario / Fellenius:',
        "Height of the line of thrust of Janbu's generalized procedure above "
        "the base of each slice side, as a fraction of the side's height. "
        "1/3 is the value of the sources.":
            'Altura de la línea de empujes del procedimiento generalizado de '
            'Janbu sobre la base de cada cara de dovela, como fracción de la '
            'altura de la cara. 1/3 es el valor de las fuentes.',
        'Janbu Generalized line of thrust:':
            'Línea de empujes de Janbu generalizado:',
        # v0.1.586 (D501)
        'Janbu Generalized: the iterations of its line of thrust, at least '
        '50; each one solves the force balance as Lowe-Karafiath does.':
            'Janbu generalizado: las iteraciones de su línea de empujes, al '
            'menos 50; cada una resuelve el equilibrio de fuerzas como lo '
            'hace Lowe-Karafiath.',
        'Janbu Generalized: no. Each pass of its line of thrust solves the '
        'force balance as Lowe-Karafiath does.':
            'Janbu generalizado: no. Cada pasada de su línea de empujes '
            'resuelve el equilibrio de fuerzas como lo hace Lowe-Karafiath.',
        # v0.1.586 (D501): Janbu generalizado que no converge
        '{method}: the interslice shear of the line of thrust did not '
        'settle; the factor of safety still changed by {change:.3g} after '
        '{iterations} iterations':
            '{method}: la fuerza tangencial entre dovelas de la línea de '
            'empujes no se estabilizó; el factor de seguridad aún cambiaba '
            '{change:.3g} tras {iterations} iteraciones',
        # v0.1.584 (D543): la malla de presiones con el nivel freatico
        'Water table as data of zero pressure':
            'Nivel freático como dato de presión nula',
        "Points of pressure 0 along the water table join the grid's own "
        "points in the interpolation, so the pressure falls to 0 at the "
        "water table instead of being cut there. Read with a grid of pore "
        "pressure or pressure head.":
            'Puntos de presión 0 a lo largo del nivel freático se suman a los '
            'de la rejilla en la interpolación, de modo que la presión baja '
            'a 0 en el nivel freático en vez de cortarse allí. Se lee con una '
            'rejilla de presión intersticial o de altura de presión.',
        'Read only with a grid of pore pressure or pressure head: on a total '
        'head the water table is not a place of known value.':
            'Solo se lee con una rejilla de presión intersticial o de altura '
            'de presión: en una de altura total el nivel freático no es un '
            'lugar de valor conocido.',
        'Apply the force at the head':
            'Aplicar la fuerza en la cabeza',
        'End-anchored supports only. The free length of a pretensioned '
        'anchor passes no force to the soil; its plate does. On, the force '
        'acts on the slice under the head, and not on the slice where the '
        'slip surface crosses the support; its magnitude, direction and line '
        'of action do not change.':
            'Solo soportes anclados en el extremo. La longitud libre de un '
            'anclaje pretensado no transmite fuerza al terreno; su placa sí. '
            'Activado, la fuerza actúa sobre la dovela que está bajo la '
            'cabeza, y no sobre aquella en la que la superficie de rotura '
            'corta el soporte; su magnitud, su dirección y su línea de acción '
            'no cambian.',
        'Ordinary / Fellenius':
            'Ordinario / Fellenius',
        'Ru Coefficient':
            'Coeficiente Ru',
        'Finite Element Seepage':
            'Filtración por elementos finitos',
        'Water Pressure Grid: Total Head':
            'Rejilla de presiones de agua: altura total',
        'Water Pressure Grid: Pressure Head':
            'Rejilla de presiones de agua: altura de presión',
        'Water Pressure Grid: Pore Pressure':
            'Rejilla de presiones de agua: presión intersticial',
        'Finite Element: Steady State':
            'Elementos finitos: régimen permanente',
        'Finite Element: Transient':
            'Elementos finitos: transitorio',
        'Normal to Boundary':
            'Normal al contorno',
        'Vertical (default downward)':
            'Vertical (hacia abajo por defecto)',
        'Horizontal (against failure dir.)':
            'Horizontal (contra la dir. de rotura)',
        'Angle from Horizontal':
            'Ángulo desde la horizontal',
        'Angle to Boundary':
            'Ángulo respecto al contorno',
        'mo':
            'mes',
        'yr':
            'año',
        'm/day':
            'm/día',
        'm/year':
            'm/año',
        'mm/hour':
            'mm/h',
        'air entry value':
            'valor de entrada de aire',
        'angle deg':
            'ángulo',
        'bedding angle':
            'ángulo de la estratificación',
        'cohesion':
            'cohesión',
        'cohesion change':
            'variación de la cohesión',
        'cohesion datum':
            'cohesión en la cota de referencia',
        'cohesion top':
            'cohesión en el techo',
        'constant u':
            'u constante',
        'cutoff':
            'límite',
        'datum':
            'cota de referencia',
        'friction angle':
            'ángulo de rozamiento',
        'k1 angle deg':
            'ángulo de K1',
        'length':
            'longitud',
        'magnitude':
            'magnitud',
        'magnitude 1':
            'magnitud 1',
        'magnitude 2':
            'magnitud 2',
        'max total friction':
            'rozamiento total máximo',
        'min strength':
            'resistencia mínima',
        'sat unit weight':
            'peso específico saturado',
        'sigma threshold':
            'σ umbral',
        'specific storage':
            'almacenamiento específico',
        'unit weight':
            'peso específico',
        'waviness':
            'ondulación',
        'wc res':
            'contenido de agua residual',
        'wc sat':
            'contenido de agua saturado',
        'hydraulic {0}':
            '{0} (hidráulico)',
        'seismic {0}':
            'coeficiente sísmico {0}',
        'Water table — vertical offset':
            'Nivel freático — desplazamiento vertical',
        'EXTERNAL':
            'EXTERNO',
        'WATER TABLE':
            'NIVEL FREÁTICO',
        'PIEZOMETRIC':
            'PIEZOMÉTRICA',
        'DRAWDOWN':
            'DESEMBALSE',
        'TENSION CRACK':
            'GRIETA DE TRACCIÓN',
        'BLOCK SEARCH OBJECT':
            'OBJETO DE BÚSQUEDA POR BLOQUES',
        'WEAK LAYER':
            'CAPA DÉBIL',
        'ANISOTROPIC SURFACE':
            'SUPERFICIE ANISÓTROPA',
        'boundary':
            'contorno',
        'Insert Vertex (after)':
            'Insertar vértice (después)',
        'Edit Coordinates…':
            'Editar coordenadas…',
        'Convert Boundary…':
            'Convertir contorno…',
        'Expand / Shrink…':
            'Expandir / contraer…',
        'Change Slope Angle…':
            'Cambiar ángulo del talud…',
        'Properties…':
            'Propiedades…',
        'Stretch':
            'Estirar',
        'Modify Pattern…':
            'Modificar patrón…',
        'Ortho':
            'Orto',
        'Zero Pressure':
            'Presión nula',
        'Nodal Flow Rate':
            'Caudal nodal',
        'Infiltration':
            'Infiltración',
        'Unknown (P=0 or Q=0)':
            'Desconocida (P=0 o Q=0)',
        'Left edge':
            'Borde izquierdo',
        'Right edge':
            'Borde derecho',
        'Bottom edge':
            'Borde inferior',
        'Ground surface':
            'Superficie del terreno',
        'Dry — no water':
            'Seca — sin agua',
        'Filled — 100% saturated':
            'Llena — saturada al 100 %',
        'Percent Filled':
            'Porcentaje de llenado',
        'Filled below Elevation (absolute Y)':
            'Llena por debajo de una cota (Y absoluta)',
        'Filled to Depth (relative to crack top)':
            'Llena hasta una profundidad (desde el techo de la grieta)',
        # OGR-Core 0.2.31 (D546)
        'Filled to Height (above crack boundary)':
            'Llena hasta una altura (desde el contorno de la grieta)',
        'The particles are circles, which are always convex. With this '
        "box, and 'Use checks for depth, elevation, concave surface' "
        'ticked in the optimisation settings, the optimisation of the '
        "swarm's surfaces may not create a concave vertex, even with a "
        'Maximum Concave Angle ticked.':
            'Las partículas son círculos, que siempre son convexos. Con esta '
            'casilla, y con «Usar las comprobaciones de profundidad, cota y '
            'superficie cóncava» marcada en los ajustes de la optimización, '
            'la optimización de las superficies del enjambre no puede crear '
            'un vértice cóncavo, aunque esté marcado un ángulo cóncavo '
            'máximo.',
        'Height above crack boundary:':
            'Altura sobre el contorno de la grieta:',
        'Height of the water above the Tension Crack boundary, measured '
        'at the wall of each slip surface.':
            'Altura del agua sobre el contorno de la grieta de tracción, '
            'medida en la pared de cada superficie de rotura.',
        'Use Water Table':
            'Usar el nivel freático',
        'Use Piezometric Line':
            'Usar la línea piezométrica',
        'Total Head H':
            'Altura total H',
        'Pressure Head P':
            'Altura de presión P',
        'Pore Pressure u':
            'Presión intersticial u',
        'Exponential':
            'Exponencial',
        'Metric, stress as kPa':
            'Métrico, tensiones en kPa',
        'Metric, stress as MPa':
            'Métrico, tensiones en MPa',
        'Metric, stress as tonnes/m²':
            'Métrico, tensiones en toneladas/m²',
        'Imperial, stress as tons/ft²':
            'Imperial, tensiones en tons/ft²',
        'Imperial, stress as ksf':
            'Imperial, tensiones en ksf',
        'Imperial, stress as psf':
            'Imperial, tensiones en psf',
        'm, tonnes, tonnes/m, tonnes/m², tonnes/m³':
            'm, toneladas, toneladas/m, toneladas/m², toneladas/m³',
        'ft, short tons (2000 lbs), tons/ft, tons/ft², tons/ft³':
            'ft, toneladas cortas (2000 lb), tons/ft, tons/ft², tons/ft³',
        'Methods':
            'Métodos',
        'Seismic':
            'Sismo',
        'Project Summary':
            'Resumen del proyecto',
        'Intact or massive, very good surfaces':
            'Intacta o masiva, superficies muy buenas',
        'Blocky, well interlocked, good surfaces':
            'En bloques, bien trabada, superficies buenas',
        'Very blocky, interlocked, fair surfaces':
            'Muy fracturada en bloques, trabada, superficies regulares',
        'Blocky / disturbed / seamy, fair to poor surfaces':
            'En bloques / alterada / con juntas, superficies regulares a malas',
        'Disintegrated, poor surfaces':
            'Desintegrada, superficies malas',
        'Laminated / sheared, very poor surfaces':
            'Laminada / cizallada, superficies muy malas',
        'Excellent quality controlled blasting or TBM: no disturbance':
            'Voladura controlada de excelente calidad o tuneladora: sin alteración',
        'Mechanical or hand excavation, no blasting':
            'Excavación mecánica o manual, sin voladura',
        'Mechanical excavation with squeezing problems and no invert':
            'Excavación mecánica con problemas de fluencia y sin contrabóveda',
        'Good blasting, small-scale slope':
            'Buena voladura, talud de pequeña escala',
        'Mechanical excavation in a slope':
            'Excavación mecánica en un talud',
        'Poor blasting, small-scale slope':
            'Voladura deficiente, talud de pequeña escala',
        'Production blasting, large slope, controlled':
            'Voladura de producción, talud grande, controlada',
        'Production blasting, large slope, uncontrolled':
            'Voladura de producción, talud grande, sin control',
        'Granite':
            'Granito',
        'Granodiorite':
            'Granodiorita',
        'Diorite':
            'Diorita',
        'Gabbro':
            'Gabro',
        'Dolerite':
            'Dolerita',
        'Basalt':
            'Basalto',
        'Rhyolite':
            'Riolita',
        'Andesite':
            'Andesita',
        'Gneiss':
            'Gneis',
        'Amphibolite':
            'Anfibolita',
        'Quartzite':
            'Cuarcita',
        'Marble':
            'Mármol',
        'Migmatite':
            'Migmatita',
        'Schist':
            'Esquisto',
        'Phyllite':
            'Filita',
        'Slate':
            'Pizarra',
        'Sandstone':
            'Arenisca',
        'Conglomerate':
            'Conglomerado',
        'Breccia':
            'Brecha',
        'Siltstone':
            'Limolita',
        'Claystone':
            'Arcillita',
        'Shale':
            'Lutita',
        'Greywacke':
            'Grauvaca',
        'Limestone (crystalline)':
            'Caliza (cristalina)',
        'Limestone (micritic)':
            'Caliza (micrítica)',
        'Dolomite':
            'Dolomía',
        'Gypsum':
            'Yeso',
        'Anhydrite':
            'Anhidrita',
        'Chalk':
            'Creta',
        'Marl':
            'Marga',
        '  (closure %.1f%%: moment-only method)':
            '  (cierre %.1f%%: método solo de momentos)',
        '(None — unassign)':
            '(Ninguno — quitar la asignación)',
        '(unnamed material)':
            '(material sin nombre)',
        '<b>Distributed Load</b><br>Magnitude: {0} kN/m²<br>Orientation: {1}<br>Distribution: {2}':
            '<b>Carga distribuida</b><br>Magnitud: {0} kN/m²<br>Orientación: {1}<br>Distribución: {2}',
        '<b>Line Load</b><br>Magnitude: {0} kN/m<br>Orientation: {1}':
            '<b>Carga lineal</b><br>Magnitud: {0} kN/m<br>Orientación: {1}',
        'Cumulative probability':
            'Probabilidad acumulada',
        'Cumulative — FoS CDF':
            'Acumulada — función de distribución del FS',
        'Define Tension Crack hydraulic properties\n(add a Tension Crack boundary first via Boundaries → Add Tension Crack)':
            'Definir propiedades hidráulicas de la grieta de tracción\n(añade antes un contorno de grieta de tracción en Contornos → Añadir grieta de tracción)',
        'Distributed Load':
            'Carga distribuida',
        'Effect on FoS (Δ per standard deviation)':
            'Efecto en el FS (Δ por desviación típica)',
        'Factor of Safety':
            'Factor de seguridad',
        'FoS = 1.0':
            'FS = 1.0',
        'Histogram — Factor of Safety distribution':
            'Histograma — distribución del factor de seguridad',
        'Line Load':
            'Carga lineal',
        'Line of thrust — %s':
            'Línea de empuje — %s',
        'Normalised distance along slope (toe → crest)':
            'Distancia normalizada a lo largo del talud (pie → coronación)',
        'Number of surfaces':
            'Número de superficies',
        'Only one Tension Crack boundary is allowed.\nDelete the existing one to add a new one.':
            'Solo se admite un contorno de grieta de tracción.\nElimina el que hay para añadir otro.',
        'Radius (m)':
            'Radio (m)',
        'Sensitivity — FoS vs input parameters':
            'Sensibilidad — FS frente a los parámetros de entrada',
        'Sensitivity — Tornado':
            'Sensibilidad — tornado',
        'Slip surface — FoS = %.3f':
            'Superficie de rotura — FS = %.3f',
        'Slip surface — no factor of safety':
            'Superficie de rotura — sin factor de seguridad',
        'closed':
            'cerrado',
        'closed polygon':
            'polígono cerrado',
        'distribution: {0}':
            'distribución: {0}',
        'open polyline':
            'polilínea abierta',
        'orientation: {0}':
            'orientación: {0}',
        'u-model: {0}':
            'modelo de u: {0}',
        'x along surface (m)':
            'x a lo largo de la superficie (m)',
        'τ avail. (kPa)':
            'τ disp. (kPa)',
        # v0.1.322 (D300, the supports) — names, descriptions, the parameters (row label,
        # key and description), the tabs, and the application and orientation of the force
        'End Anchored':
            'Anclado en el extremo',
        'Grouted Tieback':
            'Anclaje inyectado',
        'Grouted Tieback with Friction':
            'Anclaje inyectado con rozamiento',
        'Soil Nail':
            'Bulón de suelo',
        'Pile / Micropile':
            'Pilote / micropilote',
        'Geosynthetic':
            'Geosintético',
        'Mechanically end-anchored rock bolt or deadman anchor. The force is constant along the bolt — equal to the anchor capacity divided by out-of-plane spacing.':
            'Bulón anclado mecánicamente en el extremo o anclaje de muerto. La fuerza es constante a lo largo del bulón: la capacidad del anclaje dividida por la separación fuera del plano.',
        'Tensioned tieback with grouted bond zone. Computes 3 failure modes: pullout (bond), tensile (tendon), stripping (plate).':
            'Anclaje tesado con bulbo inyectado. Calcula 3 modos de rotura: arrancamiento (bulbo), tracción (tendón) y descabezamiento (placa).',
        'Grouted tieback whose pullout strength is governed by a Mohr-Coulomb law (adhesion + σ·tanφ) on the grout/soil interface. Bond surface area is computed from the grout diameter.':
            'Anclaje inyectado cuya resistencia al arrancamiento sigue una ley de Mohr-Coulomb (adherencia + σ·tanφ) en el contacto lechada-suelo. La superficie del bulbo se calcula con el diámetro de la lechada.',
        'Fully-bonded soil nail (no free length). Computes 3 failure modes along the full length: tensile, pullout, stripping.':
            'Bulón de suelo adherido en toda su longitud (sin longitud libre). Calcula 3 modos de rotura en toda la longitud: tracción, arrancamiento y descabezamiento.',
        'Geotextile or geogrid sheet reinforcement. Computes tensile and pullout (interface) failure modes. Pullout acts on BOTH surfaces of the sheet.':
            'Refuerzo de lámina de geotextil o geomalla. Calcula los modos de rotura por tracción y por arrancamiento (contacto). El arrancamiento actúa en LAS DOS caras de la lámina.',
        'Tensile / Plate':
            'Tracción / placa',
        'Anchor':
            'Anclaje',
        'Capacities':
            'Capacidades',
        'Pullout & Stripping':
            'Arrancamiento y descabezamiento',
        'Pullout (Friction)':
            'Arrancamiento (rozamiento)',
        'F* vs Depth':
            'F* frente a la profundidad',
        'Active':
            'Activa',
        'Passive':
            'Pasiva',
        'Tangent to slip surface':
            'Tangente a la superficie de rotura',
        'Parallel to support':
            'Paralela al soporte',
        'Bisector (tangent + parallel)':
            'Bisectriz (tangente + paralela)',
        'Perpendicular to pile':
            'Perpendicular al pilote',
        'User-defined angle':
            'Ángulo definido por el usuario',
        'application: {0}':
            'aplicación: {0}',
        'support':
            'soporte',
        'Adhesion at the grout/soil interface. Linear model: the strength at zero normal stress. Hyperbolic model: the LIMITING strength at high normal stress.':
            'Adherencia en el contacto lechada-suelo. Modelo lineal: la resistencia con tensión normal nula. Modelo hiperbólico: la resistencia LÍMITE con tensión normal alta.',
        'Average diameter of the helical plates. Should be comfortably larger than the shaft.':
            'Diámetro medio de las placas helicoidales. Debe ser holgadamente mayor que el fuste.',
        'Capacity of the head plate. If 0, stripping force can still be developed from the bond but only on the head side.':
            'Capacidad de la placa de cabeza. Si es 0, la fuerza de descabezamiento aún puede desarrollarse por el bulbo, pero solo del lado de la cabeza.',
        'Capacity of the plate/wedge assembly at the head. If ≥ tensile_capacity, stripping cannot occur.':
            'Capacidad del conjunto de placa y cuña de la cabeza. Si es ≥ tensile_capacity, no puede haber descabezamiento.',
        "Ci: τ_int = Ci · τ_soil, the fraction of the surrounding soil's own strength the interface develops":
            'Ci: τ_int = Ci · τ_soil, la fracción de la resistencia del propio terreno circundante que desarrolla el contacto',
        'Depth below the reference elevation at which F* takes its second value (function mode)':
            'Profundidad bajo la cota de referencia a la que F* toma su segundo valor (modo función)',
        'Diameter of a round shaft, or side of a square one':
            'Diámetro de un fuste redondo, o lado de uno cuadrado',
        'Distance between two plates, assumed equal for all. Design guides recommend 5 to 12 times the average helix diameter. Read only when there are two plates or more.':
            'Distancia entre dos placas, supuesta igual para todas. Las guías de diseño recomiendan de 5 a 12 veces el diámetro medio de las hélices. Solo se lee cuando hay dos placas o más.',
        'Elevation at which F* takes its entered value (function mode)':
            'Cota a la que F* toma el valor introducido (modo función)',
        'F* at the reference depth (function mode)':
            'F* en la profundidad de referencia (modo función)',
        'F* constant, or a function of depth: constant | function':
            'F* constante, o función de la profundidad: constant | function',
        "F*: τ_int = F* · σ'_v. Multiply the scale-effect factor α into it. In function mode, the value at the reference elevation.":
            "F*: τ_int = F* · σ'_v. Multiplícalo por el factor de efecto de escala α. En modo función, el valor en la cota de referencia.",
        'Force the connection at the slope face can carry. It is the force at the head of the diagram; set it to the tensile capacity to make stripping impossible.':
            'Fuerza que resiste la conexión en el paramento del talud. Es la fuerza en la cabeza del diagrama; igualada a la capacidad a tracción, el descabezamiento no es posible.',
        'Friction angle at the grout/soil interface. Hyperbolic model: the tangent angle at zero normal stress.':
            'Ángulo de rozamiento en el contacto lechada-suelo. Modelo hiperbólico: el ángulo de la tangente con tensión normal nula.',
        'How the pile is loaded: shear | ito_matsui. Shear applies a constant force you provide; Ito & Matsui derives it from the soil flowing between the piles of the row.':
            'Cómo se carga el pilote: shear | ito_matsui. Cortante aplica una fuerza constante que das tú; Ito & Matsui la deduce del terreno que fluye entre los pilotes de la fila.',
        'Interface adhesion (Mohr-Coulomb mode). Linear: strength at zero normal stress. Hyperbolic: the LIMITING strength at high normal stress.':
            'Adherencia del contacto (modo Mohr-Coulomb). Lineal: resistencia con tensión normal nula. Hiperbólico: la resistencia LÍMITE con tensión normal alta.',
        'Interface envelope in Mohr-Coulomb mode: linear | hyperbolic. The two give DIFFERENT meanings to adhesion and friction angle.':
            'Envolvente del contacto en modo Mohr-Coulomb: linear | hyperbolic. Las dos dan significados DISTINTOS a la adherencia y al ángulo de rozamiento.',
        'Interface envelope: linear (Mohr-Coulomb) | hyperbolic. The two give DIFFERENT meanings to adhesion and friction angle — see the help for each.':
            'Envolvente del contacto: linear (Mohr-Coulomb) | hyperbolic. Las dos dan significados DISTINTOS a la adherencia y al ángulo de rozamiento: mira la ayuda de cada uno.',
        'Interface friction angle (Mohr-Coulomb mode). Hyperbolic: the tangent angle at zero normal stress.':
            'Ángulo de rozamiento del contacto (modo Mohr-Coulomb). Hiperbólico: el ángulo de la tangente con tensión normal nula.',
        'Lateral shear strength of the pile cross-section':
            'Resistencia a cortante lateral de la sección del pilote',
        'Length of bonded zone as % of total bolt length (0–100%, located at the tail end)':
            'Longitud del bulbo en % de la longitud total del bulón (0–100 %, en el extremo de la cola)',
        'Length of bonded zone as % of total length':
            'Longitud del bulbo en % de la longitud total',
        'Load the head assembly connecting the anchor to the slope can sustain. Called a plate in the other support types; renamed here so it is not confused with the helical plates.':
            'Carga que resiste el conjunto de cabeza que une el anclaje al talud. En los demás tipos de soporte se llama placa; aquí cambia de nombre para no confundirla con las placas helicoidales.',
        'Maximum load an individual anchor can sustain before failure (pullout, tensile or plate, whichever is lowest)':
            'Carga máxima que resiste un anclaje antes de romper (arrancamiento, tracción o placa, la menor)',
        'Number of helical plates along the anchor. The last one sits at the end of the anchor and the rest march back towards the head.':
            'Número de placas helicoidales a lo largo del anclaje. La última va en el extremo del anclaje y las demás retroceden hacia la cabeza.',
        'Optional force required to shear the anchor across its axis. 0 = disabled.':
            'Fuerza opcional necesaria para cortar el anclaje transversalmente a su eje. 0 = desactivada.',
        'Optional perpendicular shear capacity (0 = disabled)':
            'Capacidad opcional a cortante perpendicular (0 = desactivada)',
        'Optional perpendicular shear capacity (dowel action). 0 = disabled.':
            'Capacidad opcional a cortante perpendicular (efecto pasador). 0 = desactivada.',
        'Optional shear capacity':
            'Capacidad opcional a cortante',
        'Out-of-plane anchor spacing (centre-to-centre)':
            'Separación fuera del plano entre anclajes (entre ejes)',
        'Out-of-plane bolt spacing (centre-to-centre)':
            'Separación fuera del plano entre bulones (entre ejes)',
        'Out-of-plane coverage A = a/(a+b)·100 for strips of width a laid at gaps b. 100 % for a continuous sheet.':
            'Cobertura fuera del plano A = a/(a+b)·100 para bandas de ancho a separadas b. 100 % para una lámina continua.',
        'Out-of-plane spacing':
            'Separación fuera del plano',
        'Out-of-plane spacing of piles, centre to centre. In Ito & Matsui mode it acts TWICE: as D1 inside the equation and as the divisor that turns force per pile into force per metre of slope.':
            'Separación fuera del plano entre pilotes, entre ejes. En el modo Ito & Matsui actúa DOS VECES: como D1 dentro de la ecuación y como el divisor que convierte la fuerza por pilote en fuerza por metro de talud.',
        'Out-of-plane spacing of soil nails':
            'Separación fuera del plano entre bulones de suelo',
        'Out-of-plane spacing of tiebacks':
            'Separación fuera del plano entre anclajes',
        'Outer diameter of the grout annulus (used for the bond surface area)':
            'Diámetro exterior de la corona de lechada (para la superficie del bulbo)',
        'Pile diameter. Only Ito & Matsui reads it, through the opening between piles D2 = spacing − diameter.':
            'Diámetro del pilote. Solo lo lee Ito & Matsui, a través de la abertura entre pilotes D2 = separación − diámetro.',
        'Plate/wedge assembly capacity':
            'Capacidad del conjunto de placa y cuña',
        'Pullout strength model: mohr_coulomb | coefficient | friction_factor':
            'Modelo de resistencia al arrancamiento: mohr_coulomb | coefficient | friction_factor',
        'Pullout strength per unit length of bond zone':
            'Resistencia al arrancamiento por unidad de longitud del bulbo',
        'Pullout strength per unit length of nail':
            'Resistencia al arrancamiento por unidad de longitud del bulón',
        'Shaft cross-section: round | square. Only its AREA matters, which the plate loses to it.':
            'Sección del fuste: round | square. Solo importa su ÁREA, que la placa pierde por él.',
        'Shape of the pressure profile over the height of the wall':
            'Forma del perfil de presiones en la altura del muro',
        'Tensile capacity of the nail (tendon ultimate)':
            'Capacidad a tracción del bulón (rotura del tendón)',
        'Tensile capacity of the sheet per metre of strip width':
            'Capacidad a tracción de la lámina por metro de ancho de banda',
        'Trapezoidal profile only: percentage of the wall height taken by the flat part. The rest is split evenly between the two ramps':
            'Solo perfil trapezoidal: porcentaje de la altura del muro que ocupa la parte plana. El resto se reparte por igual entre las dos rampas',
        'Triangular and trapezoidal profiles: equivalent fluid pressure, i.e. pressure per unit length of wall. Multiplied by the wall length it gives the peak pressure':
            'Perfiles triangular y trapezoidal: presión de fluido equivalente, es decir, presión por unidad de longitud de muro. Multiplicada por la longitud del muro da la presión máxima',
        'Ultimate tensile capacity of the steel shaft, independent of the helix capacity':
            'Capacidad última a tracción del fuste de acero, independiente de la capacidad de las hélices',
        'Ultimate tensile capacity of the tendon':
            'Capacidad última a tracción del tendón',
        'Uniform profile only: the pressure, constant over the whole height of the wall':
            'Solo perfil uniforme: la presión, constante en toda la altura del muro',
        # v0.1.629 (spec 013) -- what the bearing of a helical plate grows with
        'What the friction part of the bearing of each plate grows with: critical_depth | overburden. With a critical depth it stops growing at the weight of two helix diameters of soil, as uplift tests in sand show. With the whole overburden it grows with depth without limit and gives more than those tests measured.':
            'Con qué crece la parte del rozamiento en el apoyo de cada placa. Con tope, deja de crecer al llegar al peso de dos diámetros de suelo, como muestran los ensayos de arrancamiento en arena. Con toda la tensión vertical, crece sin límite con la profundidad y da más de lo que midieron esos ensayos.',
        'Where the resultant acts: at the point the slip surface cuts the wall, or at the centroid of the pressure diagram above that point. Only the methods that write a moment equation can tell the two apart':
            'Dónde actúa la resultante: en el punto donde la superficie de rotura corta el muro, o en el centroide del diagrama de presiones por encima de ese punto. Solo los métodos que plantean una ecuación de momentos distinguen los dos',
        'Where the resultant acts: intersection | centroid. Only the four methods with a moment equation can tell the two apart.':
            'Dónde actúa la resultante: intersection | centroid. Solo los cuatro métodos con ecuación de momentos distinguen los dos.',
        'Which ends are anchored: none | slope_face | embedded_end | both_ends. Pullout is only possible while the embedded end is free.':
            'Qué extremos están anclados: none | slope_face | embedded_end | both_ends. Solo hay arrancamiento mientras el extremo empotrado esté libre.',
        'Adhesion:':
            'Adherencia:',
        'adhesion':
            'adherencia',
        'Anchor Capacity:':
            'Capacidad del anclaje:',
        'anchor capacity':
            'capacidad del anclaje',
        'Anchorage:':
            'Extremos anclados:',
        'anchorage':
            'extremos anclados',
        'Average Helix Diameter:':
            'Diámetro medio de las hélices:',
        'average helix diameter':
            'diámetro medio de las hélices',
        'Bond Length Percent:':
            'Longitud del bulbo (%):',
        'bond length percent':
            'longitud del bulbo (%)',
        'Bond Strength:':
            'Resistencia del bulbo:',
        'bond strength':
            'resistencia del bulbo',
        'Coefficient Of Interaction:':
            'Coeficiente de interacción:',
        'coefficient of interaction':
            'coeficiente de interacción',
        'Connection Strength:':
            'Resistencia de la conexión:',
        'connection strength':
            'resistencia de la conexión',
        'Distributed Over:':
            'Distribuida sobre:',
        'distributed over':
            'distribuida sobre',
        'Efp:':
            'Presión de fluido equivalente:',
        'efp':
            'presión de fluido equivalente',
        'Failure Mode:':
            'Modo de rotura:',
        'failure mode':
            'modo de rotura',
        'Force Location:':
            'Punto de aplicación de la fuerza:',
        'force location':
            'punto de aplicación de la fuerza',
        'Friction Angle Bond:':
            'Ángulo de rozamiento del bulbo:',
        'friction angle bond':
            'ángulo de rozamiento del bulbo',
        'Friction Angle Interface:':
            'Ángulo de rozamiento del contacto:',
        'friction angle interface':
            'ángulo de rozamiento del contacto',
        'Friction Factor:':
            'Factor de rozamiento:',
        'friction factor':
            'factor de rozamiento',
        'Friction Factor At Depth:':
            'Factor de rozamiento en profundidad:',
        'friction factor at depth':
            'factor de rozamiento en profundidad',
        'Friction Factor Mode:':
            'Modo del factor de rozamiento:',
        'friction factor mode':
            'modo del factor de rozamiento',
        'Grout Diameter:':
            'Diámetro de la lechada:',
        'grout diameter':
            'diámetro de la lechada',
        'Head Assembly Capacity:':
            'Capacidad del conjunto de cabeza:',
        'head assembly capacity':
            'capacidad del conjunto de cabeza',
        'Helix Spacing:':
            'Separación entre hélices:',
        'helix spacing':
            'separación entre hélices',
        'Number Of Helices:':
            'Número de hélices:',
        'number of helices':
            'número de hélices',
        'Out Of Plane Spacing:':
            'Separación fuera del plano:',
        'out of plane spacing':
            'separación fuera del plano',
        'Pile Diameter:':
            'Diámetro del pilote:',
        'pile diameter':
            'diámetro del pilote',
        'Pile Shear Strength:':
            'Resistencia a cortante del pilote:',
        'pile shear strength':
            'resistencia a cortante del pilote',
        'Plate Bearing:':
            'Apoyo de las placas:',
        'plate bearing':
            'apoyo de las placas',
        'Plate Capacity:':
            'Capacidad de la placa:',
        'plate capacity':
            'capacidad de la placa',
        'Pressure:':
            'Presión:',
        'pressure':
            'presión',
        'Profile Type:':
            'Tipo de perfil:',
        'profile type':
            'tipo de perfil',
        'Pullout Mode:':
            'Modo de arrancamiento:',
        'pullout mode':
            'modo de arrancamiento',
        'Reference Depth:':
            'Profundidad de referencia:',
        'reference depth':
            'profundidad de referencia',
        'Reference Elevation:':
            'Cota de referencia:',
        'reference elevation':
            'cota de referencia',
        'Shaft Type:':
            'Tipo de fuste:',
        'shaft type':
            'tipo de fuste',
        'Shaft Width:':
            'Ancho del fuste:',
        'shaft width':
            'ancho del fuste',
        'Shear Capacity:':
            'Capacidad a cortante:',
        'shear capacity':
            'capacidad a cortante',
        'Shear Strength Model:':
            'Modelo de resistencia del contacto:',
        'shear strength model':
            'modelo de resistencia del contacto',
        'Strip Coverage:':
            'Cobertura de las bandas:',
        'strip coverage':
            'cobertura de las bandas',
        'Tensile Capacity:':
            'Capacidad a tracción:',
        'tensile capacity':
            'capacidad a tracción',
        'Custom support whose capacity-vs-distance is read from a table. Use this when none of the pre-defined types fits.':
            'Soporte personalizado cuya capacidad frente a la distancia se lee de una tabla. Úsalo cuando no encaje ninguno de los tipos predefinidos.',
        # v0.1.324 (D315, D316) — two dock titles and the hint of every tool mode
        'FoS {0}':
            'FS {0}',
        'NOT CONVERGED':
            'NO CONVERGIDO',
        'Results':
            'Resultados',
        'Summary':
            'Resumen',
        'Pan: drag to move the view, Esc to exit':
            'Desplazar: arrastra para mover la vista, Esc para salir',
        'Zoom Window: drag a rectangle, Esc to cancel':
            'Zoom con ventana: arrastra un rectángulo, Esc para cancelar',
        'Zoom Mouse: left-click zooms in, right-click zooms out, Esc to exit':
            'Zoom con el ratón: el clic izquierdo acerca y el derecho aleja, Esc para salir',
        'Measure: click two points, Esc to finish':
            'Medir: pulsa dos puntos, Esc para terminar',
        'Draw External Boundary: click to add vertices, Enter or right-click to close, Esc to cancel':
            'Dibujar el contorno exterior: pulsa para añadir vértices, Intro o botón derecho para cerrar, Esc para cancelar',
        'Draw Material Boundary: click to add vertices, Enter or right-click to close, Esc to cancel':
            'Dibujar un contorno de material: pulsa para añadir vértices, Intro o botón derecho para cerrar, Esc para cancelar',
        'Draw Water Table: click to add vertices, Enter or right-click to finish, Esc to cancel':
            'Dibujar el nivel freático: pulsa para añadir vértices, Intro o botón derecho para terminar, Esc para cancelar',
        'Draw Drawdown Line: click to add vertices, Enter or right-click to finish, Esc to cancel':
            'Dibujar la línea de desembalse: pulsa para añadir vértices, Intro o botón derecho para terminar, Esc para cancelar',
        'Draw Piezometric Line: click to add vertices, Enter or right-click to finish, Esc to cancel':
            'Dibujar una línea piezométrica: pulsa para añadir vértices, Intro o botón derecho para terminar, Esc para cancelar',
        'Draw Tension Crack: click to add vertices, Enter or right-click to finish, Esc to cancel':
            'Dibujar la grieta de tracción: pulsa para añadir vértices, Intro o botón derecho para terminar, Esc para cancelar',
        'Draw Weak Layer: click to add vertices, Enter or right-click to finish, Esc to cancel':
            'Dibujar una capa débil: pulsa para añadir vértices, Intro o botón derecho para terminar, Esc para cancelar',
        'Draw Anisotropic Surface: click to add vertices IN ORDER (the order decides the angle at a kink), Enter or right-click to finish, Esc to cancel':
            'Dibujar una superficie anisótropa: pulsa los vértices EN ORDEN (el orden decide el ángulo en un quiebro), Intro o botón derecho para terminar, Esc para cancelar',
        'Expand/Shrink External: FIRST point must be ON the External (green cross). Intermediate points go OUTSIDE (expand) or INSIDE (shrink). LAST point must be ON the External. Esc to cancel.':
            'Expandir / contraer el contorno exterior: el PRIMER punto va SOBRE el contorno exterior (cruz verde). Los intermedios van FUERA (expandir) o DENTRO (contraer). El ÚLTIMO va SOBRE el contorno exterior. Esc para cancelar.',
        'Click a boundary to delete it, Esc to exit':
            'Pulsa un contorno para eliminarlo, Esc para salir',
        'Click a boundary and drag to move it, Esc to exit':
            'Pulsa un contorno y arrástralo para moverlo, Esc para salir',
        'Click a boundary to duplicate it, Esc to exit':
            'Pulsa un contorno para duplicarlo, Esc para salir',
        # v0.1.630 (D516)
        'Click a region to paint it, or a weak layer to choose its material, Esc to exit':
            'Pulsa una región para pintarla, o una capa débil para elegir su material, Esc para salir',
        'Click a boundary to convert its type, Esc to exit':
            'Pulsa un contorno para convertir su tipo, Esc para salir',
        'Click a vertex and drag to move it, Esc to exit':
            'Pulsa un vértice y arrástralo para moverlo, Esc para salir',
        'Click on an edge to insert a new vertex, Esc to exit':
            'Pulsa sobre un lado para insertar un vértice nuevo, Esc para salir',
        'Click a vertex to delete it, Esc to exit':
            'Pulsa un vértice para eliminarlo, Esc para salir',
        'Click start and end points on a boundary':
            'Pulsa los puntos inicial y final sobre un contorno',
        'Click a point to place the line load':
            'Pulsa un punto para colocar la carga lineal',
        'Click two opposite corners of the slip-circle search grid':
            'Pulsa dos esquinas opuestas de la rejilla de centros de círculos',
        'Click head, then tail of the support':
            'Pulsa la cabeza y después la cola del soporte',
        'Click two points along a boundary to define the pattern segment; supports will be generated at the configured spacing.':
            'Pulsa dos puntos sobre un contorno para definir el tramo del patrón; los soportes se generarán con la separación configurada.',
        'Click a support to delete it. Esc to exit.':
            'Pulsa un soporte para eliminarlo. Esc para salir.',
        'Click near the head or tail end of a support to grab it, then click the new position. Esc to cancel.':
            'Pulsa cerca de la cabeza o de la cola de un soporte para agarrarla y después pulsa la posición nueva. Esc para cancelar.',
        'Click the centre, then a point on the circle':
            'Pulsa el centro y después un punto de la circunferencia',
        # v0.1.427 (D357) — the hand-drawn non-circular slip surface
        "Add Non-Circular Surface: click its vertices from one end on the "
        "ground to the other, Enter or right-click to finish, Esc to cancel":
            "Añadir superficie no circular: pulsa sus vértices de un extremo "
            "en el terreno al otro, Intro o botón derecho para terminar, Esc "
            "para cancelar",
        # v0.1.416 (D354) — the annotation tools, by clicks
        "Draw Line: click its two ends, Esc to cancel":
            "Dibujar línea: pulsa sus dos extremos, Esc para cancelar",
        "Draw Arrow: click the tail, then the head, Esc to cancel":
            "Dibujar flecha: pulsa el origen y después la punta, Esc para "
            "cancelar",
        "Draw Polyline: click to add vertices, Enter or right-click to "
        "finish, Esc to cancel":
            "Dibujar polilínea: pulsa para añadir vértices, Intro o botón "
            "derecho para terminar, Esc para cancelar",
        "Draw Polygon: click to add vertices, Enter or right-click to "
        "finish, Esc to cancel":
            "Dibujar polígono: pulsa para añadir vértices, Intro o botón "
            "derecho para terminar, Esc para cancelar",
        "Draw Rectangle: click two opposite corners, Esc to cancel":
            "Dibujar rectángulo: pulsa dos esquinas opuestas, Esc para "
            "cancelar",
        "Draw Circle: click the centre, then a point on the circle, Esc to "
        "cancel":
            "Dibujar círculo: pulsa el centro y después un punto de la "
            "circunferencia, Esc para cancelar",
        "Add Text: click where the text goes, Esc to cancel":
            "Añadir texto: pulsa donde va el texto, Esc para cancelar",
        "Dimension Length: click the two ends, Esc to cancel":
            "Acotar longitud: pulsa los dos extremos, Esc para cancelar",
        "Dimension Angle: click a point on one side, the vertex, then a "
        "point on the other side, Esc to cancel":
            "Acotar ángulo: pulsa un punto de un lado, el vértice y un punto "
            "del otro lado, Esc para cancelar",
        "Dimension X: click the two points, Esc to cancel":
            "Cota X: pulsa los dos puntos, Esc para cancelar",
        "Dimension Y: click the two points, Esc to cancel":
            "Cota Y: pulsa los dos puntos, Esc para cancelar",
        "Add Axes: click two opposite corners, Esc to cancel":
            "Añadir ejes: pulsa dos esquinas opuestas, Esc para cancelar",
        "Water Level Symbol: click where its tip goes, Esc to cancel. It is "
        "only drawn: the analysis does not read it":
            "Símbolo de nivel de agua: pulsa donde va su punta, Esc para "
            "cancelar. Solo se dibuja: el cálculo no lo lee",
        "Water Level Symbol": "Símbolo de nivel de agua",
        # v0.1.325 (D318) — two keys of their own and the parameter keys by symbol
        'Interface':
            'Interfaz',
        'No standard':
            'Ninguna',
        'phi':
            'φ',
        'phi b':
            'φb',
        'phi1':
            'φ1',
        'phi2':
            'φ2',
        'phi 0':
            'φ0',
        'phi r':
            'φr',
        'c inf':
            'c∞',
        'su min':
            'su mín',
        'kh':
            'k_h',
        'kv':
            'k_v',
        # v0.1.331 (D329a) — Measure on the canvas
        "Distance: {0}   Δx: {1}   Δy: {2}":
            "Distancia: {0}   Δx: {1}   Δy: {2}",
        # v0.1.333 (D314) — the engine's per-surface messages, one entry per
        # code of ``ogr_slip2d.messages``: the key is its English template,
        # with the same {fields}
        "Zero shear strength on the whole slip surface — factor of safety "
        "is zero":
            "Resistencia al corte nula en toda la superficie de rotura: el "
            "factor de seguridad es cero",
        "The factor of safety iteration did not converge within the maximum "
        "number of iterations":
            "La iteración del factor de seguridad no convergió dentro del "
            "número máximo de iteraciones",
        "The strength envelope depends on the normal stress, and the stress "
        "it was read at did not settle on the stress the method resolved "
        "within the maximum number of passes":
            "La envolvente de resistencia depende de la tensión normal, y la "
            "tensión a la que se leyó no llegó a la que resolvió el método "
            "dentro del número máximo de pasadas",
        "No slices":
            "Sin dovelas",
        "The surface slides against the declared Failure Direction: its "
        "driving moment or force is negative in that direction":
            "La superficie desliza en contra de la dirección de rotura "
            "declarada: su momento o su fuerza motriz es negativo en esa "
            "dirección",
        "Arithmetic failure: {error}":
            "Fallo aritmético: {error}",
        # v0.1.538 (D235) -- a strength model gave tau = NaN or -inf: the
        # engine's message and the core's (``UnreadableStrengthError``)
        "The strength of material '{material}' ({model}) cannot be read on "
        "the base of slices {slices}: at an effective normal stress of "
        "{sigma_n:.6g} kPa its model gives a shear strength of {tau}":
            "No se puede leer la resistencia del material «{material}» "
            "({model}) en la base de las dovelas {slices}: a una tensión "
            "normal efectiva de {sigma_n:.6g} kPa su modelo da una "
            "resistencia al corte de {tau}",
        "The strength of material '{material}' ({model}) cannot be read at "
        "an effective normal stress of {sigma_n:.6g} kPa: its model gives a "
        "shear strength of {tau}.":
            "No se puede leer la resistencia del material «{material}» "
            "({model}) a una tensión normal efectiva de {sigma_n:.6g} kPa: "
            "su modelo da una resistencia al corte de {tau}.",
        "mα collapsed to {value:.4g} at slice {slice}":
            "mα cayó a {value:.4g} en la dovela {slice}",
        "nα collapsed at slice {slice}":
            "nα se anuló en la dovela {slice}",
        "Zero driving moment — surface does not slide":
            "Momento motor nulo: la superficie no desliza",
        "Zero driving force — surface does not slide":
            "Fuerza motora nula: la superficie no desliza",
        "Non-physical factor of safety":
            "Factor de seguridad sin sentido físico",
        "Non-physical factor of safety {value:.4g} in iteration":
            "Factor de seguridad sin sentido físico ({value:.4g}) en la "
            "iteración",
        "Non-finite FoS":
            "FS no finito",
        "Non-finite FoS in iteration":
            "FS no finito en la iteración",
        "Active support force exceeds the driving moment; the factor of "
        "safety is undefined for this surface":
            "La fuerza de los soportes activos supera el momento motor; el "
            "factor de seguridad no está definido para esta superficie",
        "Active support force exceeds the driving force; the factor of "
        "safety is undefined for this surface":
            "La fuerza de los soportes activos supera la fuerza motora; el "
            "factor de seguridad no está definido para esta superficie",
        "{method}: all sampled λ diverged":
            "{method}: todos los λ muestreados divergieron",
        "{method}: no λ-bracket; the nearest λ leaves F_f − F_m at "
        "{residual:.3g}":
            "{method}: ningún intervalo de λ cambia de signo; el λ más "
            "cercano deja F_f − F_m en {residual:.3g}",
        "{method}: no λ leaves the inter-slice thrust in net compression; "
        "the answer is reported with the criterion relaxed":
            "{method}: ningún λ deja el empuje entre dovelas en compresión "
            "neta; el resultado se da con el criterio relajado",
        "{method}: divergent at final λ":
            "{method}: diverge en el λ final",
        "{method}: the λ bracket did not close; F_f − F_m is {residual:.3g} "
        "at λ = {lam:.6g}, with the bracket at {width:.3g} after "
        "{iterations} iterations":
            "{method}: el intervalo de λ no se cerró; F_f − F_m vale "
            "{residual:.3g} en λ = {lam:.6g}, con el intervalo en "
            "{width:.3g} tras {iterations} iteraciones",
        "{method}: force balance diverged":
            "{method}: el equilibrio de fuerzas divergió",
        "{method}: no F-bracket; reporting the sampled F of smallest "
        "residual":
            "{method}: ningún intervalo de F cambia de signo; se da el F "
            "muestreado de menor residuo",
        # v0.1.461 (D357) — Sarma's non-vertical slices
        "Kc reaches kh = {kh:.4g} only with the shear strength divided by "
        "more than {f_top:g}, or never: the surface does not slide":
            "Kc solo alcanza kh = {kh:.4g} con la resistencia al corte "
            "dividida por más de {f_top:g}, o nunca: la superficie no desliza",
        "Kc stays below kh = {kh:.4g} for every factor of safety down to "
        "{f_min:g}":
            "Kc queda por debajo de kh = {kh:.4g} para todo factor de "
            "seguridad hasta {f_min:g}",
        # v0.1.526 (D466)
        "Kc stays below kh = {kh:.4g} down to F = {f_stop:.4g}; below it, "
        "with {wedges} wedges, the arithmetic overflows and the search "
        "cannot go on":
            "Kc queda por debajo de kh = {kh:.4g} hasta F = {f_stop:.4g}; por "
            "debajo, con {wedges} cuñas, la aritmética se desborda y la "
            "búsqueda no puede seguir",
        "Face {face} is parallel to the base of wedge {wedge}":
            "La cara {face} es paralela a la base de la cuña {wedge}",
        # v0.1.463 (D357) — Sarma's wedges
        "Sarma's method does not compute the excess pore pressure of "
        "undrained loading (B-bar)":
            "El método de Sarma no calcula la presión intersticial en exceso "
            "de la carga sin drenaje (B-barra)",
        "The angle given to face {face} ({angle:g}°) is horizontal":
            "El ángulo dado a la cara {face} ({angle:g}°) es horizontal",
        "Face {face}, at {angle:.4g}°, does not reach the ground inside the "
        "model":
            "La cara {face}, a {angle:.4g}°, no llega al terreno dentro del "
            "modelo",
        "Faces {face} and {next} cross inside the sliding mass":
            "Las caras {face} y {next} se cruzan dentro de la masa que desliza",
        "Wedge {wedge} is not a polygon inside the sliding mass: a face of "
        "it leaves the mass through the slip surface":
            "La cuña {wedge} no es un polígono dentro de la masa que desliza: "
            "una de sus caras sale de la masa por la superficie de rotura",
        "Part of wedge {wedge} lies in no region with a material":
            "Parte de la cuña {wedge} no está en ninguna región con material",
        "Face {face} crosses material '{material}', whose strength is not "
        "Mohr-Coulomb: give the face its c and φ":
            "La cara {face} atraviesa el material «{material}», cuya "
            "resistencia no es de Mohr-Coulomb: dale a la cara su c y su φ",
        # v0.1.464 (D357) — the Sarma group of the Methods page
        'Sarma (non-vertical slices): nothing; it has its own iterations, in its group below.':
            'Sarma (dovelas no verticales): nada; tiene sus propias iteraciones, en su grupo de abajo.',
        "Sarma (non-vertical slices): no. It brackets the factor of safety and closes on it by Brent's method, which has no iteration to extrapolate.":
            'Sarma (dovelas no verticales): no. Acota el factor de seguridad y lo cierra por el método de Brent, que no tiene iteración que extrapolar.',
        'Sarma (non-vertical slices)':
            'Sarma (dovelas no verticales)',
        # v0.1.488 (D454): not a least number; what the engine is asked for
        'Number of wedges asked for:':
            'Número de cuñas pedido:',
        'The number of wedges asked for. The boundaries are the vertices of the surface, its crossings with the water table and with the material contacts, and uniform divisions up to this number, so a surface can have more wedges than asked. A division whose face would cross a neighbour or not reach the ground is dropped on a straight stretch of one Mohr-Coulomb material, so a surface can also have fewer: there more wedges do not change the factor of safety (the wedges of a straight base add up to the one they split). Elsewhere, on the chords of a circle say, that face is made vertical and the count is kept. On a circle, whose bases are chords, and where the strength of a base depends on its stress, more wedges do change the factor.':
            'El número de cuñas pedido. Las fronteras son los vértices de la superficie, sus cruces con el nivel freático y con los contactos de material, y divisiones uniformes hasta este número, así que una superficie puede tener más cuñas que las pedidas. Una división cuya cara se cruzaría con una vecina o no llegaría al terreno se quita en un tramo recto de un solo material de Mohr-Coulomb, así que una superficie también puede tener menos: ahí más cuñas no cambian el factor de seguridad (las cuñas de una base recta suman la que parten). En otro sitio, en las cuerdas de un círculo por ejemplo, esa cara se pone vertical y el número se conserva. En un círculo, cuyas bases son cuerdas, y donde la resistencia de una base depende de su tensión, más cuñas sí cambian el factor.',
        'Tolerance on F:':
            'Tolerancia en F:',
        "Tolerance of the root of Kc(F) = kh on the factor of safety. The global tolerance does not reach Sarma's method.":
            'Tolerancia de la raíz de Kc(F) = kh en el factor de seguridad. La tolerancia global no llega al método de Sarma.',
        'Iterations:':
            'Iteraciones:',
        "Iterations of the root of Kc(F) = kh; past them, no factor. The global maximum does not reach Sarma's method.":
            'Iteraciones de la raíz de Kc(F) = kh; pasadas, no hay factor. El máximo global no llega al método de Sarma.',
        'Face angles:':
            'Ángulo de las caras:',
        "The angle of the faces no vertex gives one. Bisector: the bisector of the two bases that meet; mean normal: their normals weighted by the lengths of the bases; vertical: the vertical methods' slices. A face that would cross a neighbour or not reach the ground is dropped with its boundary where it is a uniform division on a straight stretch of one Mohr-Coulomb material, and made vertical elsewhere: at a vertex, a contact, a water-table cut or on the chords of a circle.":
            'El ángulo de las caras que ningún vértice da. Bisectriz: la bisectriz de las dos bases que se encuentran; normal media: sus normales ponderadas por la longitud de las bases; vertical: las dovelas de los métodos verticales. Una cara que se cruzaría con una vecina o no llegaría al terreno se quita con su frontera si es una división uniforme en un tramo recto de un solo material de Mohr-Coulomb, y se pone vertical en otro sitio: en un vértice, un contacto, un corte del nivel freático o en las cuerdas de un círculo.',
        'Bisector':
            'Bisectriz',
        'Mean normal':
            'Normal media',
        'Vertical faces':
            'Caras verticales',
        # v0.1.471 (D357)
        "Optimised: the angles that make the factor least, from the best of the three, by steps of 10° down to 0.3125° (a step counts when it lowers the factor by more than the tolerance on F); the faces given at vertices stay. Global minimum: every surface with the bisector, then the critical one optimised; all surfaces: every surface optimised, much slower (from seconds to a minute a surface with 25 wedges).":
            'Optimizados: los ángulos que hacen mínimo el factor, desde la mejor de las tres, con pasos de 10° a 0.3125° (un paso cuenta cuando baja el factor más que la tolerancia en F); las caras dadas en vértices se quedan. Mínimo global: todas las superficies con la bisectriz y después la crítica optimizada; todas las superficies: cada superficie optimizada, mucho más lento (de segundos a un minuto por superficie con 25 cuñas).',
        'Face strength:':
            'Resistencia de las caras:',
        "The shear strength of the faces between wedges, which F divides as it divides the bases'. Materials: the mean of the Mohr-Coulomb materials each face crosses, by length; given: the cohesion and friction angle below, divided by the design standard's material factors; none: the faces carry no shear.":
            'La resistencia al corte de las caras entre cuñas, que F divide como divide la de las bases. Materiales: la media de los materiales de Mohr-Coulomb que cruza cada cara, por longitud; dada: la cohesión y el ángulo de rozamiento de abajo, divididos por los coeficientes parciales de material de la norma; ninguna: las caras no llevan cortante.',
        'From the materials':
            'De los materiales',
        'Given c and φ':
            'c y φ dadas',
        'No face strength':
            'Sin resistencia en las caras',
        'Face cohesion [kPa]:':
            'Cohesión de las caras [kPa]:',
        'Face friction angle [°]:':
            'Ángulo de rozamiento de las caras [°]:',
        'Used only with a given face strength.':
            'Solo se usa con una resistencia de cara dada.',
        'Boundaries at material contacts':
            'Fronteras en los contactos de material',
        'A boundary between wedges where the slip surface crosses a material contact, so that each base lies in one material.':
            'Una frontera entre cuñas donde la superficie de rotura cruza un contacto de material, para que cada base esté en un solo material.',
        'Sense of the face shear:':
            'Sentido del cortante en las caras:',
        'Fixed: the upper wedge moves down relative to the lower one on every face. Kinematic: the sense the motion of the rigid wedges gives; they differ where a base is less steep than the one below it.':
            'Fijo: la cuña de arriba baja respecto a la de abajo en todas las caras. Cinemático: el sentido que da el movimiento de las cuñas rígidas; difieren donde una base es menos empinada que la de debajo.',
        'Fixed: the upper wedge moves down':
            'Fijo: la cuña de arriba baja',
        "Kinematic: the rigid wedges' own":
            'Cinemático: el de las cuñas rígidas',
        # v0.1.524 (D461) — the jump of Sarma's inclined faces
        'Off, with Sarma and Ru, the face between a wedge that drives and one that resists takes the factor of the wedge it leans over, so the factor of safety jumps as that face crosses the vertical: -0.6 % with Ru 0.3 and 6 wedges, -2 % with Ru 0.6, on a test circle. On, there is no jump.':
            'Desactivada, con Sarma y Ru, la cara entre una cuña que empuja y otra que resiste toma el coeficiente de la cuña sobre la que se inclina, así que el factor de seguridad salta cuando esa cara cruza la vertical: -0.6 % con Ru 0.3 y 6 cuñas, -2 % con Ru 0.6, en un círculo de prueba. Activada, no hay salto.',
        # v0.1.523 (D460) — no face parallel to weak planes
        'No face is tried parallel to the planes of an anisotropic material: with the strength from the materials a face that crosses one is refused, and with a given strength the orientation of a face does not change its strength.':
            'No se prueba ninguna cara paralela a los planos de un material anisótropo: con la resistencia de los materiales, una cara que cruza uno se rechaza, y con una resistencia dada la orientación de una cara no cambia su resistencia.',
        # v0.1.522 (D462) — a stored value a combo does not list
        'Unknown value: %s':
            'Valor desconocido: %s',
        'This version of the program does not know this value. It is kept as it is unless you choose another option.':
            'Esta versión del programa no conoce este valor. Se conserva tal cual salvo que elijas otra opción.',
        # v0.1.465 (D357) — Sarma's data per vertex
        'Sarma Data per Vertex...':
            'Datos de Sarma por vértice...',
        'Sarma Data per Vertex':
            'Datos de Sarma por vértice',
        'Surface:':
            'Superficie:',
        'Draw a non-circular surface first (Surfaces -> Add Non-Circular Surface).':
            'Dibuja antes una superficie no circular (Superficies -> Añadir superficie no circular).',
        'Leave a cell empty for no datum: the face then takes the angle policy and the face strength of Settings → Methods → Sarma. The angle is in degrees counter-clockwise from +x (90 is vertical); the cohesion and the friction angle go together.':
            'Deja una celda vacía para no dar el dato: la cara toma entonces la política de ángulo y la resistencia de cara de Configuración → Métodos → Sarma. El ángulo va en grados antihorarios desde +x (90 es vertical); la cohesión y el ángulo de rozamiento van juntos.',
        'Angle [°]':
            'Ángulo [°]',
        'Cohesion [%s]':
            'Cohesión [%s]',
        'Friction angle [°]':
            'Ángulo de rozamiento [°]',
        'Row {row}: «{text}» is not a number.':
            'Fila {row}: «{text}» no es un número.',
        '({x:.6g}, {y:.6g}) is not an interior vertex of the surface.':
            '({x:.6g}, {y:.6g}) no es un vértice interior de la superficie.',
        'Two data for the vertex ({x:.6g}, {y:.6g}).':
            'Dos datos para el vértice ({x:.6g}, {y:.6g}).',
        'The angle at ({x:.6g}, {y:.6g}) must be a finite number and not horizontal.':
            'El ángulo en ({x:.6g}, {y:.6g}) ha de ser un número finito y no horizontal.',
        'The face cohesion and friction angle at ({x:.6g}, {y:.6g}) go together.':
            'La cohesión y el ángulo de rozamiento de la cara en ({x:.6g}, {y:.6g}) van juntos.',
        'The face strength at ({x:.6g}, {y:.6g}) needs numbers with c >= 0 and 0 <= φ < 90.':
            'La resistencia de la cara en ({x:.6g}, {y:.6g}) pide números con c >= 0 y 0 <= φ < 90.',
        'The per-vertex data are not a list of rows with the x and y of a vertex.':
            'Los datos por vértice no son una lista de filas con la x y la y de un vértice.',
        # the names of the undo steps
        'Edit Sarma data per vertex':
            'Editar los datos de Sarma por vértice',
        'Edit user surface':
            'Editar una superficie del usuario',
        # v0.1.469 (D357) — the angle tool and the vertex's menu
        'Set Sarma Face Angles':
            'Definir ángulos de cara de Sarma',
        'Remove Sarma Face Angles':
            'Quitar ángulos de cara de Sarma',
        'Set Sarma Face Angles: click an interior vertex of a non-circular surface, then the direction of its face, or Enter to type it; Esc to exit':
            'Definir ángulos de cara de Sarma: pulsa un vértice interior de una superficie no circular y después la dirección de su cara, o Intro para teclearla; Esc para salir',
        'Remove Sarma Face Angles: click a vertex whose face angle is given; Esc to exit':
            'Quitar ángulos de cara de Sarma: pulsa un vértice que tenga ángulo de cara; Esc para salir',
        'Vertex picked on non-circular surface {0}: click the direction of its face, or press Enter to type the angle; Esc to let it go.':
            'Vértice elegido en la superficie no circular {0}: pulsa la dirección de su cara, o Intro para teclear el ángulo; Esc para soltarlo.',
        'Correct it in Surfaces -> Sarma Data per Vertex...':
            'Corrígelo en Superficies -> Datos de Sarma por vértice...',
        'Face angle {0:.10g}° stored at ({1:.3f}, {2:.3f}): the face does not leave the ground there, and the method would refuse the surface.':
            'Ángulo de cara {0:.10g}° guardado en ({1:.3f}, {2:.3f}): la cara no sale del terreno por ahí, y el método rechazaría la superficie.',
        'Vertex let go.':
            'Vértice soltado.',
        'A horizontal line is no face: point above or below the vertex.':
            'Una recta horizontal no es una cara: apunta por encima o por debajo del vértice.',
        'Face angle {0:.1f}°: the face does not leave the ground there, and the method would refuse the surface.':
            'Ángulo de cara {0:.1f}°: la cara no sale del terreno por ahí, y el método rechazaría la superficie.',
        'Face angle {0:.1f}°: click to set it, Enter to type it, Esc to let the vertex go.':
            'Ángulo de cara {0:.1f}°: pulsa para fijarlo, Intro para teclearlo, Esc para soltar el vértice.',
        'Click an interior vertex of a non-circular surface.':
            'Pulsa un vértice interior de una superficie no circular.',
        'That vertex has no face angle to remove.':
            'Ese vértice no tiene ángulo de cara que quitar.',
        'The surface changed after its vertex was picked; click the vertex again.':
            'La superficie cambió después de elegir su vértice; pulsa el vértice otra vez.',
        'Vertex ({0:.3f}, {1:.3f}) of non-circular surface {2}':
            'Vértice ({0:.3f}, {1:.3f}) de la superficie no circular {2}',
        'Set Face Angle':
            'Definir ángulo de cara',
        'Type Face Angle…':
            'Teclear ángulo de cara…',
        'Remove Face Angle':
            'Quitar ángulo de cara',
        'That surface is no longer in the model.':
            'Esa superficie ya no está en el modelo.',
        'Face angle {0:.1f}° set at ({1:.3f}, {2:.3f}) of non-circular surface {3}.':
            'Ángulo de cara {0:.1f}° fijado en ({1:.3f}, {2:.3f}) de la superficie no circular {3}.',
        'Set Sarma Face Angle':
            'Definir el ángulo de cara de Sarma',
        'Face angle at ({0:.3f}, {1:.3f}), degrees counter-clockwise from +x (0 to 360):':
            'Ángulo de cara en ({0:.3f}, {1:.3f}), en grados antihorarios desde +x (de 0 a 360):',
        '{0:.10g}° is the same face as {1:.10g}°, which is stored.':
            '{0:.10g}° es la misma cara que {1:.10g}°, que es lo que se guarda.',
        'Face angle {0:.10g}° set at ({1:.3f}, {2:.3f}) of non-circular surface {3}.':
            'Ángulo de cara {0:.10g}° fijado en ({1:.3f}, {2:.3f}) de la superficie no circular {3}.',
        'Face angle removed at ({0:.3f}, {1:.3f}) of non-circular surface {2}.':
            'Ángulo de cara quitado en ({0:.3f}, {1:.3f}) de la superficie no circular {2}.',
        'Set Sarma face angle':
            'Definir un ángulo de cara de Sarma',
        'Remove Sarma face angle':
            'Quitar un ángulo de cara de Sarma',
        # v0.1.464 (D357) — Sarma's notes of a run
        "{count} datum (data) given at vertices of the reported surface "
        "did not reach it (a crack cut the vertex off, Optimize moved it, "
        "or a weak layer clipped the surface): its faces took the policy "
        "and the face strength of the settings.":
            "{count} dato(s) dados en vértices de la superficie del "
            "resultado no llegaron a ella (una grieta cortó el vértice, "
            "Optimize lo movió o una capa débil recortó la superficie): "
            "sus caras tomaron la política y la resistencia de cara de los "
            "ajustes.",
        "not computed: its setting '{field}' has a value it cannot take "
        "({value}).":
            "no calculado: su ajuste «{field}» tiene un valor que no "
            "admite ({value}).",
        # v0.1.571 (D481) — GLE left out: its interslice function
        "not computed: its interslice force function {value} is not one "
        "this version knows. Available: {available}.":
            "no calculado: su función de fuerzas entre dovelas {value} no es "
            "una que esta versión conozca. Disponibles: {available}.",
        "not computed: its interslice force function is defined by points "
        "and they cannot define one ({why}).":
            "no calculado: su función de fuerzas entre dovelas está definida "
            "por puntos y no pueden definir una ({why}).",
        "there are no points": "no hay puntos",
        "they are not (x, f) pairs of numbers":
            "no son pares (x, f) de números",
        "there must be at least two": "tiene que haber al menos dos",
        "every x and f must be a finite number":
            "cada x y cada f tienen que ser un número finito",
        "x must increase strictly from one point to the next":
            "x tiene que crecer estrictamente de un punto al siguiente",
        "x must run from 0 to 1": "x tiene que ir de 0 a 1",
        # v0.1.571 (D481) — the function defined by points, Project Settings
        "Defined by Points": "Definida por puntos",
        "x (0 = left end)": "x (0 = extremo izquierdo)",
        "Value f(x)": "Valor f(x)",
        "Add Point": "Añadir punto",
        "Remove Point": "Quitar punto",
        "The points define the function.": "Los puntos definen la función.",
        "The points do not define a function: %s.":
            "Los puntos no definen una función: %s.",
        "Points (x, f) of the interslice force function, x from 0 at the "
        "LEFT end of the surface to 1 at the right, whatever the failure "
        "direction; f is interpolated linearly between them.":
            "Puntos (x, f) de la función de fuerzas entre dovelas, con x de 0 "
            "en el extremo IZQUIERDO de la superficie a 1 en el derecho, sea "
            "cual sea la dirección de rotura; f se interpola linealmente "
            "entre ellos.",
        "Read only by GLE / Morgenstern-Price with the interslice force "
        "function «Defined by Points».":
            "Solo lo lee GLE / Morgenstern-Price con la función de fuerzas "
            "entre dovelas «Definida por puntos».",
        "uses its own number of wedges ({count}), tolerance and iterations "
        "(Sarma group of the Methods page): the global ones do not reach it.":
            "usa su propio número de cuñas ({count}), tolerancia e "
            "iteraciones (grupo Sarma de la página Métodos): los globales no "
            "le llegan.",
        "not computed: a rapid drawdown rewrites the strength of "
        "vertical slices stage by stage, and Sarma's wedges are not "
        "that.":
            "no calculado: un desembalse rápido reescribe la resistencia de "
            "dovelas verticales etapa a etapa, y las cuñas de Sarma no lo "
            "son.",
        "not computed: the excess pore pressure of loading (B-bar) is "
        "not read on wedges with inclined faces.":
            "no calculado: la presión intersticial en exceso de la carga "
            "(B-barra) no se lee en cuñas de caras inclinadas.",
        "{count} face(s) of the reported surface were made vertical: at "
        "the angle of the policy they crossed a neighbour or did not "
        "reach the ground.":
            "{count} cara(s) de la superficie del resultado se pusieron "
            "verticales: al ángulo de la política cruzaban a una vecina o "
            "no llegaban al terreno.",
        "on the reported surface {count} base(s) or face(s) carry an "
        "effective normal force in tension; Sarma (1973) asks for the "
        "solution to be physically acceptable.":
            "en la superficie del resultado, {count} base(s) o cara(s) "
            "llevan una fuerza normal efectiva de tracción; Sarma (1973) "
            "pide que la solución sea físicamente aceptable.",
        # v0.1.466 (D451)
        "the factor of the reported surface, {factor:.4g}, is a root of "
        "Kc(F) = kh next to a pole: the least |q| of its faces is {q:.2g}, "
        "under {limit:g}, and its forces reach {ratio:.3g} times the total "
        "vertical load. Such a root can move with the number of wedges and "
        "may not be the branch the published cases follow.":
            "el factor de la superficie del resultado, {factor:.4g}, es una "
            "raíz de Kc(F) = kh junto a un polo: el menor |q| de sus caras es "
            "{q:.2g}, por debajo de {limit:g}, y sus fuerzas llegan a "
            "{ratio:.3g} veces la carga vertical total. Una raíz así puede "
            "moverse con el número de cuñas y puede no ser la rama que siguen "
            "los casos publicados.",
        # v0.1.470 (D452)
        "the factor of the reported surface, {factor:.4g}, also lies "
        "{distance:.2g} % from a pole of Kc: with the pole beside it, it may "
        "be the half of a root and a pole that almost cancel, as a straight "
        "stretch barely bent leaves them. The factor is kept, the largest "
        "root; the next root down is {next:.4g}.":
            "el factor de la superficie del resultado, {factor:.4g}, queda "
            "además a un {distance:.2g} % de un polo de Kc: con el polo de al "
            "lado, puede ser la mitad de una raíz y un polo que casi se "
            "cancelan, como los deja un tramo recto apenas doblado. El factor "
            "se queda, la raíz mayor; la siguiente raíz hacia abajo es "
            "{next:.4g}.",
        # v0.1.471 (D357)
        "the optimised faces would have made the search's objective "
        "({objective}) worse on the reported surface, {kept:.4g} -> "
        "{optimised:.4g}: they minimise the factor of safety. The surface keeps "
        "the faces of the bisector.":
            "las caras optimizadas habrían empeorado el objetivo de la búsqueda "
            "({objective}) en la superficie del resultado, {kept:.4g} -> "
            "{optimised:.4g}: minimizan el factor de seguridad. La superficie "
            "conserva las caras de la bisectriz.",
        "the optimised faces of the reported surface lie on an edge past which "
        "the method has no factor, or a jump (a fold: the largest root meets "
        "the next one and both vanish): its factor is that edge's, found to "
        "{step:g} degrees, and {count} face(s) carry tension there. Sarma "
        "(1973) asks for a physically acceptable solution.":
            "las caras optimizadas de la superficie del resultado quedan en un "
            "borde más allá del cual el método no tiene factor, o salta (un "
            "pliegue: la raíz mayor se encuentra con la siguiente y las dos "
            "desaparecen): su factor es el de ese borde, hallado a {step:g} grados, "
            "y {count} cara(s) quedan en tracción ahí. Sarma (1973) pide una "
            "solución físicamente aceptable.",
        "{count} surface(s) have no factor because their wedges could not "
        "be built (their code says why).":
            "{count} superficie(s) no tienen factor porque no se pudieron "
            "construir sus cuñas (su código dice por qué).",
        "Sarma's method does not compute a rapid drawdown":
            "El método de Sarma no calcula un desembalse rápido",
        "Sarma's method does not take supports, and this surface crosses "
        "one":
            "El método de Sarma no admite soportes, y esta superficie cruza "
            "uno",
        "tensile stress on {count} slice base(s) (error -120)":
            "tracción en la base de {count} dovela(s) (error -120)",
        "m_alpha < {limit} on {count} slice(s)":
            "m_alpha < {limit} en {count} dovela(s)",
        "admissibility checks could not be evaluated ({error_type}: "
        "{error})":
            "no se pudieron evaluar las comprobaciones de admisibilidad "
            "({error_type}: {error})",
        "Rapid drawdown needs a linear effective envelope; material "
        "'{material}' uses '{model}'. A curved envelope cannot be carried "
        "through a procedure that rewrites c and phi on every slice.":
            "El desembalse rápido necesita una envolvente efectiva lineal; el "
            "material «{material}» usa «{model}». Una envolvente curva no se "
            "puede llevar a un procedimiento que reescribe c y φ en cada "
            "dovela.",
        "Material '{material}' is marked undrained but has no R or Kc=1 "
        "envelope defined.":
            "El material «{material}» está marcado como no drenado, pero no "
            "tiene definida ninguna envolvente R ni Kc=1.",
        "Method '{method}' reported {count} base normal forces for {slices} "
        "slices, so the stage-1 consolidation state cannot be recovered. "
        "Without it the procedure would apply no undrained strength at all "
        "and report the drained factor of safety.":
            "El método «{method}» dio {count} fuerzas normales en la base para "
            "{slices} dovelas, así que no se puede recuperar el estado de "
            "consolidación de la etapa 1. Sin él, el procedimiento no "
            "aplicaría ninguna resistencia sin drenaje y daría el factor de "
            "seguridad drenado.",
        "Method '{method}' reported {count} base normal forces for {slices} "
        "slices, so the drained cap cannot be evaluated on all of them.":
            "El método «{method}» dio {count} fuerzas normales en la base para "
            "{slices} dovelas, así que el tope drenado no se puede evaluar en "
            "todas.",
        "Unknown drawdown procedure: {procedure}":
            "Procedimiento de desembalse desconocido: {procedure}",
        "The slip surface could not be sliced at the initial level":
            "La superficie de rotura no se pudo dividir en dovelas en el nivel "
            "inicial",
        "The slip surface could not be sliced at the drawn-down level":
            "La superficie de rotura no se pudo dividir en dovelas en el nivel "
            "de desembalse",
        "Stage 1 did not produce a usable factor of safety":
            "La etapa 1 no dio un factor de seguridad utilizable",
        "Stage 1 factor of safety is {factor:.3f} < 1: the slope is not "
        "stable with the reservoir full, and the rapid-drawdown procedure "
        "does not apply to it":
            "El factor de seguridad de la etapa 1 es {factor:.3f} < 1: el talud "
            "no es estable con el embalse lleno, y el procedimiento de "
            "desembalse rápido no se le aplica",
        "Stage {stage} produced no factor of safety: {why}":
            "La etapa {stage} no dio factor de seguridad: {why}",
        "Stage {stage} (drained cap, pass {cap_pass}) produced no factor of "
        "safety: {why}":
            "La etapa {stage} (tope drenado, pasada {cap_pass}) no dio factor "
            "de seguridad: {why}",
        "Stage {stage} returned an unconverged factor of safety (F = "
        "{factor:.3f}, not a solution): {why}":
            "La etapa {stage} devolvió un factor de seguridad no convergido "
            "(F = {factor:.3f}, no es una solución): {why}",
        "Stage 1 (full reservoir): {why}":
            "Etapa 1 (embalse lleno): {why}",
        "declared inadmissible by its own method":
            "declarada inadmisible por su propio método",
        "no reason given":
            "sin motivo",
        # v0.1.334 (D314) — the DXF import's messages, one entry per code of
        # ``ogr_core.dxf.messages`` ("No geometry was assigned to any layer."
        # already had one, as the panel's advice), and the titles of the
        # kinds of problem
        "The external boundary has fewer than three vertices.":
            "El contorno exterior tiene menos de tres vértices.",
        "The external boundary was open by {gap:.3f} units and has been "
        "closed with a straight segment; check the result.":
            "El contorno exterior estaba abierto {gap:.3f} unidades y se ha "
            "cerrado con un segmento recto; revisa el resultado.",
        "No layer was assigned to the external boundary; the model cannot "
        "define regions without one.":
            "Ninguna capa se ha asignado al contorno exterior; sin él, el "
            "modelo no puede definir regiones.",
        "{count} external boundaries were found; the largest will be used "
        "and the rest ignored.":
            "Se han encontrado {count} contornos exteriores; se usará el mayor "
            "y se ignorará el resto.",
        # OGR Core 0.2.35 (D520) -- the region does close: the end is
        # extended
        "A material boundary end does not reach any other boundary: if it "
        "is inside the model, it will be extended in a straight line to the "
        "external boundary.":
            "Un extremo de un contorno de material no llega a ningún otro "
            "contorno: si está dentro del modelo, se prolongará en línea recta "
            "hasta el contorno exterior.",
        "Regions could not be built: {error}":
            "No se pudieron construir las regiones: {error}",
        "The region areas ({regions:.2f}) do not add up to the external "
        "boundary ({external:.2f}): at least one region did not close.":
            "Las áreas de las regiones ({regions:.2f}) no suman la del "
            "contorno exterior ({external:.2f}): al menos una región no se "
            "cerró.",
        "Could not read the DXF file: {error}":
            "No se pudo leer el archivo DXF: {error}",
        "The 'ezdxf' package is required to import DXF files.":
            "Para importar archivos DXF hace falta el paquete «ezdxf».",
        "No layer has been assigned a geometry type. Use the table to say "
        "what each layer represents.":
            "Ninguna capa tiene asignado un tipo de geometría. Usa la tabla "
            "para decir qué representa cada capa.",
        "No geometry":
            "Sin geometría",
        "External boundary without an area":
            "Contorno exterior sin área",
        "Open external boundary":
            "Contorno exterior abierto",
        "No external boundary":
            "Sin contorno exterior",
        "Several external boundaries":
            "Varios contornos exteriores",
        "Loose end":
            "Extremo suelto",
        "Regions not built":
            "Regiones sin construir",
        "The areas do not match":
            "Las áreas no cuadran",
        # v0.1.336 (D142b) — Scale and Rotate Boundary by clicks
        "Scale Boundary: click a boundary, then the pivot, Esc to exit":
            "Escalar contorno: pulsa un contorno y después el pivote, Esc para "
            "salir",
        "Rotate Boundary: click a boundary, then the pivot, Esc to exit":
            "Rotar contorno: pulsa un contorno y después el pivote, Esc para "
            "salir",
        "Click a boundary first, then the pivot.":
            "Pulsa primero un contorno y después el pivote.",
        "Now click the pivot, Esc to choose another boundary.":
            "Ahora pulsa el pivote; Esc para elegir otro contorno.",
        "<i>The pivot is the point clicked on the canvas; type another one "
        "here if you need to.</i>":
            "<i>El pivote es el punto pulsado en el lienzo; escribe otro aquí "
            "si lo necesitas.</i>",
        # v0.1.337 — the annotation layer in the DXF export
        "Labels (title, factor of safety)":
            "Etiquetas (título, factor de seguridad)",
        "Annotation layer":
            "Capa de anotaciones",
        "The lines, texts, dimensions, axes and images drawn with the Tools "
        "menu, on the OGR_X_DRAWING layer: dimensions as real CAD dimensions, "
        "measured in the drawing's unit.":
            "Las líneas, textos, cotas, ejes e imágenes dibujados con el menú "
            "Herramientas, en la capa OGR_X_DRAWING: las cotas como cotas de "
            "CAD, medidas en la unidad del dibujo.",
        # v0.1.347 (D335) — the analysis notes about the model and the project rules
        'The search converts each circle into {n_vert:d} vertices, which is '
        '{segments:d} straight segments, and the analysis uses {n_slices:d} '
        'slices. Every vertex is a mandatory slice boundary, so a surface '
        'with more segments than slices is refused whole: this run would '
        'return no surfaces at all. Raise the number of slices to at least '
        '{segments:d}, or lower the vertices.':
            'La búsqueda convierte cada círculo en {n_vert:d} vértices, que '
            'son {segments:d} segmentos rectos, y el análisis usa '
            '{n_slices:d} dovelas. Cada vértice es un borde obligado de '
            'dovela, así que una superficie con más segmentos que dovelas se '
            'rechaza entera: este cálculo no devolvería ninguna superficie. '
            'Sube el número de dovelas al menos a {segments:d}, o baja los '
            'vértices.',
        'Maximum slice base angle is set to {limit:g} deg, which does not '
        'raise the ceiling on the base of a slice — it removes it. This '
        'model draws {n} weak layers, and no surface a weak layer clips will '
        'be discarded for the steepness of its base, however close to '
        'vertical the drop at the end of a layer leaves it. Any value '
        'strictly between 0 and 90 applies the ceiling.':
            'El ángulo máximo de base de dovela vale {limit:g}°, lo que no '
            'afloja el tope de la base de una dovela: lo quita. Este modelo '
            'tiene {n} capas débiles, y ninguna superficie que recorte una '
            'capa débil se descartará por lo empinado de su base, por cerca '
            'de la vertical que la deje el escalón del final de una capa. '
            'Cualquier valor estrictamente entre 0 y 90 aplica el tope.',
        'Maximum slice base angle is set to {limit:g} deg, which does not '
        'raise the ceiling on the base of a slice — it removes it. This '
        'model draws 1 weak layer, and no surface a weak layer clips will be '
        'discarded for the steepness of its base, however close to vertical '
        'the drop at the end of a layer leaves it. Any value strictly '
        'between 0 and 90 applies the ceiling.':
            'El ángulo máximo de base de dovela vale {limit:g}°, lo que no '
            'afloja el tope de la base de una dovela: lo quita. Este modelo '
            'tiene 1 capa débil, y ninguna superficie que recorte una capa '
            'débil se descartará por lo empinado de su base, por cerca de la '
            'vertical que la deje el escalón del final de una capa. '
            'Cualquier valor estrictamente entre 0 y 90 aplica el tope.',
        'No weak layer is drawn in this model, so the Maximum base angle '
        'setting ({limit:g} deg) reached nothing: it applies only to '
        'surfaces a weak layer has clipped. {clause}':
            'Este modelo no tiene ninguna capa débil, así que el ajuste '
            'Ángulo máximo de base ({limit:g}°) no alcanzó a nada: solo se '
            'aplica a las superficies que ha recortado una capa débil. '
            '{clause}',
        'This model draws {n} weak layers, so the Maximum base angle setting '
        '({limit:g} deg) reaches the surfaces they clip and nothing else. '
        '{clause} {governs}':
            'Este modelo tiene {n} capas débiles, así que el ajuste Ángulo '
            'máximo de base ({limit:g}°) alcanza a las superficies que '
            'recortan y a nada más. {clause} {governs}',
        'This model draws 1 weak layer, so the Maximum base angle setting '
        '({limit:g} deg) reaches the surfaces they clip and nothing else. '
        '{clause} {governs}':
            'Este modelo tiene 1 capa débil, así que el ajuste Ángulo máximo '
            'de base ({limit:g}°) alcanza a las superficies que recortan y a '
            'nada más. {clause} {governs}',
        'On a weak-layer clip in purely cohesive material the {ceiling:.1f} '
        'deg ceiling therefore governs, and the {limit:g} deg set here never '
        'applies.':
            'En un recorte de capa débil en material puramente cohesivo '
            'manda, por tanto, el tope de {ceiling:.1f}°, y los {limit:g}° '
            'puestos aquí no se aplican nunca.',
        'A surface no weak layer clips therefore has no ceiling on the '
        'inclination of its base at all in this run.':
            'Una superficie que no recorta ninguna capa débil no tiene, por '
            'tanto, ningún tope a la inclinación de su base en este cálculo.',
        'On a weak-layer clip the {limit:g} deg set here is therefore the '
        'tighter of the two, and {ceiling:.1f} deg governs everywhere else.':
            'En un recorte de capa débil los {limit:g}° puestos aquí son, '
            'por tanto, el más estricto de los dos topes, y en todo lo demás '
            'manda el de {ceiling:.1f}°.',
        'This model draws {drawn} Block Search objects, so the trial '
        'surfaces are built from them and the Implicit Region Bands setting '
        '— {bands} here — configures nothing. That count only divides the '
        'region OGR falls back to when no Block Search object is drawn.':
            'Este modelo tiene {drawn} objetos de búsqueda por bloques, así '
            'que las superficies de tanteo se construyen con ellos y el '
            'ajuste Bandas de la región implícita — {bands} aquí — no '
            'configura nada. Ese número solo divide la región que OGR usa '
            'cuando no hay ningún objeto de búsqueda por bloques dibujado.',
        'This model draws 1 Block Search object, so the trial surfaces are '
        'built from it and the Implicit Region Bands setting — {bands} here '
        '— configures nothing. That count only divides the region OGR falls '
        'back to when no Block Search object is drawn.':
            'Este modelo tiene 1 objeto de búsqueda por bloques, así que las '
            'superficies de tanteo se construyen con él y el ajuste Bandas '
            'de la región implícita — {bands} aquí — no configura nada. Ese '
            'número solo divide la región que OGR usa cuando no hay ningún '
            'objeto de búsqueda por bloques dibujado.',
        'Multiple Groups is on, but no Block Search object is drawn, so '
        'there are no Group IDs to split the search by: the setting does '
        'nothing here.':
            'Grupos múltiples está activado, pero no hay ningún objeto de '
            'búsqueda por bloques dibujado, así que no hay identificadores '
            'de grupo por los que dividir la búsqueda: aquí el ajuste no '
            'hace nada.',
        'No Block Search object is drawn, so the sampling region is chosen '
        'by the program and not by the model: a box over the slope face '
        'tiled into {bands} vertical band(s) (Implicit Region Bands), one '
        'random vertex in each. The reference requires at least one Block '
        'Search object (window, line, point or polyline); draw one to search '
        'where the model says the slip surface can run.':
            'No hay ningún objeto de búsqueda por bloques dibujado, así que '
            'la región de muestreo la elige el programa y no el modelo: una '
            'caja sobre la cara del talud partida en {bands} banda(s) '
            'vertical(es) (Bandas de la región implícita), con un vértice '
            'aleatorio en cada una. La referencia exige al menos un objeto '
            'de búsqueda por bloques (ventana, línea, punto o polilínea); '
            'dibuja uno para buscar por donde el modelo dice que puede pasar '
            'la superficie de rotura.',
        'Multiple Groups is on, but every Block Search object has Group ID '
        '{group_id}: that is one group, and the search is the same as with '
        'the setting off. Give the objects different Group IDs to search '
        'them separately.':
            'Grupos múltiples está activado, pero todos los objetos de '
            'búsqueda por bloques tienen el identificador de grupo '
            '{group_id}: eso es un grupo, y la búsqueda es la misma que con '
            'el ajuste desactivado. Da identificadores distintos a los '
            'objetos para buscarlos por separado.',
        'The Failure Direction is set to Left to Right, which puts the crest '
        'on the left, but the ground surface is higher on the right (y = '
        '{y_left:g} at the left end against y = {y_right:g} at the right '
        'end). Tension-crack water thrust, support force direction and the '
        'Path Search starting face all read this setting, and the surfaces '
        'that slide against it are NOT discarded while it contradicts the '
        'ground.':
            'La dirección de rotura es de izquierda a derecha, lo que pone '
            'la coronación a la izquierda, pero el terreno está más alto a '
            'la derecha (y = {y_left:g} en el extremo izquierdo frente a y = '
            '{y_right:g} en el derecho). El empuje del agua en la grieta de '
            'tracción, el sentido de la fuerza de los soportes y la cara de '
            'partida de la búsqueda por caminos leen este ajuste, y mientras '
            'contradiga al terreno NO se descartan las superficies que '
            'deslizan en contra de él.',
        'The Failure Direction is set to Right to Left, which puts the crest '
        'on the right, but the ground surface is higher on the left (y = '
        '{y_left:g} at the left end against y = {y_right:g} at the right '
        'end). Tension-crack water thrust, support force direction and the '
        'Path Search starting face all read this setting, and the surfaces '
        'that slide against it are NOT discarded while it contradicts the '
        'ground.':
            'La dirección de rotura es de derecha a izquierda, lo que pone '
            'la coronación a la derecha, pero el terreno está más alto a la '
            'izquierda (y = {y_left:g} en el extremo izquierdo frente a y = '
            '{y_right:g} en el derecho). El empuje del agua en la grieta de '
            'tracción, el sentido de la fuerza de los soportes y la cara de '
            'partida de la búsqueda por caminos leen este ajuste, y mientras '
            'contradiga al terreno NO se descartan las superficies que '
            'deslizan en contra de él.',
        'This search steers from one candidate surface to the next, so a '
        'focus object narrows the path it walks as well as the answer it '
        'returns. A narrow focus can leave it with NO surface at all even '
        'when surfaces satisfying the focus exist; that is a limit of the '
        'search, not a statement about the slope. A Grid, Path or Block '
        'Search reaches a tightly focused region more reliably.':
            'Esta búsqueda pasa de una superficie candidata a la siguiente, '
            'así que un objeto de foco estrecha tanto el camino que recorre '
            'como la respuesta que devuelve. Un foco estrecho puede dejarla '
            'SIN ninguna superficie aunque existan superficies que cumplan '
            'el foco; eso es un límite de la búsqueda, no una afirmación '
            'sobre el talud. Una búsqueda por rejilla, por caminos o por '
            'bloques llega con más seguridad a una región muy enfocada.',
        'The support force is set to act at the centroid of its pressure '
        'diagram. Only the four methods with a moment equation — Ordinary, '
        'Bishop, Spencer and GLE — can tell that apart from acting at the '
        'slip surface.':
            'La fuerza del soporte está puesta en el centroide de su '
            'diagrama de presiones. Solo los cuatro métodos con ecuación de '
            'momentos — Ordinario, Bishop, Spencer y GLE — distinguen eso de '
            'actuar en la superficie de rotura.',
        'The support force is set to act at the centroid of its pressure '
        'diagram, and {methods} cannot tell that from acting at the slip '
        'surface: moving a force leaves a couple, and a couple has nowhere '
        'to go in a method that writes force equilibrium alone. The four '
        'methods with a moment equation — Ordinary, Bishop, Spencer and GLE '
        '— do honour it.':
            'La fuerza del soporte está puesta en el centroide de su '
            'diagrama de presiones, y {methods} no distingue eso de actuar '
            'en la superficie de rotura: mover una fuerza deja un par, y un '
            'par no tiene dónde ir en un método que solo escribe el '
            'equilibrio de fuerzas. Los cuatro métodos con ecuación de '
            'momentos — Ordinario, Bishop, Spencer y GLE — sí lo respetan.',
        "The shaft of support '{name}' is not narrower than its helices, so "
        'the plates have no bearing area and the anchor carries nothing in '
        'pullout.':
            'El fuste del soporte «{name}» no es más estrecho que sus '
            'hélices, así que las placas no tienen área de apoyo y el '
            'anclaje no resiste nada al arrancamiento.',
        "The {n:d} helices of support '{name}' do not fit at {spacing:.2f} "
        'm: the spacing used is {used:.2f} m, the anchor length divided by '
        'the number of gaps.':
            'Las {n:d} hélices del soporte «{name}» no caben a {spacing:.2f} '
            'm: la separación usada es {used:.2f} m, la longitud del anclaje '
            'dividida entre el número de huecos.',
        "The helix spacing of support '{name}' is {ratio:.2f} times the "
        'average helix diameter. Design guides recommend 5 to 12.':
            'La separación de hélices del soporte «{name}» es {ratio:.2f} '
            'veces el diámetro medio de hélice. Las guías de diseño '
            'recomiendan de 5 a 12.',
        # v0.1.629 (spec 013, RF-6)
        "The plates of the helical anchor '{name}' are computed with the "
        'whole vertical stress. In sand, deeper than some 5 diameters, that '
        'gives more than the load tests measure. Properties > Define Support '
        'can cap it at 2 diameters.':
            'Las placas del anclaje helicoidal «{name}» se calculan con toda '
            'la tensión vertical. En arena, a más de unos 5 diámetros de '
            'profundidad, eso da más de lo que miden los ensayos. En '
            'Propiedades > Definir soporte se puede poner el tope a 2 '
            'diámetros.',
        'This model has water standing over the ground, and the '
        'prescribed-inclination methods (Lowe-Karafiath, Corps of Engineers '
        '#1 and #2) are set to TOTAL inter-slice forces. That is the '
        'convention the published values of these methods are in, but it '
        'does not hold where water stands on the slope: the factor of safety '
        'then depends on the depth of the water, the force balance can fail '
        'to close, and it can also close on a root that is not a factor of '
        'safety at all — measured on a fully submerged slope, the search '
        'returned 0.20 where every other method gives 1.61. Treat these '
        "three methods' numbers on this model as unreliable. Use buoyant "
        'unit weights with no water surface (Duncan and Wright 2005), or set '
        'Interslice forces = Effective in Project Settings.':
            'Este modelo tiene agua sobre el terreno, y los métodos de '
            'inclinación prescrita (Lowe-Karafiath, Cuerpo de Ingenieros n.º '
            '1 y n.º 2) usan fuerzas entre dovelas TOTALES. Es el convenio '
            'en que están los valores publicados de estos métodos, pero no '
            'se sostiene donde hay agua sobre el talud: el factor de '
            'seguridad pasa a depender de la profundidad del agua, el '
            'equilibrio de fuerzas puede no cerrar, y también puede cerrar '
            'en una raíz que no es un factor de seguridad — medido en un '
            'talud sumergido, la búsqueda devolvió 0.20 donde todos los '
            'demás métodos dan 1.61. Considera poco fiables los números de '
            'estos tres métodos en este modelo. Usa pesos específicos '
            'sumergidos sin superficie de agua (Duncan y Wright 2005), o pon '
            'Fuerzas entre dovelas = Efectivas en Ajustes de proyecto.',
        'The m-alpha check is off, so nothing else caps how steeply a base '
        'may run.':
            'La comprobación de m-alfa está desactivada, así que nada más '
            'limita lo empinada que puede ser una base.',
        'The m-alpha check is on, and where phi = 0 its {m_alpha_limit:g} '
        'limit is a bare ceiling of {ceiling:.1f} deg on every surface it '
        'screens ({named}).':
            'La comprobación de m-alfa está activada, y donde phi = 0 su '
            'límite de {m_alpha_limit:g} es un tope puro de {ceiling:.1f}° '
            'en todas las superficies que criba ({named}).',
        'The m-alpha check is on, and where phi = 0 its {m_alpha_limit:g} '
        'limit is a bare ceiling of {ceiling:.1f} deg on every surface it '
        'screens ({named}). It does not screen {methods}.':
            'La comprobación de m-alfa está activada, y donde phi = 0 su '
            'límite de {m_alpha_limit:g} es un tope puro de {ceiling:.1f}° '
            'en todas las superficies que criba ({named}). No criba '
            '{methods}.',
        'The m-alpha check is on, but no method in this run is screened by '
        'it ({methods}), so it caps nothing here.':
            'La comprobación de m-alfa está activada, pero no criba ninguno '
            'de los métodos de este cálculo ({methods}), así que aquí no '
            'limita nada.',
        'Maximum iterations is set to {value}, and for Spencer and '
        'GLE/Morgenstern-Price that bounds the outer search for the '
        'inter-slice inclination alone. The fixed point those two methods '
        'solve inside every sample of that search keeps its own budget of '
        '{passes} passes, which this setting raises only once it is above '
        '{passes}; at or below that the inner iteration is untouched. The '
        'methods that iterate on the factor of safety directly — Bishop and '
        'both Janbu — do take the value as written.':
            'Iteraciones máximas vale {value}, y para Spencer y '
            'GLE/Morgenstern-Price eso acota solo la búsqueda exterior de la '
            'inclinación entre dovelas. El punto fijo que esos dos métodos '
            'resuelven dentro de cada muestra de esa búsqueda conserva su '
            'propio presupuesto de {passes} pasadas, que este ajuste solo '
            'sube cuando pasa de {passes}; a partir de ahí hacia abajo la '
            'iteración interior no cambia. Los métodos que iteran '
            'directamente sobre el factor de seguridad — Bishop y los dos '
            'Janbu — sí toman el valor tal cual.',
        'Maximum iterations is set to {value}, so for Spencer and '
        'GLE/Morgenstern-Price it now bounds two loops and not one: the '
        'outer search for the inter-slice inclination, and the fixed point '
        'solved inside every sample of it, whose budget rises from {passes} '
        'passes to {budget}. The extra room changes an answer only where a '
        'branch was being cut off while it was still converging, which takes '
        'a convergence tolerance far tighter than the default one.':
            'Iteraciones máximas vale {value}, así que para Spencer y '
            'GLE/Morgenstern-Price acota ahora dos bucles y no uno: la '
            'búsqueda exterior de la inclinación entre dovelas y el punto '
            'fijo que se resuelve dentro de cada muestra suya, cuyo '
            'presupuesto sube de {passes} pasadas a {budget}. El margen '
            'añadido solo cambia una respuesta donde una rama se cortaba '
            'cuando aún convergía, y eso pide una tolerancia de convergencia '
            'mucho más estricta que la de serie.',
        'Optimize Surfaces is set to optimise ALL surfaces, so the '
        'alteration runs once per surface the search generates rather than '
        'once on the critical one. The answer is the same kind of answer; '
        'the run takes far longer.':
            'Optimizar superficies está configurado para optimizar TODAS las '
            'superficies, así que la alteración se ejecuta una vez por cada '
            'superficie que genera la búsqueda, y no una vez sobre la '
            'crítica. La respuesta es del mismo tipo; el cálculo tarda mucho '
            'más.',
        'Optimize Surfaces is set to optimise ALL surfaces, so the random '
        'walk runs once per surface the search generates rather than once on '
        'the critical one. The answer is the same kind of answer; the run '
        'takes far longer.':
            'Optimizar superficies está configurado para optimizar TODAS las '
            'superficies, así que el paseo aleatorio se ejecuta una vez por '
            'cada superficie que genera la búsqueda, y no una vez sobre la '
            'crítica. La respuesta es del mismo tipo; el cálculo tarda mucho '
            'más.',
        'Optimize Surfaces applies to non-circular surfaces, which are the '
        'ones with vertices to move; this project searches with '
        "'{search_method}'. The setting was ignored.":
            'Optimizar superficies se aplica a las superficies no '
            'circulares, que son las que tienen vértices que mover; este '
            'proyecto busca con «{search_method}». El ajuste se ignoró.',
        '{n} piles are more than {tolerance:.3g}° off vertical (up to '
        '{tilt:.1f}°). Ito and Matsui (1975) derive the pressure for a '
        'vertical row, so the force is integrated ALONG THE SHAFT rather '
        'than over depth. The theory does not say which is right, and '
        'projecting one onto the other here would be this program deciding.':
            '{n} pilotes están más de {tolerance:.3g}° fuera de la vertical '
            '(hasta {tilt:.1f}°). Ito y Matsui (1975) deducen la presión '
            'para una fila vertical, así que la fuerza se integra A LO LARGO '
            'DEL FUSTE y no en profundidad. La teoría no dice cuál es la '
            'correcta, y proyectar una sobre la otra aquí sería que el '
            'programa decidiera.',
        '1 pile is more than {tolerance:.3g}° off vertical (up to '
        '{tilt:.1f}°). Ito and Matsui (1975) derive the pressure for a '
        'vertical row, so the force is integrated ALONG THE SHAFT rather '
        'than over depth. The theory does not say which is right, and '
        'projecting one onto the other here would be this program deciding.':
            '1 pilote está más de {tolerance:.3g}° fuera de la vertical '
            '(hasta {tilt:.1f}°). Ito y Matsui (1975) deducen la presión '
            'para una fila vertical, así que la fuerza se integra A LO LARGO '
            'DEL FUSTE y no en profundidad. La teoría no dice cuál es la '
            'correcta, y proyectar una sobre la otra aquí sería que el '
            'programa decidiera.',
        'The Ito-Matsui pressure comes out negative over part of the pile, '
        'near the surface, where the cohesion terms outweigh the overburden: '
        'the theory is saying no plastic pressure develops there. It is '
        'integrated as published, so that stretch reduces the total instead '
        'of being quietly set to zero.':
            'La presión de Ito y Matsui sale negativa en una parte del '
            'pilote, cerca de la superficie, donde los términos de cohesión '
            'pesan más que el peso de tierras: la teoría dice que ahí no se '
            'desarrolla presión plástica. Se integra tal como está '
            'publicada, así que ese tramo resta del total en vez de ponerse '
            'a cero sin decirlo.',
        'The pile diameter ({diameter:.3g}) is not smaller than the '
        'out-of-plane spacing ({spacing:.3g}), so there is no opening '
        'between piles. Ito and Matsui (1975) describe soil squeezing '
        'THROUGH that opening and their equation diverges when it closes, so '
        'the row applies no force at all. A continuous barrier is a wall, '
        'not a pile row.':
            'El diámetro del pilote ({diameter:.3g}) no es menor que la '
            'separación fuera del plano ({spacing:.3g}), así que no queda '
            'hueco entre pilotes. Ito y Matsui (1975) describen el suelo que '
            'se cuela A TRAVÉS de ese hueco, y su ecuación diverge cuando se '
            'cierra, así que la fila no aplica ninguna fuerza. Una barrera '
            'continua es un muro, no una fila de pilotes.',
        'It could not be checked whether the Ito-Matsui pressure goes '
        'negative near the surface ({error}: {detail}).':
            'No se pudo comprobar si la presión de Ito y Matsui se hace '
            'negativa cerca de la superficie ({error}: {detail}).',
        'It could not be checked whether there is pore pressure along an '
        'Ito-Matsui pile ({error}: {detail}).':
            'No se pudo comprobar si hay presión intersticial a lo largo de '
            'un pilote de Ito y Matsui ({error}: {detail}).',
        'There is pore pressure along an Ito-Matsui pile. The published '
        'equation is written on the total overburden because there is no '
        'water anywhere in the paper it comes from; with effective strength '
        'parameters this program feeds it the EFFECTIVE vertical stress, '
        'which is the consistent reading and the conservative one. The '
        'theory itself is silent.':
            'Hay presión intersticial a lo largo de un pilote de Ito y '
            'Matsui. La ecuación publicada está escrita sobre la tensión '
            'vertical total porque en el artículo del que sale no hay agua '
            'en ningún sitio; con parámetros de resistencia efectivos este '
            'programa le da la tensión vertical EFECTIVA, que es la lectura '
            'coherente y la conservadora. La teoría misma no dice nada.',
        'The Particle Swarm search is reporting several minima with Optimize '
        'Surfaces OFF. It is then looking for LOCAL minima, and the lowest '
        'of them need not be the global minimum of the slope.':
            'La búsqueda por enjambre de partículas está dando varios '
            'mínimos con Optimizar superficies DESACTIVADO. Así busca '
            'mínimos LOCALES, y el menor de ellos no tiene por qué ser el '
            'mínimo global del talud.',
        'A seismic analysis mode is on, so the critical surface is the one '
        'with the lowest critical seismic coefficient. The probabilistic and '
        'sensitivity statistics are taken on the factor of safety OF THAT '
        'SURFACE, which is not the lowest factor of safety of the sample.':
            'Hay un modo de análisis sísmico activado, así que la superficie '
            'crítica es la de menor coeficiente sísmico crítico. La '
            'estadística probabilística y la de sensibilidad se toman sobre '
            'el factor de seguridad DE ESA SUPERFICIE, que no es el menor '
            'factor de seguridad de la muestra.',
        'One set of Slope Limits, [{inner_lo:g}, {inner_hi:g}], lies inside '
        'the other, [{outer_lo:g}, {outer_hi:g}]. The two sets are the '
        'ranges where the ends of a surface may daylight, so the inner one '
        'admits no end the outer one does not: as a filter it does nothing.':
            'Uno de los dos juegos de límites del talud, [{inner_lo:g}, '
            '{inner_hi:g}], queda dentro del otro, [{outer_lo:g}, '
            '{outer_hi:g}]. Los dos juegos son los tramos donde pueden '
            'aflorar los extremos de una superficie, así que el interior no '
            'admite ningún extremo que el exterior no admita: como filtro no '
            'hace nada.',
        'One set of Slope Limits, [{inner_lo:g}, {inner_hi:g}], lies inside '
        'the other, [{outer_lo:g}, {outer_hi:g}]. The two sets are the '
        'ranges where the ends of a surface may daylight, so the inner one '
        'admits no end the outer one does not: as a filter it does nothing. '
        'A Path Search still starts its surfaces in the set nearer the toe, '
        'so there it can change where they begin.':
            'Uno de los dos juegos de límites del talud, [{inner_lo:g}, '
            '{inner_hi:g}], queda dentro del otro, [{outer_lo:g}, '
            '{outer_hi:g}]. Los dos juegos son los tramos donde pueden '
            'aflorar los extremos de una superficie, así que el interior no '
            'admite ningún extremo que el exterior no admita: como filtro no '
            'hace nada. Una búsqueda por caminos sigue empezando sus '
            'superficies en el juego más cercano al pie, así que ahí sí '
            'puede cambiar dónde empiezan.',
        'The second set of Slope Limits has only one side set, so it '
        'describes no window and was ignored. Set both the left and the '
        'right limit, or clear them both.':
            'El segundo juego de límites del talud solo tiene un lado, así '
            'que no describe ninguna ventana y se ignoró. Pon los dos '
            'límites, el izquierdo y el derecho, o quita los dos.',
        'A second set of Slope Limits is defined but the first is automatic, '
        'and the second set is meant to be added to the first, not to '
        'replace it. It was ignored; set the first set as well.':
            'Hay un segundo juego de límites del talud, pero el primero es '
            'automático, y el segundo está para sumarse al primero, no para '
            'sustituirlo. Se ignoró; pon también el primero.',
        'Slope Search derives its entry and exit window from the ground '
        'profile, so the Slope Limits you set did not steer where it looked. '
        'They were still applied as a filter, as they are for every search.':
            'La búsqueda de talud saca su ventana de entrada y de salida del '
            'perfil del terreno, así que los límites del talud que pusiste '
            'no guiaron dónde buscó. Se aplicaron igualmente como filtro, '
            'como en todas las búsquedas.',
        'Accelerate convergence (Steffensen) is on, and not one of the '
        'methods this run uses has an iteration it can accelerate, so the '
        'setting reached nothing and the results are the same as they would '
        'be with it off. The methods that ran are {methods}. Aitken '
        'extrapolation speeds up a fixed point on the factor of safety, and '
        'only Bishop simplified (on circular surfaces) and both Janbu solve '
        'one. Spencer and GLE/Morgenstern-Price solve for the factor and the '
        'inter-slice force together, and extrapolating the factor alone '
        'leaves the force behind. Lowe-Karafiath and Corps of Engineers #1 '
        'and #2 iterate on the factor but are not wired to it. '
        'Ordinary/Fellenius has no iteration at all.':
            'Acelerar convergencia (Steffensen) está activado, y ninguno de '
            'los métodos de este cálculo tiene una iteración que acelerar, '
            'así que el ajuste no llegó a nada y los resultados son los '
            'mismos que sin él. Los métodos calculados son {methods}. La '
            'extrapolación de Aitken acelera un punto fijo sobre el factor '
            'de seguridad, y solo Bishop simplificado (en superficies '
            'circulares) y los dos Janbu resuelven uno. Spencer y '
            'GLE/Morgenstern-Price resuelven a la vez el factor y la fuerza '
            'entre dovelas, y extrapolar solo el factor deja atrás la '
            'fuerza. Lowe-Karafiath y Cuerpo de Ingenieros n.º 1 y n.º 2 '
            'iteran sobre el factor pero no están conectados al ajuste. '
            'Ordinario/Fellenius no itera.',
        'Accelerate convergence (Steffensen) is on, and not one of the '
        'methods this run uses has an iteration it can accelerate, so the '
        'setting reached nothing and the results are the same as they would '
        'be with it off. The methods that ran are {methods}. Bishop '
        'simplified is in this run and does accelerate, but only on its '
        'circular branch, and this search returns polylines. Aitken '
        'extrapolation speeds up a fixed point on the factor of safety, and '
        'only Bishop simplified (on circular surfaces) and both Janbu solve '
        'one. Spencer and GLE/Morgenstern-Price solve for the factor and the '
        'inter-slice force together, and extrapolating the factor alone '
        'leaves the force behind. Lowe-Karafiath and Corps of Engineers #1 '
        'and #2 iterate on the factor but are not wired to it. '
        'Ordinary/Fellenius has no iteration at all.':
            'Acelerar convergencia (Steffensen) está activado, y ninguno de '
            'los métodos de este cálculo tiene una iteración que acelerar, '
            'así que el ajuste no llegó a nada y los resultados son los '
            'mismos que sin él. Los métodos calculados son {methods}. Bishop '
            'simplificado está en este cálculo y sí acelera, pero solo en su '
            'rama circular, y esta búsqueda devuelve polilíneas. La '
            'extrapolación de Aitken acelera un punto fijo sobre el factor '
            'de seguridad, y solo Bishop simplificado (en superficies '
            'circulares) y los dos Janbu resuelven uno. Spencer y '
            'GLE/Morgenstern-Price resuelven a la vez el factor y la fuerza '
            'entre dovelas, y extrapolar solo el factor deja atrás la '
            'fuerza. Lowe-Karafiath y Cuerpo de Ingenieros n.º 1 y n.º 2 '
            'iteran sobre el factor pero no están conectados al ajuste. '
            'Ordinario/Fellenius no itera.',
        "{n} supports of class '{cls}' name no property set and the project "
        "defines {n_sets} sets of that class ({sets}). The first, '{first}', "
        'is used. Assign each support its set in Support Properties if that '
        'is not the one meant.':
            '{n} soportes de la clase «{cls}» sin juego de propiedades, y el '
            'proyecto define {n_sets} juegos de esa clase ({sets}). Se usa '
            'el primero, «{first}». Asigna a cada soporte su juego en '
            'Propiedades del soporte si no es ese el que querías.',
        "1 support of class '{cls}' name no property set and the project "
        "defines {n_sets} sets of that class ({sets}). The first, '{first}', "
        'is used. Assign each support its set in Support Properties if that '
        'is not the one meant.':
            '1 soporte de la clase «{cls}» sin juego de propiedades, y el '
            'proyecto define {n_sets} juegos de esa clase ({sets}). Se usa '
            'el primero, «{first}». Asigna a cada soporte su juego en '
            'Propiedades del soporte si no es ese el que querías.',
        "Support '{name}' ({type_name}) has about {percent:.0f} % of its "
        'length and {hit_plates} of its {n_plates} plates in {materials}, '
        'whose strength is not finite (Infinite Strength): the soil around '
        'it is read as zero there. Rigid bedrock is a modelling device, not '
        'a promise that a support cannot be pulled out of it, and letting '
        'the infinity through would drop its pull-out or bearing from the '
        'minimum.':
            'El soporte «{name}» ({type_name}) tiene cerca del {percent:.0f} '
            '% de su longitud y {hit_plates} de sus {n_plates} placas en '
            '{materials}, cuya resistencia no es finita (resistencia '
            'infinita): ahí el suelo que lo rodea se lee como nulo. La roca '
            'rígida es un recurso de modelado, no la promesa de que un '
            'soporte no pueda arrancarse de ella, y dejar pasar el infinito '
            'sacaría su arrancamiento o su apoyo del mínimo.',
        "Support '{name}' ({type_name}) has about {percent:.0f} % of its "
        'length in {materials}, whose strength is not finite (Infinite '
        'Strength): the soil around it is read as zero there. Rigid bedrock '
        'is a modelling device, not a promise that a support cannot be '
        'pulled out of it, and letting the infinity through would drop its '
        'pull-out or bearing from the minimum.':
            'El soporte «{name}» ({type_name}) tiene cerca del {percent:.0f} '
            '% de su longitud en {materials}, cuya resistencia no es finita '
            '(resistencia infinita): ahí el suelo que lo rodea se lee como '
            'nulo. La roca rígida es un recurso de modelado, no la promesa '
            'de que un soporte no pueda arrancarse de ella, y dejar pasar el '
            'infinito sacaría su arrancamiento o su apoyo del mínimo.',
        "Support '{name}' ({type_name}) has {hit_plates} of its {n_plates} "
        'plates in {materials}, whose strength is not finite (Infinite '
        'Strength): the soil around it is read as zero there. Rigid bedrock '
        'is a modelling device, not a promise that a support cannot be '
        'pulled out of it, and letting the infinity through would drop its '
        'pull-out or bearing from the minimum.':
            'El soporte «{name}» ({type_name}) tiene {hit_plates} de sus '
            '{n_plates} placas en {materials}, cuya resistencia no es finita '
            '(resistencia infinita): ahí el suelo que lo rodea se lee como '
            'nulo. La roca rígida es un recurso de modelado, no la promesa '
            'de que un soporte no pueda arrancarse de ella, y dejar pasar el '
            'infinito sacaría su arrancamiento o su apoyo del mínimo.',
        "Support '{name}' refers to a property set that is no longer in the "
        'project; it is left out of the analysis.':
            'El soporte «{name}» se refiere a un juego de propiedades que ya '
            'no está en el proyecto; queda fuera del análisis.',
        "Support '{name}' refers to a property set that is no longer in the "
        "project; '{used}' is used instead, chosen by class.":
            'El soporte «{name}» se refiere a un juego de propiedades que ya '
            'no está en el proyecto; se usa «{used}» en su lugar, elegido '
            'por clase.',
        'Surface Altering does not read Step Reduction Factor or Explore All '
        'Vertices: they configure the Monte Carlo technique, and were '
        'ignored.':
            'Alteración de superficie no lee Factor de reducción del paso ni '
            'Explorar todos los vértices: configuran la técnica Monte Carlo, '
            'y se ignoraron.',
        "The Surface Type is set to '{surface_type}' and the Search Method "
        "to '{search_method}', which does not search for that kind of "
        'surface. The method is what runs, so the surfaces this analysis '
        'returns are the ones it generates, whatever the Surface Type says.':
            'El tipo de superficie es «{surface_type}» y el método de '
            'búsqueda «{search_method}», que no busca ese tipo de '
            'superficie. Lo que se ejecuta es el método, así que las '
            'superficies que devuelve este análisis son las que él genera, '
            'diga lo que diga el tipo de superficie.',
        "Material '{name}': its undrained profile reaches zero at elevation "
        '{y0:.4g}, and the material extends above that ({y_min:.4g} to '
        '{y_max:.4g}). The soil above it has no shear strength at all, so '
        'any surface that goes there has a factor of safety of zero. The '
        'Cutoff cannot bound this side of the line.':
            'Material «{name}»: su perfil no drenado llega a cero a la cota '
            '{y0:.4g}, y el material se extiende por encima de ella '
            '({y_min:.4g} a {y_max:.4g}). El suelo por encima de ella no '
            'tiene resistencia al corte, así que cualquier superficie que '
            'pase por ahí tiene un factor de seguridad nulo. El límite no '
            'puede acotar ese lado de la recta.',
        "Material '{name}': its undrained profile reaches zero at elevation "
        '{y0:.4g}, and the material extends below that ({y_min:.4g} to '
        '{y_max:.4g}). The soil below it has no shear strength at all, so '
        'any surface that goes there has a factor of safety of zero. The '
        'Cutoff cannot bound this side of the line.':
            'Material «{name}»: su perfil no drenado llega a cero a la cota '
            '{y0:.4g}, y el material se extiende por debajo de ella '
            '({y_min:.4g} a {y_max:.4g}). El suelo por debajo de ella no '
            'tiene resistencia al corte, así que cualquier superficie que '
            'pase por ahí tiene un factor de seguridad nulo. El límite no '
            'puede acotar ese lado de la recta.',
        "Material '{name}': its undrained profile reaches zero {d0:.4g} "
        'below its reference, and the material is {depth:.4g} deep. Below '
        'that it has no shear strength and any surface reaching it has a '
        'factor of safety of zero.':
            'Material «{name}»: su perfil no drenado llega a cero {d0:.4g} '
            'por debajo de su referencia, y el material tiene {depth:.4g} de '
            'espesor. Por debajo de eso no tiene resistencia al corte, y '
            'cualquier superficie que llegue ahí tiene un factor de '
            'seguridad nulo.',
        "{n} retaining walls are drawn horizontally. A wall's pressure "
        'profile is defined from the crest downwards and a horizontal wall '
        'has no crest, so it is excluded from the analysis rather than '
        'analysed with a profile that would depend on which end was drawn '
        'first.':
            '{n} muros de contención están dibujados horizontales. El perfil '
            'de presiones de un muro se define desde la coronación hacia '
            'abajo, y un muro horizontal no tiene coronación, así que quedan '
            'fuera del análisis en vez de calcularse con un perfil que '
            'dependería de qué extremo se dibujó primero.',
        "1 retaining wall is drawn horizontally. A wall's pressure profile "
        'is defined from the crest downwards and a horizontal wall has no '
        'crest, so it is excluded from the analysis rather than analysed '
        'with a profile that would depend on which end was drawn first.':
            '1 muro de contención está dibujado horizontal. El perfil de '
            'presiones de un muro se define desde la coronación hacia abajo, '
            'y un muro horizontal no tiene coronación, así que queda fuera '
            'del análisis en vez de calcularse con un perfil que dependería '
            'de qué extremo se dibujó primero.',
        'Weak layer {name} lies entirely above the ground surface, so any '
        'surface it clips is pushed out of the soil and discarded. Suppress '
        'it or move it into the model.':
            'La capa débil {name} queda entera por encima del terreno, así '
            'que cualquier superficie que recorte sale del suelo y se '
            'descarta. Suprímela o llévala dentro del modelo.',
        'Weak layer {name} has no material assigned, so it carries no '
        'strength of its own and would only change the geometry of the '
        'surfaces it clips. Assign it a material or suppress it.':
            'La capa débil {name} no tiene material asignado, así que no '
            'aporta resistencia propia y solo cambiaría la geometría de las '
            'superficies que recorta. Asígnale un material o suprímela.',
        'The left projection angles, {lo:g}° to {hi:g}°, go outside '
        '{limit_lo:g}° to {limit_hi:g}°, the range the reference gives for '
        'kinematically valid surfaces on a left-facing slope. The search '
        'uses them as given; a projection that cannot reach the ground '
        'leaves its surface invalid.':
            'Los ángulos de proyección izquierdos, de {lo:g}° a {hi:g}°, se '
            'salen de {limit_lo:g}° a {limit_hi:g}°, el intervalo que da la '
            'referencia para superficies cinemáticamente válidas en un talud '
            'orientado a la izquierda. La búsqueda los usa tal cual; una '
            'proyección que no llega al terreno deja inválida su superficie.',
        'The left projection angles, {lo:g}° to {hi:g}°, go outside '
        '{limit_lo:g}° to {limit_hi:g}°, the range the reference gives for '
        'kinematically valid surfaces on a right-facing slope. The search '
        'uses them as given; a projection that cannot reach the ground '
        'leaves its surface invalid.':
            'Los ángulos de proyección izquierdos, de {lo:g}° a {hi:g}°, se '
            'salen de {limit_lo:g}° a {limit_hi:g}°, el intervalo que da la '
            'referencia para superficies cinemáticamente válidas en un talud '
            'orientado a la derecha. La búsqueda los usa tal cual; una '
            'proyección que no llega al terreno deja inválida su superficie.',
        'The right projection angles, {lo:g}° to {hi:g}°, go outside '
        '{limit_lo:g}° to {limit_hi:g}°, the range the reference gives for '
        'kinematically valid surfaces on a left-facing slope. The search '
        'uses them as given; a projection that cannot reach the ground '
        'leaves its surface invalid.':
            'Los ángulos de proyección derechos, de {lo:g}° a {hi:g}°, se '
            'salen de {limit_lo:g}° a {limit_hi:g}°, el intervalo que da la '
            'referencia para superficies cinemáticamente válidas en un talud '
            'orientado a la izquierda. La búsqueda los usa tal cual; una '
            'proyección que no llega al terreno deja inválida su superficie.',
        'The right projection angles, {lo:g}° to {hi:g}°, go outside '
        '{limit_lo:g}° to {limit_hi:g}°, the range the reference gives for '
        'kinematically valid surfaces on a right-facing slope. The search '
        'uses them as given; a projection that cannot reach the ground '
        'leaves its surface invalid.':
            'Los ángulos de proyección derechos, de {lo:g}° a {hi:g}°, se '
            'salen de {limit_lo:g}° a {limit_hi:g}°, el intervalo que da la '
            'referencia para superficies cinemáticamente válidas en un talud '
            'orientado a la derecha. La búsqueda los usa tal cual; una '
            'proyección que no llega al terreno deja inválida su superficie.',
        'The left projection angles are written from {start:g}° to {end:g}°, '
        'and the reference measures them counter-clockwise from the positive '
        'x axis with the Start Angle less than the End Angle. They were read '
        'as {lo:g}° to {hi:g}°: the arc between the two that avoids 0°, a '
        'direction no left projection can take.':
            'Los ángulos de proyección izquierdos están escritos de '
            '{start:g}° a {end:g}°, y la referencia los mide en sentido '
            'antihorario desde el eje x positivo, con el ángulo inicial '
            'menor que el final. Se leyeron como {lo:g}° a {hi:g}°: el arco '
            'entre los dos que evita 0°, una dirección que ninguna '
            'proyección izquierda puede tomar.',
        'The right projection angles are written from {start:g}° to '
        '{end:g}°, and the reference measures them counter-clockwise from '
        'the positive x axis with the Start Angle less than the End Angle. '
        'They were read as {lo:g}° to {hi:g}°: the arc between the two that '
        'avoids 180°, a direction no right projection can take.':
            'Los ángulos de proyección derechos están escritos de {start:g}° '
            'a {end:g}°, y la referencia los mide en sentido antihorario '
            'desde el eje x positivo, con el ángulo inicial menor que el '
            'final. Se leyeron como {lo:g}° a {hi:g}°: el arco entre los dos '
            'que evita 180°, una dirección que ninguna proyección derecha '
            'puede tomar.',
        'A Block Search Line is one segment given by two points; this one '
        'has {n} vertices. A path of several segments that the surface '
        'should follow is a Block Search Polyline.':
            'Una línea de búsqueda por bloques es un segmento dado por dos '
            'puntos; esta tiene {n} vértices. Un camino de varios segmentos '
            'que la superficie deba seguir es una polilínea de búsqueda por '
            'bloques.',
        'A Block Search object needs at least one vertex.':
            'Un objeto de búsqueda por bloques necesita al menos un vértice.',
        'A Block Search Point is a single point; this one has {n} vertices.':
            'Un punto de búsqueda por bloques es un único punto; este tiene '
            '{n} vértices.',
        'A Block Search Polyline has to advance in x from one end to the '
        'other: the trial surface follows it between its two points, and a '
        'polyline that doubles back (or has a vertical segment) would give a '
        'surface that reverses direction.':
            'Una polilínea de búsqueda por bloques tiene que avanzar en x de '
            'un extremo al otro: la superficie de tanteo la sigue entre sus '
            'dos puntos, y una polilínea que vuelve sobre sí misma (o que '
            'tiene un tramo vertical) daría una superficie que cambia de '
            'sentido.',
        'The Left / Right Line Segment option places its point on the end '
        'segment of that side, which needs a polyline of at least two '
        'segments; this one has one. Use Any Line Segment or End Point.':
            'La opción Segmento izquierdo / derecho pone su punto en el '
            'segmento extremo de ese lado, y eso necesita una polilínea de '
            'al menos dos segmentos; esta tiene uno. Usa Cualquier segmento '
            'o Extremo.',
        'A Block Search Polyline is an open line of at least two vertices.':
            'Una polilínea de búsqueda por bloques es una línea abierta de '
            'al menos dos vértices.',
        'A Block Search Window is a closed polygon of at least three '
        'vertices.':
            'Una ventana de búsqueda por bloques es un polígono cerrado de '
            'al menos tres vértices.',
        'This model carries {shadow} = {old}, removed in v0.1.103: it held a '
        'geometric cooling rate that no analysis ever read; the coefficient '
        'the schedule does use is {survivor}. The stored value was NOT '
        'converted.':
            'Este modelo lleva {shadow} = {old}, retirado en v0.1.103: '
            'guardaba un ritmo de enfriamiento geométrico que ningún '
            'análisis llegó a leer; el coeficiente que sí usa el programa de '
            'enfriamiento es {survivor}. El valor guardado NO se convirtió.',
        'This model carries {shadow} = {old}, removed in v0.1.103: it held '
        "an angle in the search's own toe-to-crest frame and the field "
        'replacing it is absolute, so converting it needs the failure '
        'direction, which is not part of this block. The field to set is '
        '{survivor}. The stored value was NOT converted.':
            'Este modelo lleva {shadow} = {old}, retirado en v0.1.103: '
            'guardaba un ángulo en el sistema propio de la búsqueda, del pie '
            'a la coronación, y el campo que lo sustituye es absoluto, así '
            'que convertirlo necesita la dirección de rotura, que no forma '
            'parte de este bloque. El campo que hay que poner es {survivor}. '
            'El valor guardado NO se convirtió.',
        'This model carries path_optimize = True, removed in v0.1.104. Path '
        'Search used to optimise its best surfaces whether or not anything '
        'asked it to, because that field defaulted to True and the interface '
        'never showed it. The optimisation is now the Optimize Surfaces '
        'checkbox, which is UNTICKED here, so this run does not optimise. '
        'Tick it to get the old behaviour.':
            'Este modelo lleva path_optimize = True, retirado en v0.1.104. '
            'La búsqueda por caminos optimizaba sus mejores superficies '
            'tanto si se le pedía como si no, porque ese campo valía True '
            'por defecto y la interfaz nunca lo enseñaba. La optimización es '
            'ahora la casilla Optimizar superficies, que aquí está '
            'DESMARCADA, así que este cálculo no optimiza. Márcala para '
            'volver al comportamiento de antes.',
        'This model was saved before v0.1.103, and its Path Search lower '
        'Initial Angle at Toe is ON at {angle}°. That number was read in the '
        "search's own toe-to-crest frame then and is read as ABSOLUTE now — "
        'counter-clockwise from the +x axis — so it does not describe the '
        'same limit. It was NOT converted: doing so needs the failure '
        'direction, which is not part of this block. Check '
        'path_initial_angle_at_toe_lower_deg before trusting this run.':
            'Este modelo se guardó antes de v0.1.103, y su ángulo inicial en '
            'el pie inferior de la búsqueda por caminos está ACTIVADO a '
            '{angle}°. Ese número se leía entonces en el sistema propio de '
            'la búsqueda, del pie a la coronación, y ahora se lee como '
            'ABSOLUTO — en sentido antihorario desde el eje +x —, así que no '
            'describe el mismo límite. NO se convirtió: hacerlo necesita la '
            'dirección de rotura, que no forma parte de este bloque. Revisa '
            'path_initial_angle_at_toe_lower_deg antes de fiarte de este '
            'cálculo.',
        'This model was saved before v0.1.103, and its Path Search upper '
        'Initial Angle at Toe is ON at {angle}°. That number was read in the '
        "search's own toe-to-crest frame then and is read as ABSOLUTE now — "
        'counter-clockwise from the +x axis — so it does not describe the '
        'same limit. It was NOT converted: doing so needs the failure '
        'direction, which is not part of this block. Check '
        'path_initial_angle_at_toe_upper_deg before trusting this run.':
            'Este modelo se guardó antes de v0.1.103, y su ángulo inicial en '
            'el pie superior de la búsqueda por caminos está ACTIVADO a '
            '{angle}°. Ese número se leía entonces en el sistema propio de '
            'la búsqueda, del pie a la coronación, y ahora se lee como '
            'ABSOLUTO — en sentido antihorario desde el eje +x —, así que no '
            'describe el mismo límite. NO se convirtió: hacerlo necesita la '
            'dirección de rotura, que no forma parte de este bloque. Revisa '
            'path_initial_angle_at_toe_upper_deg antes de fiarte de este '
            'cálculo.',
        'No model to compute. Add an external boundary first.':
            'No hay modelo que calcular. Añade primero un contorno exterior.',
        'No materials defined.':
            'No hay materiales definidos.',
        'The region at ({x:.2f}, {y:.2f}) is assigned a material that no '
        'longer exists. Assign it another material (Properties > Assign '
        'Materials); a surface through it cannot be analysed.':
            'La región en ({x:.2f}, {y:.2f}) tiene asignado un material que '
            'ya no existe. Asígnale otro material (Propiedades > Asignar '
            'materiales); una superficie que pase por ella no se puede '
            'analizar.',
        # OGR Core 0.2.14 (D445) — ids a file repeats, said on reading.
        # «{kind} #{n}» and «'{name}' ({kind} #{n})» have no words of their
        # own: the kind is translated where it is shown, as the Block Search
        # labels are.
        "The boundaries {boundaries} share the id '{id}': whatever refers "
        "to that id (the water surface or the anisotropic surface of a "
        "material, a support, a face of Sarma's method) may read either of "
        "them.":
            "Los contornos {boundaries} comparten el id '{id}': lo que se "
            "refiera a ese id (la superficie de agua o la superficie "
            "anisótropa de un material, un soporte, una cara del método de "
            "Sarma) puede leer cualquiera de ellos.",
        "The user surfaces {surfaces} share the id '{id}': whatever refers "
        "to that id may read either of them.":
            "Las superficies de usuario {surfaces} comparten el id '{id}': lo "
            "que se refiera a ese id puede leer cualquiera de ellas.",
        "The boundaries {boundaries} shared the polyline id '{id}'; it was "
        "renewed on reading for all but the first. Nothing reads it, so the "
        "model is the same.":
            "Los contornos {boundaries} compartían el id de polilínea '{id}'; "
            "al leer se ha renovado en todos menos el primero. Nada lo lee, "
            "así que el modelo es el mismo.",
        'user circle #{n}':
            'círculo de usuario #{n}',
        'user polyline #{n}':
            'polilínea de usuario #{n}',
        # OGR Core 0.2.14 (D443) — a link an old file brings to a boundary of
        # a type that does not read it
        "The material '{material}' takes its water surface from {boundary}, "
        "which its pore-pressure model does not read: assign it a water "
        "surface again.":
            "El material '{material}' toma su superficie de agua de "
            "{boundary}, que su modelo de presión intersticial no lee: "
            "vuelve a asignarle una superficie de agua.",
        "The material '{material}' takes its anisotropic surface from "
        "{boundary}, which is not an anisotropic surface: its strength does "
        "not read it.":
            "El material '{material}' toma su superficie anisótropa de "
            "{boundary}, que no es una superficie anisótropa: su resistencia "
            "no la lee.",
        # v0.1.507 (D443) — what a conversion or a deletion did to the
        # links of the materials (ogr_api.link_notes)
        'Materials that used it now have no water surface: {0}':
            'Los materiales que lo usaban se quedan sin superficie de agua: '
            '{0}',
        "'{0}' lost its anisotropic surface.":
            "'{0}' ha perdido su superficie anisótropa.",
        'Materials that used it now read it as a {0}: {1}':
            'Los materiales que lo usaban ahora lo leen como {0}: {1}',
        # v0.1.508 (D444) — the refusals of OGR Core 0.2.14 the window
        # shows: a polyline that crosses itself, and an import that leaves
        # two of a boundary a model holds one of (rules.IMPORT_TWO), with the
        # window's own advice (the core's names the agent's arguments)
        'The edit makes the boundary cross itself.':
            'Con esta edición el contorno se corta a sí mismo.',
        # v0.1.622 (D526) — it touches itself without crossing (OGR Core
        # 0.2.36, rules.SELF_TOUCHING), and where. With «la línea» after the
        # colon because five of the nine types are feminine
        'The edit makes the boundary touch itself or fold back on itself.':
            'Con esta edición el contorno se toca o vuelve sobre sí mismo.',
        'It is at ({0:.3f}, {1:.3f}).':
            'Es en ({0:.3f}, {1:.3f}).',
        '{0} crosses itself at ({1:.3f}, {2:.3f}).':
            '{0}: la línea se corta a sí misma en ({1:.3f}, {2:.3f}).',
        '{0} touches itself or folds back on itself at ({1:.3f}, {2:.3f}).':
            '{0}: la línea se toca o vuelve sobre sí misma en ({1:.3f}, '
            '{2:.3f}).',
        'With it the model has no regions, so no surface can be analysed.':
            'Con él, el modelo no tiene regiones y no se puede analizar '
            'ninguna superficie.',
        'The boundary was not changed.':
            'El contorno no se ha cambiado.',
        'The result': 'El resultado',
        'The import leaves two External boundaries.':
            'La importación deja dos contornos exteriores.',
        'The import leaves two Water Tables.':
            'La importación deja dos niveles freáticos.',
        'The import leaves two Tension Crack boundaries.':
            'La importación deja dos grietas de tracción.',
        'The import leaves two Drawdown Lines.':
            'La importación deja dos líneas de desembalse.',
        'Nothing was imported. Tick «Replace existing boundaries of the '
        'imported types», or map only one layer to {0}.':
            'No se ha importado nada. Marca «Sustituir los contornos '
            'existentes de los tipos importados», o asigna una sola capa a '
            '{0}.',
        # OGR Core 0.2.14 (D449) — rule C, two contacts the weld joins
        'The material boundaries {first} and {second} end {distance:.3f} m '
        'apart, within the welding tolerance, and were joined at '
        '({x:.3f}, {y:.3f}): whatever lay between those two ends is not a '
        'region of its own. Move them apart, or end them on the same point.':
            'Los contornos de material {first} y {second} terminan a '
            '{distance:.3f} m uno de otro, dentro de la tolerancia de '
            'soldadura, y se han unido en ({x:.3f}, {y:.3f}): lo que hubiera '
            'entre esos dos extremos no es una región propia. Sepáralos, o '
            'haz que terminen en el mismo punto.',
        # OGR Core 0.2.35 (D520) — the ends the region builder extends
        "An end of {boundary} is at ({x:.3f}, {y:.3f}), inside the model and "
        "on no other boundary: the regions are built with it extended in a "
        "straight line to the external boundary, at ({reach_x:.3f}, "
        "{reach_y:.3f}). End it on another boundary, or draw it as "
        "far as it should go.":
            "Un extremo de {boundary} está en ({x:.3f}, {y:.3f}), dentro del "
            "modelo y sin tocar ningún otro contorno: las regiones se forman "
            "prolongándolo en línea recta hasta el contorno exterior, en "
            "({reach_x:.3f}, {reach_y:.3f}). Haz que termine en otro "
            "contorno, o dibújalo hasta donde deba llegar.",
        "An end of {boundary} is at ({x:.3f}, {y:.3f}), inside the model and "
        "on no other boundary: the regions are built with it extended in a "
        "straight line to the external boundary, at ({reach_x:.3f}, "
        "{reach_y:.3f}), across {crosses}. End it on another boundary, or "
        "draw it as far as it should go.":
            "Un extremo de {boundary} está en ({x:.3f}, {y:.3f}), dentro del "
            "modelo y sin tocar ningún otro contorno: las regiones se forman "
            "prolongándolo en línea recta hasta el contorno exterior, en "
            "({reach_x:.3f}, {reach_y:.3f}), a través de {crosses}. Haz que "
            "termine en otro contorno, o dibújalo hasta donde deba llegar.",
        "An end of {boundary} is at ({x:.3f}, {y:.3f}), inside the model and "
        "on no other boundary: the regions are built with it extended in a "
        "straight line to the external boundary, at ({reach_x:.3f}, "
        "{reach_y:.3f}), and beyond it, where the line enters the model "
        "again. End it on another boundary, or draw it as far as it should go.":
            "Un extremo de {boundary} está en ({x:.3f}, {y:.3f}), dentro del "
            "modelo y sin tocar ningún otro contorno: las regiones se forman "
            "prolongándolo en línea recta hasta el contorno exterior, en "
            "({reach_x:.3f}, {reach_y:.3f}), y más allá, donde la "
            "línea vuelve a entrar en el modelo. Haz que termine en otro "
            "contorno, o dibújalo hasta donde deba llegar.",
        "An end of {boundary} is at ({x:.3f}, {y:.3f}), inside the model and "
        "on no other boundary: the regions are built with it extended in a "
        "straight line to the external boundary, at ({reach_x:.3f}, "
        "{reach_y:.3f}), and beyond it, where the line enters the model "
        "again, across {crosses}. End it on another boundary, or draw it "
        "as far as it should go.":
            "Un extremo de {boundary} está en ({x:.3f}, {y:.3f}), dentro del "
            "modelo y sin tocar ningún otro contorno: las regiones se forman "
            "prolongándolo en línea recta hasta el contorno exterior, en "
            "({reach_x:.3f}, {reach_y:.3f}), y más allá, donde la "
            "línea vuelve a entrar en el modelo, a través de {crosses}. Haz "
            "que termine en otro contorno, o dibújalo hasta donde deba llegar.",
        # v0.1.348 (D335) — the notes about one method's surface
        'The critical surface daylights at {steepest:.1f} deg from the '
        'horizontal, which is too steep for a fixed number of slices to '
        'resolve: its factor of safety depends on that number. It was '
        'computed with {num_slices} slices. Re-run with more and compare '
        'before quoting it.':
            'La superficie crítica aflora a {steepest:.1f}° de la '
            'horizontal, demasiado empinada para que un número fijo de '
            'dovelas la resuelva: su factor de seguridad depende de ese '
            'número. Se calculó con {num_slices} dovelas. Repite el cálculo '
            'con más y compara antes de darlo por bueno.',
        '{n} slice bases are in tension and would have resisted with a '
        'negative shear strength (slices {shown}); they were solved with '
        'none, as the reference does by default.':
            '{n} bases de dovela están en tracción y habrían resistido con una '
            'resistencia al corte negativa (dovelas {shown}); se calcularon '
            'sin resistencia, como hace la referencia por defecto.',
        '{n} slice base is in tension and would have resisted with a '
        'negative shear strength (slice {shown}); it was solved with none, '
        'as the reference does by default.':
            '{n} base de dovela está en tracción y habría resistido con una '
            'resistencia al corte negativa (dovela {shown}); se calculó sin '
            'resistencia, como hace la referencia por defecto.',
        'A lower surface was found but is inadmissible: {low:.4f} on the '
        'mass from x = {x0:g} to {x1:g}, against the {crit:.4f} published, '
        'which is the lowest admissible one. It fails an admissibility '
        'check (see its notes); the reference publishes the lowest surface '
        'whatever its admissibility.':
            'Hay una superficie más baja, pero es inadmisible: {low:.4f} en la '
            'masa de x = {x0:g} a {x1:g}, frente al {crit:.4f} publicado, que '
            'es el mínimo admisible. No pasa una comprobación de '
            'admisibilidad (ver sus avisos); la referencia publica la '
            'superficie más baja sea cual sea su admisibilidad.',
        'The critical surface published ({low:.4f}) is inadmissible; the '
        'critical surface among the admissible ones gives {crit:.4f}. The '
        'project publishes the lowest valid surface whatever its '
        'admissibility (Project Settings, Advanced). Reason of the '
        'rejection: {reason}':
            'La superficie crítica publicada ({low:.4f}) es inadmisible; la '
            'crítica entre las admisibles da {crit:.4f}. El proyecto publica '
            'la superficie válida más baja sea cual sea su admisibilidad '
            '(Ajustes de proyecto, Avanzado). Motivo del rechazo: '
            '{reason}',
        'The critical surface published (Ky = {low:.4f}) is inadmissible; '
        'the critical surface among the admissible ones gives Ky = '
        '{crit:.4f}. The project publishes the most critical valid surface '
        'whatever its admissibility (Project Settings, Advanced). Reason of '
        'the rejection: {reason}':
            'La superficie crítica publicada (Ky = {low:.4f}) es '
            'inadmisible; la crítica entre las admisibles da Ky = '
            '{crit:.4f}. El proyecto publica la superficie válida más '
            'crítica sea cual sea su admisibilidad (Ajustes de proyecto, '
            'Avanzado). Motivo del rechazo: {reason}',
        'The critical centre lies on the edge of the search grid ({edges}; '
        'grid x {x0:g} to {x1:g}, y {y0:g} to {y1:g}). A minimum on the '
        'boundary is the best of what was searched, not necessarily the '
        'lowest one: widen the grid on that side and re-run before quoting '
        'it.':
            'El centro crítico está en el borde de la rejilla de búsqueda '
            '({edges}; rejilla x de {x0:g} a {x1:g}, y de {y0:g} a {y1:g}). '
            'Un mínimo en el borde es lo mejor de lo buscado, no '
            'necesariamente el más bajo: amplía la rejilla por ese lado y '
            'repite el cálculo antes de darlo por bueno.',
        'no inclination of the inter-slice forces makes the force and the '
        'moment factors of safety agree, so the factor reported is the '
        'closest sampled inclination rather than a solved one: its two '
        'factors differ by {residual:.3g}, against a convergence tolerance '
        'of {tolerance:.3g}.':
            'ninguna inclinación de las fuerzas entre dovelas hace coincidir '
            'los factores de seguridad de fuerzas y de momentos, así que el '
            'factor informado es el de la inclinación muestreada más próxima '
            'y no el de una resuelta: sus dos factores difieren en '
            '{residual:.3g}, frente a una tolerancia de convergencia de '
            '{tolerance:.3g}.',
        'and {n} inclinations was discarded because its inner iteration used '
        'its whole budget of passes while still improving, so the limit that '
        'decided this answer belongs to the solver rather than to the slope. '
        'A looser convergence tolerance spends fewer passes per inclination '
        'and may bracket it.':
            'y se descartaron {n} inclinaciones porque su iteración interior '
            'gastó todo su presupuesto de pasadas cuando aún mejoraba, así '
            'que el límite que decidió esta respuesta es del cálculo y no '
            'del talud. Una tolerancia de convergencia más holgada gasta '
            'menos pasadas por inclinación y puede acotarla.',
        'and {n} inclination was discarded because its inner iteration used '
        'its whole budget of passes while still improving, so the limit that '
        'decided this answer belongs to the solver rather than to the slope. '
        'A looser convergence tolerance spends fewer passes per inclination '
        'and may bracket it.':
            'y se descartó {n} inclinación porque su iteración interior '
            'gastó todo su presupuesto de pasadas cuando aún mejoraba, así '
            'que el límite que decidió esta respuesta es del cálculo y no '
            'del talud. Una tolerancia de convergencia más holgada gasta '
            'menos pasadas por inclinación y puede acotarla.',
        'and {n} inclinations were discarded because one of its two '
        'equilibrium branches had no admissible solution there at all: the '
        'factor of safety it was iterating towards stopped being finite and '
        'positive, so that inclination could not be compared with its '
        'neighbours.':
            'y se descartaron {n} inclinaciones porque una de sus dos ramas '
            'de equilibrio no tenía allí ninguna solución admisible: el '
            'factor de seguridad hacia el que iteraba dejó de ser finito y '
            'positivo, así que esa inclinación no se pudo comparar con sus '
            'vecinas.',
        'and {n} inclination was discarded because one of its two '
        'equilibrium branches had no admissible solution there at all: the '
        'factor of safety it was iterating towards stopped being finite and '
        'positive, so that inclination could not be compared with its '
        'neighbours.':
            'y se descartó {n} inclinación porque una de sus dos ramas de '
            'equilibrio no tenía allí ninguna solución admisible: el factor '
            'de seguridad hacia el que iteraba dejó de ser finito y '
            'positivo, así que esa inclinación no se pudo comparar con sus '
            'vecinas.',
        'and {n} inclinations was discarded because the inter-slice thrust '
        'of its inner iteration ran past {limit:g} times the total force the '
        'sliding mass has to work with, which is a runaway and not a '
        'solution of anything.':
            'y se descartaron {n} inclinaciones porque el empuje entre '
            'dovelas de su iteración interior superó {limit:g} veces la '
            'fuerza total de que dispone la masa deslizante, lo que es un '
            'desbordamiento y no la solución de nada.',
        'and {n} inclination was discarded because the inter-slice thrust of '
        'its inner iteration ran past {limit:g} times the total force the '
        'sliding mass has to work with, which is a runaway and not a '
        'solution of anything.':
            'y se descartó {n} inclinación porque el empuje entre dovelas de '
            'su iteración interior superó {limit:g} veces la fuerza total de '
            'que dispone la masa deslizante, lo que es un desbordamiento y '
            'no la solución de nada.',
        'and {n} inclinations was discarded because its inner iteration '
        'stopped improving for {passes} passes, in its factor and in its '
        'inter-slice thrust alike, and the relaxation rescue could not '
        'settle it either, so the limit that decided this answer belongs to '
        'the solver rather than to the slope.':
            'y se descartaron {n} inclinaciones porque su iteración interior '
            'dejó de mejorar durante {passes} pasadas, tanto en su factor '
            'como en su empuje entre dovelas, y el rescate por relajación '
            'tampoco pudo asentarla, así que el límite que decidió esta '
            'respuesta es del cálculo y no del talud.',
        'and {n} inclination was discarded because its inner iteration '
        'stopped improving for {passes} passes, in its factor and in its '
        'inter-slice thrust alike, and the relaxation rescue could not '
        'settle it either, so the limit that decided this answer belongs to '
        'the solver rather than to the slope.':
            'y se descartó {n} inclinación porque su iteración interior dejó '
            'de mejorar durante {passes} pasadas, tanto en su factor como en '
            'su empuje entre dovelas, y el rescate por relajación tampoco '
            'pudo asentarla, así que el límite que decidió esta respuesta es '
            'del cálculo y no del talud.',
        'an inclination of the inter-slice forces where the force and the '
        'moment factors of safety cross WAS found, and refining it did not '
        'close the gap: the two factors still differ by {residual:.3g} '
        'against a convergence tolerance of {tolerance:.3g}, with the '
        'interval narrowed to {width:.3g}. The factor reported is the one at '
        'that inclination, not a solved root.':
            'SÍ se encontró una inclinación de las fuerzas entre dovelas '
            'donde se cruzan los factores de seguridad de fuerzas y de '
            'momentos, y refinarla no cerró la diferencia: los dos factores '
            'siguen difiriendo en {residual:.3g} frente a una tolerancia de '
            'convergencia de {tolerance:.3g}, con el intervalo estrechado a '
            '{width:.3g}. El factor informado es el de esa inclinación, no '
            'una raíz resuelta.',
        'The calibrated grid bracketed nothing until {n} inclinations were '
        'put back after being set aside for an inter-slice thrust in net '
        'tension: the crossing lay among them, so the factor reported is a '
        'solved root rather than the closest sampled inclination.':
            'La rejilla calibrada no acotó nada hasta que se recuperaron {n} '
            'inclinaciones tras haberse apartado por un empuje entre dovelas '
            'en tracción neta: el cruce estaba entre ellas, así que el '
            'factor informado es una raíz resuelta y no la inclinación '
            'muestreada más próxima.',
        'The calibrated grid bracketed nothing until {n} inclination was put '
        'back after being set aside for an inter-slice thrust in net '
        'tension: the crossing lay among them, so the factor reported is a '
        'solved root rather than the closest sampled inclination.':
            'La rejilla calibrada no acotó nada hasta que se recuperó {n} '
            'inclinación tras haberse apartado por un empuje entre dovelas '
            'en tracción neta: el cruce estaba entre ellas, así que el '
            'factor informado es una raíz resuelta y no la inclinación '
            'muestreada más próxima.',
        'The calibrated grid of inclinations bracketed nothing, so {n} '
        'further inclinations were sampled between the last one that solved '
        'and the first one that did not, which is where a crossing hidden by '
        'a lost sample would be.':
            'La rejilla calibrada de inclinaciones no acotó nada, así que se '
            'muestrearon {n} inclinaciones más entre la última que se '
            'resolvió y la primera que no, que es donde estaría un cruce '
            'escondido por una muestra perdida.',
        'The calibrated grid of inclinations bracketed nothing, so {n} '
        'further inclination was sampled between the last one that solved '
        'and the first one that did not, which is where a crossing hidden by '
        'a lost sample would be.':
            'La rejilla calibrada de inclinaciones no acotó nada, así que se '
            'muestreó {n} inclinación más entre la última que se resolvió y '
            'la primera que no, que es donde estaría un cruce escondido por '
            'una muestra perdida.',
        ' This method satisfies force AND moment equilibrium, so there is no '
        'more complete one to check it against; what a base this steep costs '
        'it is the conditioning of the base normal, not the equilibrium it '
        'solves. Vary the number of slices, and compare against the other '
        'complete-equilibrium method, which differs from it only in the '
        'interslice force function.':
            ' Este método cumple el equilibrio de fuerzas Y el de momentos, '
            'así que no hay otro más completo con el que contrastarlo; lo '
            'que le cuesta una base tan empinada es el condicionamiento de '
            'la normal en la base, no el equilibrio que resuelve. Varía el '
            'número de dovelas y compáralo con el otro método de equilibrio '
            'completo, que solo se diferencia en la función de fuerzas entre '
            'dovelas.',
        ' A force-equilibrium method is least reliable there, and this value '
        'is the Bishop denominator: the one this method actually divides by '
        'carries its own interslice inclination. Compare against a '
        'complete-equilibrium method — Spencer and GLE/Morgenstern-Price — '
        'before quoting it.':
            ' Un método de equilibrio de fuerzas es menos fiable ahí, y este '
            'valor es el denominador de Bishop: el que este método divide de '
            'verdad lleva su propia inclinación entre dovelas. Compáralo con '
            'un método de equilibrio completo —Spencer y '
            'GLE/Morgenstern-Price— antes de darlo por bueno.',
        ' A method of moments is not reliable there. Compare against a '
        'complete-equilibrium method — Spencer and GLE/Morgenstern-Price — '
        'before quoting it.':
            ' Un método de momentos no es fiable ahí. Compáralo con un '
            'método de equilibrio completo —Spencer y GLE/Morgenstern-Price— '
            'antes de darlo por bueno.',
        ' Compare against a complete-equilibrium method — Spencer and '
        'GLE/Morgenstern-Price — before quoting it.':
            ' Compáralo con un método de equilibrio completo —Spencer y '
            'GLE/Morgenstern-Price— antes de darlo por bueno.',
        ', below the {limit} limit':
            ', por debajo del límite de {limit}',
        ', which clears the {limit} limit by {margin:.4f}':
            ', que supera el límite de {limit} por {margin:.4f}',
        ' That divides the normal force on that base by {worst:.4f}, '
        'inflating it {factor:.1f}-fold.':
            ' Eso divide la fuerza normal en esa base por {worst:.4f}, y la '
            'multiplica por {factor:.1f}.',
        'The reported surface has m_alpha down to '
        '{worst:.4f}{where}{tail}.{effect}{advice}':
            'La superficie informada tiene un m_alpha de hasta '
            '{worst:.4f}{where}{tail}.{effect}{advice}',
        ' That denominator is zero or negative, so the normal force on that '
        'base is meaningless rather than merely large.':
            ' Ese denominador es nulo o negativo, así que la fuerza normal '
            'en esa base carece de sentido, no es solo grande.',
        ' on a base at {angle:.1f} deg':
            ' en una base a {angle:.1f}°',
        'Newmark displacements were requested but no seismic record is '
        'selected, so no displacement was computed.':
            'Se pidieron desplazamientos de Newmark pero no hay ningún '
            'registro sísmico elegido, así que no se calculó ningún '
            'desplazamiento.',
        "Newmark displacements were requested with the seismic record "
        "'{record_id}', and the project has no record with that id, so no "
        "displacement was computed. Choose one of the project's records.":
            'Se pidieron desplazamientos de Newmark con el registro sísmico '
            '«{record_id}», y el proyecto no tiene ningún registro con ese '
            'identificador, así que no se calculó ningún desplazamiento. '
            'Elige uno de los registros del proyecto.',
        '{n} of {valid} surfaces already have a factor of safety at or below the Ky target of {target:g} without an earthquake (kh = 0), so their critical seismic coefficient is 0: that Ky, and any Newmark displacement integrated from it, are not those of a slope that stands.':
            '{n} de {valid} superficies tienen ya sin sismo (kh = 0) un factor de seguridad igual o inferior al objetivo del Ky, {target:g}, así que su coeficiente sísmico crítico es 0: ese Ky, y cualquier desplazamiento de Newmark integrado con él, no son los de un talud que se sostiene.',
        '{n} of {valid} surfaces already has a factor of safety at or below the Ky target of {target:g} without an earthquake (kh = 0), so its critical seismic coefficient is 0: that Ky, and any Newmark displacement integrated from it, are not those of a slope that stands.':
            '{n} de {valid} superficies tiene ya sin sismo (kh = 0) un factor de seguridad igual o inferior al objetivo del Ky, {target:g}, así que su coeficiente sísmico crítico es 0: ese Ky, y cualquier desplazamiento de Newmark integrado con él, no son los de un talud que se sostiene.',
        '{n} of {valid} surfaces, the critical one among them (a factor of {factor:.4f} at kh = 0), already have a factor of safety at or below the Ky target of {target:g} without an earthquake, so their critical seismic coefficient is 0: that Ky, and any Newmark displacement integrated from it, are not those of a slope that stands.':
            '{n} de {valid} superficies, entre ellas la crítica (con un factor de {factor:.4f} a kh = 0), tienen ya sin sismo un factor de seguridad igual o inferior al objetivo del Ky, {target:g}, así que su coeficiente sísmico crítico es 0: ese Ky, y cualquier desplazamiento de Newmark integrado con él, no son los de un talud que se sostiene.',
        '{n} of {valid} surfaces, the critical one (a factor of {factor:.4f} at kh = 0), already has a factor of safety at or below the Ky target of {target:g} without an earthquake, so its critical seismic coefficient is 0: that Ky, and any Newmark displacement integrated from it, are not those of a slope that stands.':
            '{n} de {valid} superficies, la crítica (con un factor de {factor:.4f} a kh = 0), tiene ya sin sismo un factor de seguridad igual o inferior al objetivo del Ky, {target:g}, así que su coeficiente sísmico crítico es 0: ese Ky, y cualquier desplazamiento de Newmark integrado con él, no son los de un talud que se sostiene.',
        'the surface already has a factor of safety of {factor:.4f} at kh = 0, at or below the Ky target of {target:g}, so its critical seismic coefficient is 0: that Ky, and any Newmark displacement integrated from it, are not those of a slope that stands.':
            'la superficie tiene ya un factor de seguridad de {factor:.4f} a kh = 0, igual o inferior al objetivo del Ky, {target:g}, así que su coeficiente sísmico crítico es 0: ese Ky, y cualquier desplazamiento de Newmark integrado con él, no son los de un talud que se sostiene.',
        "'{polarity}' is not a polarity this program knows, so the maximum "
        'of the two was used.':
            '«{polarity}» no es una polaridad que este programa conozca, así '
            'que se usó la mayor de las dos.',
        "the seismic record '{name}' cannot be integrated (it needs at least "
        'two samples and a positive time interval), so no displacement was '
        'computed.':
            'el registro sísmico «{name}» no se puede integrar (necesita al '
            'menos dos muestras y un intervalo de tiempo positivo), así que '
            'no se calculó ningún desplazamiento.',
        'the project applies a horizontal seismic coefficient of {kh:g}, and '
        'the critical coefficient replaces it rather than adding to it. Ky '
        'is solved over kh from zero.':
            'el proyecto aplica un coeficiente sísmico horizontal de {kh:g}, '
            'y el coeficiente crítico lo sustituye en vez de sumarse a él. '
            'Ky se resuelve sobre kh desde cero.',
        '{unanswered} of {valid} surfaces have no critical seismic '
        'coefficient below {k_max:g}; they are excluded from the ranking '
        'rather than treated as strong.':
            '{unanswered} de {valid} superficies no tienen coeficiente '
            'sísmico crítico por debajo de {k_max:g}; quedan fuera de la '
            'clasificación en vez de tratarse como resistentes.',
        # v0.1.451 (D406) -- the one surface of «Evaluate surface»
        'the surface has no critical seismic coefficient below {k_max:g}: '
        'no coefficient up to it brings its factor of safety down to the '
        'target, so it has no Ky.':
            'la superficie no tiene coeficiente sísmico crítico por debajo de '
            '{k_max:g}: ningún coeficiente hasta él lleva su factor de '
            'seguridad al objetivo, así que no tiene Ky.',
        'it could not be given a bond profile, and its type prices nothing '
        'without one':
            'no se le pudo dar un perfil de adherencia, y su tipo no calcula '
            'nada sin él',
        'it could not be given a bond profile, and its type prices nothing '
        'without one (building it raised {errors})':
            'no se le pudo dar un perfil de adherencia, y su tipo no calcula '
            'nada sin él (construirlo lanzó {errors})',
        'it develops no capacity where it crosses':
            'no desarrolla capacidad donde la cruza',
        'it is drawn with both ends at one elevation, and its type measures '
        'its diagram from the upper one':
            'está dibujado con los dos extremos a la misma cota, y su tipo '
            'mide su diagrama desde el superior',
        'it does not cross that surface':
            'no cruza esa superficie',
        'it has no length: its head and tail coincide':
            'no tiene longitud: su cabeza y su cola coinciden',
        'it crosses that surface at a point that falls in no slice':
            'cruza esa superficie en un punto que no cae en ninguna dovela',
        'it could not be priced at all':
            'no se pudo calcular en absoluto',
        'it names a support class this build does not have':
            'nombra una clase de soporte que esta versión no tiene',
        '{n} supports were priced off their zero-stress envelopes: building '
        'their bond profiles raised {errors}, so they carry less '
        'reinforcement than the model declares. That is a defect in the '
        'support type rather than a property of the model.':
            '{n} soportes se calcularon con sus envolventes a tensión '
            'efectiva nula: construir sus perfiles de adherencia lanzó '
            '{errors}, así que llevan menos refuerzo del que declara el '
            'modelo. Es un defecto del tipo de soporte y no una propiedad '
            'del modelo.',
        '{n} support was priced off its zero-stress envelope: building its '
        'bond profile raised {errors}, so it carries less reinforcement than '
        'the model declares. That is a defect in the support type rather '
        'than a property of the model.':
            '{n} soporte se calculó con su envolvente a tensión efectiva '
            'nula: construir su perfil de adherencia lanzó {errors}, así que '
            'lleva menos refuerzo del que declara el modelo. Es un defecto '
            'del tipo de soporte y no una propiedad del modelo.',
        '{n} supports could not be priced: {entries}':
            '{n} soportes no se pudieron calcular: {entries}',
        'support {sid} could not be priced: {why}':
            'el soporte {sid} no se pudo calcular: {why}',
        'None of the {total} supports placed put any force on the reported '
        'surface: {parts}. This factor of safety is the one for the slope '
        'with no reinforcement at all.':
            'Ninguno de los {total} soportes colocados aporta fuerza a la '
            'superficie informada: {parts}. Este factor de seguridad es el '
            'del talud sin ningún refuerzo.',
        'None of the {total} supports placed reached the reported surface: '
        '{error}. The analysis prices the surface with no reinforcement at '
        'all when that happens, so this factor of safety is the one for the '
        'slope without any of them.':
            'Ninguno de los {total} soportes colocados llegó a la superficie '
            'informada: {error}. Cuando eso pasa, el análisis calcula la '
            'superficie sin ningún refuerzo, así que este factor de '
            'seguridad es el del talud sin ninguno de ellos.',
        'The only support placed puts no force on the reported surface: '
        '{bare}. This factor of safety is the one for the slope with no '
        'reinforcement at all.':
            'El único soporte colocado no aporta fuerza a la superficie '
            'informada: {bare}. Este factor de seguridad es el del talud sin '
            'ningún refuerzo.',
        '{n} could not be given a bond profile, and their type prices '
        'nothing without one':
            'a {n} no se les pudo dar un perfil de adherencia, y su tipo no '
            'calcula nada sin él',
        '{n} could not be given a bond profile, and its type prices nothing '
        'without one':
            'a {n} no se le pudo dar un perfil de adherencia, y su tipo no '
            'calcula nada sin él',
        '{n} could not be given a bond profile, and their type prices '
        'nothing without one (building it raised {errors})':
            'a {n} no se les pudo dar un perfil de adherencia, y su tipo no '
            'calcula nada sin él (construirlo lanzó {errors})',
        '{n} could not be given a bond profile, and its type prices nothing '
        'without one (building it raised {errors})':
            'a {n} no se le pudo dar un perfil de adherencia, y su tipo no '
            'calcula nada sin él (construirlo lanzó {errors})',
        '{n} develop no capacity where they cross':
            '{n} no desarrollan capacidad donde la cruzan',
        '{n} develops no capacity where it crosses':
            '{n} no desarrolla capacidad donde la cruza',
        '{n} are drawn with both ends at one elevation, and their type '
        'measures its diagram from the upper one':
            '{n} están dibujados con los dos extremos a la misma cota, y su '
            'tipo mide su diagrama desde el superior',
        '{n} is drawn with both ends at one elevation, and its type measures '
        'its diagram from the upper one':
            '{n} está dibujado con los dos extremos a la misma cota, y su '
            'tipo mide su diagrama desde el superior',
        '{n} do not cross it':
            '{n} no la cruzan',
        '{n} does not cross it':
            '{n} no la cruza',
        '{n} have no length: their head and tail coincide':
            '{n} no tienen longitud: su cabeza y su cola coinciden',
        '{n} has no length: its head and tail coincide':
            '{n} no tiene longitud: su cabeza y su cola coinciden',
        '{n} cross it at a point that falls in no slice':
            '{n} la cruzan en un punto que no cae en ninguna dovela',
        '{n} crosses it at a point that falls in no slice':
            '{n} la cruza en un punto que no cae en ninguna dovela',
        '{n} could not be priced at all':
            '{n} sin poder calcularse en absoluto',
        '{n} name a support class this build does not have':
            '{n} nombran una clase de soporte que esta versión no tiene',
        '{n} names a support class this build does not have':
            '{n} nombra una clase de soporte que esta versión no tiene',
        "Support '{name}' has its head at ({hx:.2f}, {hy:.2f}), on the "
        'stable side of the reported surface, and its tail at ({tx:.2f}, '
        '{ty:.2f}), inside the sliding mass. The head is the end at the '
        'slope FACE: the stripping length L_i is measured from it, the '
        'pullout length L_o from the tail, and the force under '
        "'{orientation}' is placed from the axis read head to tail. Drawn "
        'this way round all three are reversed. Check which end was clicked '
        'first before quoting this factor.':
            'El soporte «{name}» tiene la cabeza en ({hx:.2f}, {hy:.2f}), en '
            'el lado estable de la superficie informada, y la cola en '
            '({tx:.2f}, {ty:.2f}), dentro de la masa deslizante. La cabeza '
            'es el extremo de la cara del talud: desde ella se mide la '
            'longitud de descabezamiento L_i, la de arrancamiento L_o desde '
            'la cola, y la fuerza con orientación «{orientation}» se coloca '
            'a partir del eje leído de la cabeza a la cola. Dibujado al '
            'revés, las tres quedan invertidas. Comprueba qué extremo se '
            'pulsó primero antes de dar este factor.',
        "Support '{name}' has its head at ({hx:.2f}, {hy:.2f}), on the "
        'stable side of the reported surface, and its tail at ({tx:.2f}, '
        '{ty:.2f}), inside the sliding mass. The head is the end at the '
        'slope FACE: the stripping length L_i is measured from it, the '
        "pullout length L_o from the tail, and the force under 'the chosen "
        "orientation' is placed from the axis read head to tail. Drawn this "
        'way round all three are reversed. Check which end was clicked first '
        'before quoting this factor.':
            'El soporte «{name}» tiene la cabeza en ({hx:.2f}, {hy:.2f}), en '
            'el lado estable de la superficie informada, y la cola en '
            '({tx:.2f}, {ty:.2f}), dentro de la masa deslizante. La cabeza '
            'es el extremo de la cara del talud: desde ella se mide la '
            'longitud de descabezamiento L_i, la de arrancamiento L_o desde '
            'la cola, y la fuerza con la orientación elegida se coloca a '
            'partir del eje leído de la cabeza a la cola. Dibujado al revés, '
            'las tres quedan invertidas. Comprueba qué extremo se pulsó '
            'primero antes de dar este factor.',
        '{n} supports contributed only their axial capacity: shear_at raised '
        '{errors}, so the shear they declare was not counted. That is a '
        'defect in the support type rather than a property of the model, and '
        'the factor of safety is the one for less reinforcement than the '
        'model carries.':
            '{n} soportes aportaron solo su capacidad axial: shear_at lanzó '
            '{errors}, así que no se contó el cortante que declaran. Es un '
            'defecto del tipo de soporte y no una propiedad del modelo, y el '
            'factor de seguridad es el de menos refuerzo del que tiene el '
            'modelo.',
        '{n} support contributed only its axial capacity: shear_at raised '
        '{errors}, so the shear it declares was not counted. That is a '
        'defect in the support type rather than a property of the model, and '
        'the factor of safety is the one for less reinforcement than the '
        'model carries.':
            '{n} soporte aportó solo su capacidad axial: shear_at lanzó '
            '{errors}, así que no se contó el cortante que declara. Es un '
            'defecto del tipo de soporte y no una propiedad del modelo, y el '
            'factor de seguridad es el de menos refuerzo del que tiene el '
            'modelo.',
        '{silent} of the {total} supports placed put no force on the '
        'reported surface: {parts}. A support left out lowers no number and '
        'raises none, so the factor of safety is the one for the model '
        'without it. Check that these are the ones meant to be left out.':
            '{silent} de los {total} soportes colocados no aportan fuerza a '
            'la superficie informada: {parts}. Un soporte que se queda fuera '
            'no baja ni sube ningún número, así que el factor de seguridad '
            'es el del modelo sin ellos. Comprueba que son los que querías '
            'dejar fuera.',
        'The analysis could not price the reinforcement on the reported '
        'surface: {said}. A support left out lowers no number and raises '
        'none, so this factor of safety is the one for the slope without it.':
            'El análisis no pudo calcular el refuerzo en la superficie '
            'informada: {said}. Un soporte que se queda fuera no baja ni '
            'sube ningún número, así que este factor de seguridad es el del '
            'talud sin él.',
        "'{method}' is not a registered analysis method, so it was not "
        'computed. Available: {available}.':
            '«{method}» no es un método de análisis registrado, así que no '
            'se calculó. Disponibles: {available}.',
        '{n} slices entered with zero shear strength (slices {shown}): the '
        'effective normal stress the strength envelope was read at was '
        'negative, and the envelope has no strength at zero stress. The '
        'factor of safety counts no resistance on those bases.':
            '{n} dovelas entraron con resistencia al corte nula (dovelas '
            '{shown}): la tensión normal efectiva a la que se leyó la '
            'envolvente de resistencia era negativa, y la envolvente no '
            'tiene resistencia a tensión nula. El factor de seguridad no '
            'cuenta ninguna resistencia en esas bases.',
        '{n} slice entered with zero shear strength (slice {shown}): the '
        'effective normal stress the strength envelope was read at was '
        'negative, and the envelope has no strength at zero stress. The '
        'factor of safety counts no resistance on that base.':
            '{n} dovela entró con resistencia al corte nula (dovela '
            '{shown}): la tensión normal efectiva a la que se leyó la '
            'envolvente de resistencia era negativa, y la envolvente no '
            'tiene resistencia a tensión nula. El factor de seguridad no '
            'cuenta ninguna resistencia en esa base.',
        # v0.1.349 (D335) — the notes of a search and of Optimize Surfaces
        '{n} surfaces were discarded because the base rose above the ground '
        'surface between the two ends, so part of the sliding mass would be '
        'in the air. This is not a slice-count problem: more slices cannot '
        'put the base back under the ground. It happens where a surface '
        'follows a line that lies on the ground, such as a weak layer or a '
        'Block Search polyline along an exposed bench, and the line sits a '
        'little above the ground there.':
            'Se descartaron {n} superficies porque la base subió por encima '
            'de la superficie del terreno entre los dos extremos, así que '
            'parte de la masa deslizante quedaría en el aire. No es un '
            'problema del número de dovelas: más dovelas no devuelven la '
            'base bajo el terreno. Ocurre donde una superficie sigue una '
            'línea que está sobre el terreno, como una capa débil o una '
            'polilínea de búsqueda por bloques a lo largo de una berma '
            'expuesta, y la línea queda un poco por encima del terreno ahí.',
        '{n} surface were discarded because the base rose above the ground '
        'surface between the two ends, so part of the sliding mass would be '
        'in the air. This is not a slice-count problem: more slices cannot '
        'put the base back under the ground. It happens where a surface '
        'follows a line that lies on the ground, such as a weak layer or a '
        'Block Search polyline along an exposed bench, and the line sits a '
        'little above the ground there.':
            'Se descartó {n} superficie porque la base subió por encima de '
            'la superficie del terreno entre los dos extremos, así que parte '
            'de la masa deslizante quedaría en el aire. No es un problema '
            'del número de dovelas: más dovelas no devuelven la base bajo el '
            'terreno. Ocurre donde una superficie sigue una línea que está '
            'sobre el terreno, como una capa débil o una polilínea de '
            'búsqueda por bloques a lo largo de una berma expuesta, y la '
            'línea queda un poco por encima del terreno ahí.',
        '{n} with an end above it':
            '{n} con un extremo por encima',
        '{n} with an end below the ground, which would have given its end '
        'slice a vertical face with no strength (the reference calls such a '
        'surface -101: one intersection with the slope)':
            '{n} con un extremo bajo el terreno, que habría dado a su dovela '
            'extrema una cara vertical sin resistencia (la referencia llama '
            '-101 a una superficie así: un solo corte con el talud)',
        '{n} polyline surfaces were discarded because an end was not on the '
        'ground surface: {parts}. This is not a slice-count problem: the '
        'first and last vertices of a polyline have to lie on the ground.':
            'Se descartaron {n} superficies poligonales porque un extremo no '
            'estaba sobre la superficie del terreno: {parts}. No es un '
            'problema del número de dovelas: el primer y el último vértice '
            'de una polilínea tienen que estar sobre el terreno.',
        '{n} polyline surface were discarded because an end was not on the '
        'ground surface: {parts}. This is not a slice-count problem: the '
        'first and last vertices of a polyline have to lie on the ground.':
            'Se descartó {n} superficie poligonal porque un extremo no '
            'estaba sobre la superficie del terreno: {parts}. No es un '
            'problema del número de dovelas: el primer y el último vértice '
            'de una polilínea tienen que estar sobre el terreno.',
        'Minimum Area {value:g}':
            'Área mínima {value:g}',
        # v0.1.367 (D346) -- un filtro por defecto se dice como tal
        "Minimum Area {value:g} (the search's default, not a setting of "
        "this model)":
            'Área mínima {value:g} (valor por defecto de la búsqueda, no un '
            'ajuste de este modelo)',
        'Minimum Depth {value:g}':
            'Profundidad mínima {value:g}',
        'Minimum Elevation {value:g}':
            'Cota mínima {value:g}',
        'Slope Limits {windows}':
            'Límites del talud {windows}',
        'no reason declared':
            'no se declaró ningún motivo',
        'no reason declared.':
            'no se declaró ningún motivo.',
        'No trial surface gave a valid factor of safety ({total} '
        'generated).{priced}{refused} Anything else was refused before it '
        'could be priced, for reasons this search does not record.':
            'Ninguna superficie de tanteo dio un factor de seguridad válido '
            '({total} generadas).{priced}{refused} Todo lo demás se rechazó '
            'antes de poder calcularse, por motivos que esta búsqueda no '
            'registra.',
        ' {n} were priced and gave none; the census of invalid surfaces has '
        'their codes.':
            ' Se calcularon {n} y no dieron ninguno; el censo de superficies '
            'no válidas tiene sus códigos.',
        ' {n} was priced and gave none; the census of invalid surfaces has '
        'their codes.':
            ' Se calculó {n} y no dio ninguno; el censo de superficies no '
            'válidas tiene sus códigos.',
        ' Refused before pricing: {parts}.':
            ' Rechazadas antes de calcularse: {parts}.',
        '{n} slice bases sat on the edge of the model, within the resolution '
        'of its own geometry, and were taken as being inside it. Nothing was '
        'discarded for this. It happens where a slip surface daylights '
        'exactly on a vertex of the External Boundary.':
            '{n} bases de dovela quedaron en el borde del modelo, dentro de '
            'la resolución de su propia geometría, y se tomaron como dentro '
            'de él. No se descartó nada por esto. Ocurre donde una '
            'superficie de rotura aflora justo en un vértice del contorno '
            'exterior.',
        '{n} slice base sat on the edge of the model, within the resolution '
        'of its own geometry, and was taken as being inside it. Nothing was '
        'discarded for this. It happens where a slip surface daylights '
        'exactly on a vertex of the External Boundary.':
            '{n} base de dovela quedó en el borde del modelo, dentro de la '
            'resolución de su propia geometría, y se tomó como dentro de él. '
            'No se descartó nada por esto. Ocurre donde una superficie de '
            'rotura aflora justo en un vértice del contorno exterior.',
        '{n} ended on an inadmissible surface':
            '{n} acabaron en una superficie inadmisible',
        '{n} started from a surface the method has no factor of safety for '
        '({reason})':
            '{n} partieron de una superficie para la que el método no tiene '
            'factor de seguridad ({reason})',
        '{n} could not evaluate the starting surface at all':
            '{n} no pudieron evaluar en absoluto la superficie de partida',
        'The snapped surface could not be evaluated; the unsnapped one is '
        'reported.':
            'La superficie ajustada no se pudo evaluar; se informa la que no '
            'se ajustó.',
        'The starting surface was evaluated and has no factor of safety: '
        '{reason}. That is not missing data, it is the answer.':
            'La superficie de partida se evaluó y no tiene factor de '
            'seguridad: {reason}. No es un dato que falte, es la respuesta.',
        # v0.1.493 (D436) -- the start of Optimize refused for a known reason
        'The optimisation cannot start from this surface, because {reason}':
            'La optimización no puede partir de esta superficie, porque '
            '{reason}',
        'The starting surface could not be evaluated: the slicer refused it '
        'whole. A polyline that rises above the ground anywhere is refused '
        'entirely, so a vertex a ten-thousandth over the profile is enough.':
            'La superficie de partida no se pudo evaluar: el divisor en '
            'dovelas la rechazó entera. Una polilínea que sube por encima '
            'del terreno en cualquier punto se rechaza entera, así que basta '
            'un vértice una diezmilésima por encima del perfil.',
        '{initial:.4f} → {final:.4f} ({improvement:+.4f}) in {iterations} '
        'evaluations, {accepted} accepted':
            '{initial:.4f} → {final:.4f} ({improvement:+.4f}) en '
            '{iterations} evaluaciones, {accepted} aceptadas',
        # v0.1.532 (D472) -- a walk that did not evaluate a single trial
        'The walk did not evaluate a single surface: the {drawn} trial '
        'surfaces it drew in {passes} passes were all turned away before '
        'being evaluated ({parts}). The walk ends where it started, and '
        'nothing shows that the start is optimal.':
            'El recorrido no evaluó ni una superficie: las {drawn} de tanteo '
            'que generó en {passes} pasadas se descartaron todas antes de '
            'evaluarse ({parts}). El recorrido acaba donde empezó, y nada '
            'indica que la de partida sea la óptima.',
        '{n} because x did not keep increasing along the surface':
            '{n} porque la x dejaba de crecer a lo largo de la superficie',
        '{n} because a concave bend exceeded the ceiling of {ceiling:g}°':
            '{n} porque un quiebro cóncavo pasaba del límite de {ceiling:g}°',
        '{n} because they bent concave, and with Maximum Concave Angle '
        'unticked no concave bend is allowed at all (ticking it lets the walk '
        'try them)':
            '{n} porque se quebraban en cóncavo, y con «Ángulo cóncavo '
            'máximo» desmarcado no se admite ningún quiebro cóncavo (al '
            'marcarlo, el recorrido puede probarlos)',
        '{n} because a free end fell off the ground surface':
            '{n} porque un extremo libre caía fuera de la superficie del '
            'terreno',
        'Optimize Surfaces did not evaluate a single trial surface in {n} of '
        'its {walked} walks: what is reported for those is the surface the '
        'search found, not refined and not shown to be optimal. {first}':
            'Optimizar superficies no evaluó ni una superficie de tanteo en '
            '{n} de sus {walked} recorridos: lo que se informa de ellos es la '
            'superficie que encontró la búsqueda, sin refinar y sin que nada '
            'indique que sea la óptima. {first}',
        'Optimize Surfaces did not evaluate a single trial surface: what is '
        'reported is the surface the search found, not refined and not shown '
        'to be optimal. {first}':
            'Optimizar superficies no evaluó ni una superficie de tanteo: lo '
            'que se informa es la superficie que encontró la búsqueda, sin '
            'refinar y sin que nada indique que sea la óptima. {first}',
        'its critical surface is the one the {source} search found: '
        "evaluated with this method it gives {factor:.4f}, below the "
        "{own:.4f} of this method's own search.":
            'su superficie crítica es la que encontró la búsqueda de '
            '{source}: evaluada con este método da {factor:.4f}, por debajo del '
            '{own:.4f} de la búsqueda propia de este método.',
        'Optimize Surfaces left out {n} surface(s) clipped onto a weak '
        'layer: the walk moves the base of such a surface, and this base is '
        'not a polyline. What is reported for them is what the search '
        'itself found.':
            'Optimizar superficies dejó fuera {n} superficie(s) recortadas por '
            'una capa débil: el recorrido mueve la base de esa superficie, y '
            'esta base no es una poligonal. Lo que se informa de ellas es lo '
            'que encontró la propia búsqueda.',
        'Optimisation needs at least three vertices: there is nothing to '
        'move on a two-point surface.':
            'La optimización necesita al menos tres vértices: en una '
            'superficie de dos puntos no hay nada que mover.',
        'Unknown optimisation technique {technique!r}: it has to be one of '
        '{choices}.':
            'Técnica de optimización desconocida {technique!r}: tiene que '
            'ser una de {choices}.',
        'Optimize Surfaces walked {walked} surface(s) and {lost} came back '
        'unusable: {parts}. Those walks contributed nothing, and what is '
        'reported is what the search itself found.':
            'Optimizar superficies recorrió {walked} superficie(s) y {lost} '
            'volvieron inservibles: {parts}. Esos recorridos no aportaron '
            'nada, y lo que se informa es lo que encontró la propia '
            'búsqueda.',
        '{n} surfaces were discarded because a slice base fell in a region '
        'whose material no longer exists. Assign that region another '
        'material (Properties > Assign Materials).':
            'Se descartaron {n} superficies porque la base de una dovela '
            'cayó en una región cuyo material ya no existe. Asigna otro '
            'material a esa región (Propiedades > Asignar materiales).',
        '{n} surface were discarded because a slice base fell in a region '
        'whose material no longer exists. Assign that region another '
        'material (Properties > Assign Materials).':
            'Se descartó {n} superficie porque la base de una dovela cayó en '
            'una región cuyo material ya no existe. Asigna otro material a '
            'esa región (Propiedades > Asignar materiales).',
        '{n} surfaces were discarded because a slice base fell outside the '
        'External Boundary, where there is no soil to give it strength. This '
        'is not a slice-count problem: the surfaces left the model. Check '
        'the extent of the External Boundary against the search area.':
            'Se descartaron {n} superficies porque la base de una dovela '
            'cayó fuera del contorno exterior, donde no hay terreno que le '
            'dé resistencia. No es un problema del número de dovelas: las '
            'superficies salieron del modelo. Comprueba la extensión del '
            'contorno exterior frente al área de búsqueda.',
        '{n} surface were discarded because a slice base fell outside the '
        'External Boundary, where there is no soil to give it strength. This '
        'is not a slice-count problem: the surfaces left the model. Check '
        'the extent of the External Boundary against the search area.':
            'Se descartó {n} superficie porque la base de una dovela cayó '
            'fuera del contorno exterior, donde no hay terreno que le dé '
            'resistencia. No es un problema del número de dovelas: las '
            'superficies salieron del modelo. Comprueba la extensión del '
            'contorno exterior frente al área de búsqueda.',
        'The Grid Search was to be split across {workers} processes and ran '
        'in one, because the process pool failed ({error_type}: {error}). '
        'The result is the same; only the time is not.':
            'La búsqueda por rejilla iba a repartirse en {workers} procesos '
            'y corrió en uno, porque falló el grupo de procesos '
            '({error_type}: {error}). El resultado es el mismo; solo el '
            'tiempo no.',
        '{n} with the base above the ground':
            '{n} con la base por encima del terreno',
        '{n} with an end off the ground':
            '{n} con un extremo fuera del terreno',
        '{n} removed by the focus objects':
            '{n} quitadas por los objetos de foco',
        '{n} that left the model':
            '{n} que salieron del modelo',
        '{n} circles that do not cut the ground twice':
            '{n} círculos que no cortan dos veces el terreno',
        '{n} circle that do not cut the ground twice':
            '{n} círculo que no corta dos veces el terreno',
        # v0.1.495 (D434)
        '{n} circles of grid centres with no valid radius':
            '{n} círculos de centros de la rejilla sin ningún radio válido',
        '{n} circle of a grid centre with no valid radius':
            '{n} círculo de un centro de la rejilla sin ningún radio válido',
        # v0.1.445 (D420)
        '{n} circles that leave the External Boundary between their '
        'crossings with the ground':
            '{n} círculos que salen del contorno exterior entre sus cortes '
            'con el terreno',
        '{n} circle that leaves the External Boundary between its crossings '
        'with the ground':
            '{n} círculo que sale del contorno exterior entre sus cortes con '
            'el terreno',
        '{n} that crossed a region with no material':
            '{n} que cruzaron una región sin material',
        '{n} with an end outside the Slope Limits':
            '{n} con un extremo fuera de los límites del talud',
        '{n} with an end outside the Slope Limits {windows}':
            '{n} con un extremo fuera de los límites del talud {windows}',
        '{n} with an end outside the Slope Limits [{lo:g}, {hi:g}]':
            '{n} con un extremo fuera de los límites del talud [{lo:g}, '
            '{hi:g}]',
        '{n} with an end outside the Slope Limits [{lo1:g}, {hi1:g}] and '
        '[{lo2:g}, {hi2:g}]':
            '{n} con un extremo fuera de los límites del talud [{lo1:g}, '
            '{hi1:g}] y [{lo2:g}, {hi2:g}]',
        '{n} that the slicer refused':
            '{n} que el divisor en dovelas rechazó',
        'the surface was not analysed: between its two ends its base rises '
        'above the ground surface, so part of the mass would be in the air.':
            'la superficie no se analizó: entre sus dos extremos su base '
            'sube por encima de la superficie del terreno, así que parte de '
            'la masa quedaría en el aire.',
        'the surface does not cut the model, so there is nothing to price.':
            'la superficie no corta el modelo, así que no hay nada que '
            'calcular.',
        'the surface was not analysed: its first or last vertex is above the '
        'ground. Put both ends on the ground surface.':
            'la superficie no se analizó: su primer o su último vértice está '
            'por encima del terreno. Pon los dos extremos sobre la '
            'superficie del terreno.',
        'the surface was not analysed: its first or last vertex is below the '
        "ground, so it meets the slope only once (the reference's error "
        '-101) and its end slice would have a vertical face with no '
        'strength. Put both ends on the ground surface.':
            'la superficie no se analizó: su primer o su último vértice está '
            'bajo el terreno, así que solo corta el talud una vez (el error '
            '-101 de la referencia) y su dovela extrema tendría una cara '
            'vertical sin resistencia. Pon los dos extremos sobre la '
            'superficie del terreno.',
        'the surface was not analysed: it dips below the External Boundary.':
            'la superficie no se analizó: baja por debajo del contorno '
            'exterior.',
        'the surface was not analysed: the circle does not cut the ground '
        "surface twice (the reference's error -101).":
            'la superficie no se analizó: el círculo no corta dos veces la '
            'superficie del terreno (el error -101 de la referencia).',
        # v0.1.445 (D420) -- what the circle's chords fell for
        'the surface was not analysed: between its two crossings with the '
        'ground the circle runs outside the External Boundary, so part of '
        "the mass would not be soil (the reference's error -103). Composite "
        'Surfaces makes a circle follow the base of the External Boundary '
        'instead.':
            'la superficie no se analizó: entre sus dos cortes con el terreno '
            'el círculo pasa por fuera del contorno exterior, así que parte '
            'de la masa no sería terreno (el error -103 de la referencia). '
            'Con la opción «Superficies compuestas», el círculo sigue la '
            'base del contorno exterior.',
        'the surface was not analysed: the circle turns back above its centre '
        '(reverse curvature), and the vertical tension crack that would end '
        'it falls outside the model: the arc leaves through a side of the '
        "External Boundary (the reference's error -103).":
            'la superficie no se analizó: el círculo vuelve sobre sí mismo '
            'por encima de su centro (curvatura inversa), y la grieta de '
            'tracción vertical que lo cerraría cae fuera del modelo: el arco '
            'sale por un lado del contorno exterior (el error -103 de la '
            'referencia).',
        'the surface was not analysed: the circle turns back above its centre '
        '(reverse curvature), and "Create tension crack for reverse '
        'curvature" is off in Surface Options (the Grid Search and Slope '
        'Search panels), so such a circle is discarded.':
            'la superficie no se analizó: el círculo vuelve sobre sí mismo '
            'por encima de su centro (curvatura inversa), y «Crear grieta de '
            'tracción por curvatura inversa» está desactivada en Opciones de '
            'superficie (paneles Búsqueda por rejilla y Búsqueda de talud), '
            'así que un círculo así se descarta.',
        'the surface was not analysed: the circle turns back above its centre '
        '(reverse curvature), and there is no place for the vertical tension '
        'crack that would end it.':
            'la superficie no se analizó: el círculo vuelve sobre sí mismo '
            'por encima de su centro (curvatura inversa), y no hay sitio para '
            'la grieta de tracción vertical que lo cerraría.',
        'the surface was not analysed: the sliding mass lies entirely within '
        'the zone of the Tension Crack boundary, where the soil has no '
        'strength, so there is no slip surface to analyse.':
            'la superficie no se analizó: la masa deslizante queda entera '
            'dentro de la zona del contorno de grieta de tracción, donde el '
            'terreno no tiene resistencia, así que no hay superficie de '
            'rotura que analizar.',
        # v0.1.446 (D403) -- the ceiling of a weak-layer clip, and the door
        # of one surface with no reason and filters active
        'the surface was not analysed: a weak layer clips it, and the base '
        'of one of its slices is steeper than the "Maximum base angle on '
        'weak-layer clips" of Project Settings > Advanced.':
            'la superficie no se analizó: una capa débil la recorta, y la '
            'base de una de sus dovelas es más empinada que el «Ángulo máximo '
            'de base en recortes de capa débil» de Ajustes de proyecto > '
            'Avanzado.',
        'the surface was not analysed: a focus object of the search excludes '
        'it.':
            'la superficie no se analizó: un objeto de foco de la búsqueda la '
            'excluye.',
        'the surface was not analysed, and no reason was recorded; filters '
        'active that can remove it: {filters}.':
            'la superficie no se analizó y no se registró ningún motivo; '
            'filtros activos que pueden quitarla: {filters}.',
        # v0.1.445 (D420) -- the reasons of the census that leave no
        # evaluation, which the interpretation window now lists
        'an end of the polyline is not on the ground surface':
            'un extremo de la polilínea no está sobre la superficie del '
            'terreno',
        'the base rises above the ground surface between the ends':
            'la base sube por encima de la superficie del terreno entre los '
            'extremos',
        'an end daylights outside the Slope Limits':
            'un extremo aflora fuera de los límites del talud',
        'the circle does not cut the ground surface twice':
            'el círculo no corta dos veces la superficie del terreno',
        # v0.1.495 (D434)
        'the circle is one of a grid centre with no valid radius':
            'el círculo es de un centro de la rejilla sin ningún radio '
            'válido',
        'the circle leaves the External Boundary between its crossings with '
        'the ground':
            'el círculo sale del contorno exterior entre sus cortes con el '
            'terreno',
        'the surface was not analysed: a slice base fell in a region whose '
        'material no longer exists.':
            'la superficie no se analizó: la base de una dovela cayó en una '
            'región cuyo material ya no existe.',
        'the surface was not analysed: a slice base fell outside the '
        'External Boundary, where there is no soil.':
            'la superficie no se analizó: la base de una dovela cayó fuera '
            'del contorno exterior, donde no hay terreno.',
        'the surface was not analysed: an end daylights outside the Slope '
        'Limits.':
            'la superficie no se analizó: un extremo aflora fuera de los '
            'límites del talud.',
        'the surface was not analysed: the slicer refused it (more mandatory '
        'cuts than slices, a degenerate width or a tension crack it could '
        'not place).':
            'la superficie no se analizó: el divisor en dovelas la rechazó '
            '(más cortes obligados que dovelas, un ancho degenerado o una '
            'grieta de tracción que no pudo colocar).',
        '{n} of the {total} surfaces this search formed could not be sliced '
        'and were dropped. Every vertex of a surface is a mandatory slice '
        'boundary, so a surface needs at least as many slices as it has '
        'segments, and every material boundary and water table it crosses '
        'adds one more; this analysis uses {num_slices}. The surfaces lost '
        'are the ones that cross the most layers, so this is not an even '
        'thinning of the search. Use more slices, or fewer vertices per '
        'surface.':
            '{n} de las {total} superficies que formó esta búsqueda no se '
            'pudieron dividir en dovelas y se descartaron. Cada vértice de '
            'una superficie es un límite obligado de dovela, así que una '
            'superficie necesita al menos tantas dovelas como segmentos '
            'tiene, y cada contorno de material y cada nivel freático que '
            'cruza añade una más; este análisis usa {num_slices}. Las '
            'superficies perdidas son las que cruzan más capas, así que no '
            'es un aclarado uniforme de la búsqueda. Usa más dovelas o menos '
            'vértices por superficie.',
        '{n} of the {total} surfaces this search formed could not be sliced '
        'and were dropped. Each circle is converted into {vertices} '
        'vertices, which is {segments} straight segments, and this analysis '
        'uses {num_slices} slices; every vertex is a mandatory slice '
        'boundary, and material boundaries and the water table take slices '
        'of their own. The surfaces lost are the ones that cross the most '
        'layers, so this is not an even thinning of the search. Use fewer '
        'vertices or more slices.':
            '{n} de las {total} superficies que formó esta búsqueda no se '
            'pudieron dividir en dovelas y se descartaron. Cada círculo se '
            'convierte en {vertices} vértices, que son {segments} segmentos '
            'rectos, y este análisis usa {num_slices} dovelas; cada vértice '
            'es un límite obligado de dovela, y los contornos de material y '
            'el nivel freático se llevan dovelas propias. Las superficies '
            'perdidas son las que cruzan más capas, así que no es un '
            'aclarado uniforme de la búsqueda. Usa menos vértices o más '
            'dovelas.',
        'Maximum number of minima:': 'Número máximo de mínimos:',
        'Report at most this many minima, the ones with the lowest factor of '
        'safety. Optimize Surfaces then walks only those.':
            'Informa como mucho de este número de mínimos, los de menor factor '
            'de seguridad. La optimización de superficies recorre solo esos.',
        'Only minima with factor of safety below:':
            'Solo mínimos con factor de seguridad menor que:',
        'Report only the minima whose factor of safety is below this value.':
            'Informa solo de los mínimos cuyo factor de seguridad es menor que '
            'este valor.',
        '{n} user-defined circular surfaces were not analysed: the Surface '
        'Type of this analysis is Non-Circular, and one analysis carries one '
        'Surface Type. Set Surface Options -> Surface Type = Circular to '
        'include them.':
            'No se analizaron {n} superficies circulares definidas por el '
            'usuario porque el tipo de superficie de este análisis es no '
            'circular, y un análisis lleva un solo tipo de superficie. Pon '
            'Opciones de superficie -> Tipo de superficie = Circular para '
            'incluirlas.',
        '{n} user-defined circular surface was not analysed: the Surface '
        'Type of this analysis is Non-Circular, and one analysis carries one '
        'Surface Type. Set Surface Options -> Surface Type = Circular to '
        'include it.':
            'No se analizó {n} superficie circular definida por el usuario '
            'porque el tipo de superficie de este análisis es no circular, y '
            'un análisis lleva un solo tipo de superficie. Pon Opciones de '
            'superficie -> Tipo de superficie = Circular para incluirla.',
        'The user-defined surface at centre ({x:.4g}, {y:.4g}) with radius '
        '{r:.4g} has no factor of safety: {reason}':
            'La superficie definida por el usuario con centro en ({x:.4g}, '
            '{y:.4g}) y radio {r:.4g} no tiene factor de seguridad: {reason}',
        'The user-defined surface at centre ({x:.4g}, {y:.4g}) with radius '
        '{r:.4g} produced no result, so it is not in the reported '
        'population. No surface filter is active on this run, so the circle '
        'does not meet the ground twice inside the External Boundary.':
            'La superficie definida por el usuario con centro en ({x:.4g}, '
            '{y:.4g}) y radio {r:.4g} no dio ningún resultado, así que no '
            'está en la población informada. No hay ningún filtro de '
            'superficies activo en este cálculo, así que el círculo no corta '
            'dos veces el terreno dentro del contorno exterior.',
        'The user-defined surface at centre ({x:.4g}, {y:.4g}) with radius '
        '{r:.4g} produced no result, so it is not in the reported '
        'population. Filters active on this run that can remove it: '
        '{filters}.':
            'La superficie definida por el usuario con centro en ({x:.4g}, '
            '{y:.4g}) y radio {r:.4g} no dio ningún resultado, así que no '
            'está en la población informada. Filtros activos en este cálculo '
            'que pueden quitarla: {filters}.',
        # v0.1.367 (D346) -- el motivo, cuando la búsqueda lo sabe
        'The user-defined surface at centre ({x:.4g}, {y:.4g}) with radius '
        '{r:.4g} produced no result, so it is not in the reported '
        'population. It does not cut the ground surface twice inside the '
        'External Boundary, so there is no sliding mass to analyse.':
            'La superficie definida por el usuario con centro en ({x:.4g}, '
            '{y:.4g}) y radio {r:.4g} no dio ningún resultado, así que no '
            'está en la población informada. No corta dos veces el terreno '
            'dentro del contorno exterior, así que no hay ninguna masa '
            'deslizante que analizar.',
        # v0.1.444 (D402) — el círculo que una comprobación rechaza, con las
        # palabras de la polilínea (v0.1.427)
        'The user-defined surface at centre ({x:.4g}, {y:.4g}) with radius '
        '{r:.4g} has a factor of safety of {factor:.4g}, but the '
        'post-analysis checks reject it, so it cannot be the critical '
        'surface: {reason}':
            'La superficie definida por el usuario con centro en ({x:.4g}, '
            '{y:.4g}) y radio {r:.4g} tiene un factor de seguridad de '
            '{factor:.4g}, pero las comprobaciones posteriores al cálculo '
            'la rechazan, así que no puede ser la superficie crítica: '
            '{reason}',
        # v0.1.634 (D492) — lo mismo, cuando el proyecto admite que lo sea
        'The user-defined surface at centre ({x:.4g}, {y:.4g}) with radius '
        '{r:.4g} has a factor of safety of {factor:.4g}, but the '
        'post-analysis checks reject it: {reason}':
            'La superficie definida por el usuario con centro en ({x:.4g}, '
            '{y:.4g}) y radio {r:.4g} tiene un factor de seguridad de '
            '{factor:.4g}, pero las comprobaciones posteriores al cálculo '
            'la rechazan: {reason}',
        'The user-defined surface at centre ({x:.4g}, {y:.4g}) with radius '
        '{r:.4g} produced no result, so it is not in the reported '
        'population. The search says why: {reason}':
            'La superficie definida por el usuario con centro en ({x:.4g}, '
            '{y:.4g}) y radio {r:.4g} no dio ningún resultado, así que no '
            'está en la población informada. La búsqueda dice por qué: '
            '{reason}',
        'The surface reported for this method is one the user defined by '
        'hand (centre ({x:.4g}, {y:.4g}), radius {r:.4g}), not one the '
        'search generated.':
            'La superficie informada para este método es una que el usuario '
            'definió a mano (centro en ({x:.4g}, {y:.4g}), radio {r:.4g}), '
            'no una que generase la búsqueda.',
        # v0.1.427 (D357) — las superficies no circulares dibujadas a mano
        '{n} user-defined non-circular surfaces were not analysed: the '
        'Surface Type of this analysis is Circular, and one analysis '
        'carries one Surface Type. Set Surface Options -> Surface Type = '
        'Non-Circular to include them.':
            'No se analizaron {n} superficies no circulares definidas por'
            ' el usuario porque el tipo de superficie de este análisis es'
            ' circular, y un análisis lleva un solo tipo de superficie. '
            'Pon Opciones de superficie -> Tipo de superficie = No '
            'circular para incluirlas.',
        '{n} user-defined non-circular surface was not analysed: the '
        'Surface Type of this analysis is Circular, and one analysis '
        'carries one Surface Type. Set Surface Options -> Surface Type = '
        'Non-Circular to include it.':
            'No se analizó {n} superficie no circular definida por el '
            'usuario porque el tipo de superficie de este análisis es '
            'circular, y un análisis lleva un solo tipo de superficie. '
            'Pon Opciones de superficie -> Tipo de superficie = No '
            'circular para incluirla.',
        'The user-defined non-circular surface {k} ({nv} vertices, from '
        '({x0:.4g}, {y0:.4g}) to ({x1:.4g}, {y1:.4g})) produced no '
        'result, so it is not in the reported population. No surface '
        'filter is active on this run, and the search recorded no reason.':
            'La superficie no circular {k} definida por el usuario ({nv} '
            'vértices, de ({x0:.4g}, {y0:.4g}) a ({x1:.4g}, {y1:.4g})) no'
            ' dio ningún resultado, así que no está en la población '
            'informada. No hay ningún filtro de superficies activo en '
            'este cálculo, y la búsqueda no anotó ningún motivo.',
        'The user-defined non-circular surface {k} ({nv} vertices, from '
        '({x0:.4g}, {y0:.4g}) to ({x1:.4g}, {y1:.4g})) produced no '
        'result, so it is not in the reported population. Filters active '
        'on this run that can remove it: {filters}.':
            'La superficie no circular {k} definida por el usuario ({nv} '
            'vértices, de ({x0:.4g}, {y0:.4g}) a ({x1:.4g}, {y1:.4g})) no'
            ' dio ningún resultado, así que no está en la población '
            'informada. Filtros activos en este cálculo que pueden '
            'quitarla: {filters}.',
        'The user-defined non-circular surface {k} ({nv} vertices, from '
        '({x0:.4g}, {y0:.4g}) to ({x1:.4g}, {y1:.4g})) produced no '
        'result, so it is not in the reported population. The search says'
        ' why: {reason}':
            'La superficie no circular {k} definida por el usuario ({nv} '
            'vértices, de ({x0:.4g}, {y0:.4g}) a ({x1:.4g}, {y1:.4g})) no'
            ' dio ningún resultado, así que no está en la población '
            'informada. La búsqueda dice por qué: {reason}',
        'The user-defined non-circular surface {k} ({nv} vertices, from '
        '({x0:.4g}, {y0:.4g}) to ({x1:.4g}, {y1:.4g})) has no factor of '
        'safety: {reason}':
            'La superficie no circular {k} definida por el usuario ({nv} '
            'vértices, de ({x0:.4g}, {y0:.4g}) a ({x1:.4g}, {y1:.4g})) no'
            ' tiene factor de seguridad: {reason}',
        'The surface reported for this method is one the user defined by '
        'hand (non-circular surface {k}: {nv} vertices, from ({x0:.4g}, '
        '{y0:.4g}) to ({x1:.4g}, {y1:.4g})), not one the search '
        'generated.':
            'La superficie informada para este método es una que el '
            'usuario definió a mano (la superficie no circular {k}: {nv} '
            'vértices, de ({x0:.4g}, {y0:.4g}) a ({x1:.4g}, {y1:.4g})), '
            'no una que generase la búsqueda.',
        'The user-defined non-circular surface {k} ({nv} vertices, from '
        '({x0:.4g}, {y0:.4g}) to ({x1:.4g}, {y1:.4g})) has an end off the'
        ' External Boundary: ({ox:g}, {oy:g}) was moved to the nearest '
        'point of it, ({nx:g}, {ny:g}), {d:g} away, before it was '
        'analysed.':
            'La superficie no circular {k} definida por el usuario ({nv} '
            'vértices, de ({x0:.4g}, {y0:.4g}) a ({x1:.4g}, {y1:.4g})) '
            'tiene un extremo fuera del contorno exterior: ({ox:g}, '
            '{oy:g}) se llevó a su punto más cercano, ({nx:g}, {ny:g}), a'
            ' {d:g}, antes de analizarla.',
        'The user-defined non-circular surface {k} ({nv} vertices, from '
        '({x0:.4g}, {y0:.4g}) to ({x1:.4g}, {y1:.4g})) was not analysed: '
        'moving its ends onto the External Boundary would make x stop '
        'increasing. Give ends on the ground surface.':
            'La superficie no circular {k} definida por el usuario ({nv} '
            'vértices, de ({x0:.4g}, {y0:.4g}) a ({x1:.4g}, {y1:.4g})) no'
            ' se analizó: llevar sus extremos al contorno exterior haría '
            'que x dejase de crecer. Da extremos sobre el terreno.',
        'The user-defined non-circular surface {k} ({nv} vertices, from '
        '({x0:.4g}, {y0:.4g}) to ({x1:.4g}, {y1:.4g})) was not analysed: '
        'it is not a slip surface the engine can slice, because it does '
        'not advance in x from one end to the other (a step back in x, a '
        'vertical segment, fewer than two points or a coordinate that is '
        'not a number). Delete it and draw it again.':
            'La superficie no circular {k} definida por el usuario ({nv} '
            'vértices, de ({x0:.4g}, {y0:.4g}) a ({x1:.4g}, {y1:.4g})) no'
            ' se analizó: no es una superficie de rotura que el motor '
            'pueda dividir en dovelas, porque no avanza en x de un '
            'extremo al otro (un retroceso en x, un tramo vertical, menos'
            ' de dos puntos o una coordenada que no es un número). '
            'Bórrala y dibújala de nuevo.',
        'The user-defined non-circular surface {k} ({nv} vertices, from '
        '({x0:.4g}, {y0:.4g}) to ({x1:.4g}, {y1:.4g})) has a factor of '
        'safety of {factor:.4g}, but the post-analysis checks reject it, '
        'so it cannot be the critical surface: {reason}':
            'La superficie no circular {k} definida por el usuario ({nv} '
            'vértices, de ({x0:.4g}, {y0:.4g}) a ({x1:.4g}, {y1:.4g})) '
            'tiene un factor de seguridad de {factor:.4g}, pero las '
            'comprobaciones posteriores al cálculo la rechazan, así que '
            'no puede ser la superficie crítica: {reason}',
        'The user-defined non-circular surface {k} ({nv} vertices, from '
        '({x0:.4g}, {y0:.4g}) to ({x1:.4g}, {y1:.4g})) has a factor of '
        'safety of {factor:.4g}, but the post-analysis checks reject it: '
        '{reason}':
            'La superficie no circular {k} definida por el usuario ({nv} '
            'vértices, de ({x0:.4g}, {y0:.4g}) a ({x1:.4g}, {y1:.4g})) '
            'tiene un factor de seguridad de {factor:.4g}, pero las '
            'comprobaciones posteriores al cálculo la rechazan: {reason}',
        # v0.1.465 (D357)
        'The user-defined non-circular surface {k} ({nv} vertices, from '
        '({x0:.4g}, {y0:.4g}) to ({x1:.4g}, {y1:.4g})) carries {count} datum '
        "(data) of Sarma's method per vertex that the rule refuses (not an "
        'interior vertex, an angle that is not a number or is horizontal, a '
        'cohesion without its friction angle or out of range): its faces '
        'took the policy and the face strength of the settings.':
            'La superficie no circular {k} definida por el usuario ({nv} '
            'vértices, de ({x0:.4g}, {y0:.4g}) a ({x1:.4g}, {y1:.4g})) '
            'lleva {count} dato(s) del método de Sarma por vértice que la '
            'regla rechaza (no es un vértice interior, un ángulo que no es '
            'un número o es horizontal, una cohesión sin su ángulo de '
            'rozamiento o fuera de rango): sus caras tomaron la política y '
            'la resistencia de cara de los ajustes.',
        'The user-defined non-circular surface {k} ({nv} vertices, from '
        '({x0:.4g}, {y0:.4g}) to ({x1:.4g}, {y1:.4g})) has {count} datum '
        "(data) of Sarma's method given at vertices that did not reach the "
        'surface analysed (a crack cut the vertex off): its faces took the '
        'policy and the face strength of the settings.':
            'La superficie no circular {k} definida por el usuario ({nv} '
            'vértices, de ({x0:.4g}, {y0:.4g}) a ({x1:.4g}, {y1:.4g})) '
            'tiene {count} dato(s) del método de Sarma dados en vértices que '
            'no llegaron a la superficie analizada (una grieta cortó el '
            'vértice): sus caras tomaron la política y la resistencia de '
            'cara de los ajustes.',
        'A surface clipped by a weak layer was discarded: its steepest slice '
        'base is {angle:.1f} deg, past the {limit:.0f} deg ceiling in '
        'Project Settings > Advanced.':
            'Se descartó una superficie recortada por una capa débil: la '
            'base de dovela más empinada está a {angle:.1f}°, por encima del '
            'tope de {limit:.0f}° de Ajustes de proyecto > Avanzado.',
        # v0.1.350 (D335) — the refusals of the settings and of the model
        ' (both in Group ID {group})':
            ' (los dos en el identificador de grupo {group})',
        ' Give them different Group IDs to search them separately.':
            ' Dales identificadores de grupo distintos para buscarlos por '
            'separado.',
        ' To search them separately, turn Multiple Groups on and give them '
        'different Group IDs.':
            ' Para buscarlos por separado, activa Grupos múltiples y dales '
            'identificadores de grupo distintos.',
        '{other} overlaps the lateral extent of the Block Search Polyline '
        '{polyline} (x from {lo:g} to {hi:g}){where}. This is not allowed: '
        'the trial surface follows the polyline between its two points, and '
        'a vertex of another object inside that range would cut the '
        'stretch.{way_out}':
            '{other} se solapa con la extensión lateral de la polilínea de '
            'búsqueda por bloques {polyline} (x de {lo:g} a {hi:g}){where}. '
            'No se permite: la superficie de tanteo sigue la polilínea entre '
            'sus dos puntos, y un vértice de otro objeto dentro de ese tramo '
            'cortaría el recorrido.{way_out}',
        'The partial factor on permanent actions, unfavourable must be a '
        'finite number, got {raw!r}.':
            'El coeficiente parcial de las acciones permanentes '
            'desfavorables tiene que ser un número finito; vale {raw!r}.',
        'The partial factor on permanent actions, favourable must be a '
        'finite number, got {raw!r}.':
            'El coeficiente parcial de las acciones permanentes favorables '
            'tiene que ser un número finito; vale {raw!r}.',
        'The partial factor on variable actions, unfavourable must be a '
        'finite number, got {raw!r}.':
            'El coeficiente parcial de las acciones variables desfavorables '
            'tiene que ser un número finito; vale {raw!r}.',
        'The partial factor on variable actions, favourable must be a finite '
        'number, got {raw!r}.':
            'El coeficiente parcial de las acciones variables favorables '
            'tiene que ser un número finito; vale {raw!r}.',
        'The partial factor on unfavourable permanent actions must be at '
        'least 1, got {value}: below 1 it would make the driving weight '
        'lighter than the characteristic one.':
            'El coeficiente parcial de las acciones permanentes '
            'desfavorables tiene que ser al menos 1; vale {value}: por '
            'debajo de 1 haría el peso que moviliza más ligero que el '
            'característico.',
        'The partial factor on favourable permanent actions must be at most '
        '1, got {value}: above 1 it would make the resisting weight heavier '
        'than the characteristic one.':
            'El coeficiente parcial de las acciones permanentes favorables '
            'tiene que ser como mucho 1; vale {value}: por encima de 1 haría '
            'el peso que resiste más pesado que el característico.',
        'The partial factor on favourable permanent actions must be above 0, '
        'got {value}: a permanent action keeps its sign, and at 0 the slices '
        'that resist would have no weight.':
            'El coeficiente parcial de las acciones permanentes favorables '
            'tiene que ser mayor que 0; vale {value}: una acción permanente '
            'conserva su signo, y con 0 las dovelas que resisten no tendrían '
            'peso.',
        'The partial factor on unfavourable variable actions must be at '
        'least 1, got {value}: below 1 it would make a load that drives the '
        'sliding lighter than its characteristic value.':
            'El coeficiente parcial de las acciones variables desfavorables '
            'tiene que ser al menos 1; vale {value}: por debajo de 1 haría '
            'una carga que moviliza el deslizamiento más ligera que su valor '
            'característico.',
        'The partial factor on favourable variable actions must be at most '
        '1, got {value}: above 1 it would make a load that resists the '
        'sliding heavier than its characteristic value.':
            'El coeficiente parcial de las acciones variables favorables '
            'tiene que ser como mucho 1; vale {value}: por encima de 1 haría '
            'una carga que se opone al deslizamiento más pesada que su valor '
            'característico.',
        'The partial factor on favourable variable actions must not be '
        'negative, got {value}: at 0 the load is left out, which is the most '
        'a favourable variable action can be discounted.':
            'El coeficiente parcial de las acciones variables favorables no '
            'puede ser negativo; vale {value}: con 0 la carga queda fuera, '
            'que es lo más que se puede descontar una acción variable '
            'favorable.',
        'Line load {name}: an orientation relative to the boundary needs the '
        'ground surface.':
            'Carga lineal «{name}»: una orientación relativa al contorno '
            'necesita la superficie del terreno.',
        'Line load {name} at ({x:g}, {y:g}) is not on the ground surface, so '
        'it has no boundary to be normal to.':
            'La carga lineal «{name}» en ({x:g}, {y:g}) no está sobre la '
            'superficie del terreno, así que no tiene contorno al que ser '
            'normal.',
        'Unknown optimisation technique {value!r}: it has to be one of '
        '{allowed}.':
            'Técnica de optimización desconocida {value!r}: tiene que ser '
            'una de {allowed}.',
        # OGR-Core 0.2.16 (D261 de Slip2D) -- la regla del nucleo; ya puesta
        # para que la suite siga en verde contra el nucleo sin etiquetar
        'The Optimize Surfaces tolerance must be a positive number, got '
        '{value}.':
            'La tolerancia de Optimizar superficies tiene que ser un número '
            'positivo; vale {value}.',
        # OGR-Core 0.2.21 (D473)
        'The minimum λ must be a finite number of at least {floor:g}, the '
        'lowest λ the interslice-force search of Spencer and GLE can reach '
        '(a lower value would change nothing); got {value}.':
            'El λ mínimo tiene que ser un número finito no menor que '
            '{floor:g}, el λ más bajo que alcanza la búsqueda de la fuerza '
            'entre dovelas de Spencer y GLE (un valor menor no cambiaría '
            'nada); vale {value}.',
        # OGR-Core 0.2.30 (D495): los dos topes del enjambre multimodal
        'The maximum number of minima the Particle Swarm reports must be a '
        'whole number of at least 1, got {value}.':
            'El número máximo de mínimos que da el enjambre de partículas '
            'tiene que ser un número entero no menor que 1; vale {value}.',
        'The factor of safety below which the Particle Swarm reports a '
        'minimum must be a finite number above 0, got {value}.':
            'El factor de seguridad por debajo del cual el enjambre de '
            'partículas da un mínimo tiene que ser un número finito mayor '
            'que 0; vale {value}.',
        # OGR-Core 0.2.31 (D546): la altura del agua en la grieta
        "The height of the water in the tension crack, measured from the "
        "crack's boundary, must be a finite number of at least 0, got "
        "{value}.":
            'La altura del agua en la grieta de tracción, medida desde su '
            'contorno, tiene que ser un número finito no menor que 0; vale '
            '{value}.',
        # OGR-Core 0.2.32 (D544, D500 y D501 de Slip2D): las reglas de los
        # cuatro campos nuevos
        'The interslice force angle of Corps of Engineers #1 must be a '
        'finite number of degrees above -90 and below 90, or none to use '
        'the chord of the surface, got {value}.':
            'El ángulo de las fuerzas entre dovelas de Corps of Engineers #1 '
            'tiene que ser un número finito de grados mayor que -90 y menor '
            'que 90, o ninguno para usar la cuerda de la superficie; vale '
            '{value}.',
        'Unknown form of the pore-water force of the Ordinary method '
        '{value!r}: it has to be one of {allowed}.':
            'Forma desconocida de la fuerza del agua intersticial del método '
            'ordinario {value!r}: tiene que ser una de {allowed}.',
        'The force of support {name!r} can be applied in the slice of its '
        'head only for an end-anchored support, with true or false; the '
        'support is {type_id!r} and got {value}.':
            'La fuerza del soporte {name!r} solo se puede aplicar en la '
            'dovela de su cabeza en un soporte anclado en el extremo, con '
            'verdadero o falso; el soporte es {type_id!r} y vale {value}.',
        "The line of thrust of Janbu's generalized procedure must be a "
        "finite fraction of the height of the side above 0 and below 1, got "
        "{value}.":
            'La línea de empujes del procedimiento generalizado de Janbu '
            'tiene que estar a una fracción finita de la altura de la cara '
            'de la dovela mayor que 0 y menor que 1; vale {value}.',
        'kh must not be negative, got {value}. It is the magnitude of the '
        'horizontal seismic force, which always acts in the sliding '
        'direction of each surface, out of the slope; its sign does not '
        'choose a direction.':
            'kh no puede ser negativo; vale {value}. Es la magnitud de la '
            'fuerza sísmica horizontal, que siempre actúa en el sentido de '
            'deslizamiento de cada superficie, hacia fuera del talud; su '
            'signo no elige un sentido.',
        '{name} must be a number, got {value!r}.':
            '{name} tiene que ser un número; vale {value!r}.',
        '|{name}| must be below 1 (a fraction of g), got {value}.':
            '|{name}| tiene que ser menor que 1 (una fracción de g); vale '
            '{value}.',
        'The two sets of Slope Limits overlap ([{a0:g}, {a1:g}] and [{b0:g}, '
        '{b1:g}]). With two sets, a Grid Search generates the circles that '
        'run from one window to the other, a rule measured on separate '
        'windows only: on the stretch two windows share it gives every '
        'crossing to the window that starts further left, which nothing '
        'measured supports, and with a window inside one that starts further '
        'left it generates no circle at all. Make the two windows separate, '
        'or use a single set.':
            'Los dos juegos de límites del talud se solapan ([{a0:g}, '
            '{a1:g}] y [{b0:g}, {b1:g}]). Con dos juegos, una búsqueda por '
            'rejilla genera los círculos que van de una ventana a la otra, '
            'una regla medida solo con ventanas separadas: en el tramo que '
            'comparten dos ventanas da cada corte a la ventana que empieza '
            'más a la izquierda, algo que nada medido respalda, y con una '
            'ventana dentro de otra que empieza más a la izquierda no genera '
            'ningún círculo. Separa las dos ventanas o usa un solo juego.',
        "With the design standard's seismic factor {factor:g}: {reason}":
            'Con el factor sísmico de la norma de diseño, {factor:g}: '
            '{reason}',
        "This project asks for a rapid drawdown ('{drawdown}'), and the "
        "method '{method}' does not perform one, so the factor of safety "
        'would be the ordinary DRAINED one at the lowered water level. Build '
        'the method with ogr_slip2d.analysis_runner.build_method(project, '
        'method_id), which is the one place that applies the drawdown '
        'wrapper.':
            'Este proyecto pide un desembalse rápido («{drawdown}»), y el '
            'método «{method}» no lo hace, así que el factor de seguridad '
            'sería el DRENADO de siempre con el nivel de agua bajado. '
            'Construye el método con '
            'ogr_slip2d.analysis_runner.build_method(project, method_id), '
            'que es el único sitio que aplica el envoltorio del desembalse.',
        'The Drawdown Line lies ABOVE the Water Table. The water table is '
        'the initial reservoir level and the drawdown line the final, lower '
        'one; swap them.':
            'La línea de desembalse está POR ENCIMA del nivel freático. El '
            'nivel freático es el nivel inicial del embalse y la línea de '
            'desembalse el final, más bajo; intercámbialas.',
        'Rapid drawdown defines both reservoir levels with water surfaces, '
        "so it cannot run with groundwater method '{method}'. Choose Water "
        'Surfaces.':
            'El desembalse rápido define los dos niveles del embalse con '
            'superficies de agua, así que no puede correr con el método de '
            'agua «{method}». Elige Superficies de agua.',
        'No material is marked as having undrained behaviour, so the '
        'drawdown would not change any strength. Tick Undrained Behaviour on '
        'the low-permeability materials.':
            'Ningún material está marcado con comportamiento no drenado, así '
            'que el desembalse no cambiaría ninguna resistencia. Marca '
            'Comportamiento no drenado en los materiales de baja '
            'permeabilidad.',
        # v0.1.491 (D429)
        "'{method}' is not a search method of this program, so the analysis "
        'would run another search than the one the file asks for. Available: '
        '{available}.':
            '«{method}» no es un método de búsqueda de este programa, así que '
            'el análisis haría otra búsqueda que la que pide el archivo. '
            'Disponibles: {available}.',
        "'{method}' is not a sampling method of this program, so the "
        'probabilistic analysis would draw its samples another way than the '
        'file asks for. Available: {available}.':
            '«{method}» no es un método de muestreo de este programa, así que '
            'el análisis probabilístico tomaría sus muestras de otra forma que '
            'la que pide el archivo. Disponibles: {available}.',
        "'{method}' is not a rapid-drawdown procedure, so the analysis would "
        'ignore the drawdown entirely. Available: {available}.':
            '«{method}» no es un procedimiento de desembalse rápido, así que '
            'el análisis ignoraría el desembalse por completo. Disponibles: '
            '{available}.',
        'These materials take their pore pressure from a finite-element '
        'seepage field, and this project has no computed field: {materials}. '
        'Run the groundwater analysis first — computing now would report u = '
        '0 everywhere, which looks like a dry slope.':
            'Estos materiales toman la presión intersticial de un campo de '
            'filtración por elementos finitos, y este proyecto no tiene '
            'ningún campo calculado: {materials}. Ejecuta antes el análisis '
            'de agua subterránea: calcular ahora daría u = 0 en todas '
            'partes, que parece un talud seco.',
        'The water pressure grid was built as pore pressure values, but the '
        'groundwater method is {method}. The method decides how the grid is '
        'read: set it to {wanted}, or build the grid without a type.':
            'La rejilla de presiones de agua se construyó con valores de '
            'presión intersticial, pero el método de agua es {method}. El '
            'método decide cómo se lee la rejilla: ponlo en {wanted}, o '
            'construye la rejilla sin tipo.',
        'The water pressure grid was built as pressure head values, but the '
        'groundwater method is {method}. The method decides how the grid is '
        'read: set it to {wanted}, or build the grid without a type.':
            'La rejilla de presiones de agua se construyó con valores de '
            'altura de presión, pero el método de agua es {method}. El '
            'método decide cómo se lee la rejilla: ponlo en {wanted}, o '
            'construye la rejilla sin tipo.',
        'The water pressure grid was built as total head values, but the '
        'groundwater method is {method}. The method decides how the grid is '
        'read: set it to {wanted}, or build the grid without a type.':
            'La rejilla de presiones de agua se construyó con valores de '
            'altura total, pero el método de agua es {method}. El método '
            'decide cómo se lee la rejilla: ponlo en {wanted}, o construye '
            'la rejilla sin tipo.',
        '{reason} Move it onto the ground surface or give it an absolute '
        'orientation.':
            '{reason} Muévela a la superficie del terreno o dale una '
            'orientación absoluta.',
        'This project sets {name} = {value}. That setting was removed in '
        '{version}: no analysis ever read it, and it has no replacement.':
            'Este proyecto pone {name} = {value}. Ese ajuste se retiró en '
            '{version}: ningún análisis lo leyó nunca, y no tiene sustituto.',
        'This project sets {name} = {value}. That name was removed in '
        '{version} because the interface never showed it; set {survivor} '
        'instead. Computing now would ignore the value and report a '
        'plausible number.':
            'Este proyecto pone {name} = {value}. Ese nombre se retiró en '
            '{version} porque la interfaz nunca lo enseñó; pon {survivor} en '
            'su lugar. Calcular ahora ignoraría el valor y daría un número '
            'verosímil.',
        # v0.1.351 (D335) — the refusals of the strength models
        'The table has no rows: at least one range, ending at +90 degrees, '
        'is needed.':
            'La tabla no tiene filas: hace falta al menos un rango, que '
            'acabe en +90°.',
        'The Anisotropic Strength Function of material {name!r} was saved as '
        'interpolated points by a version before 0.1.218. Its table is now a '
        'list of angular RANGES (angle to, c, phi), as the reference '
        'documents this strength type, so the same rows would mean something '
        'else. Open the material, review the table as ranges and accept it.':
            'La función de resistencia anisótropa del material {name!r} se '
            'guardó como puntos interpolados con una versión anterior a la '
            '0.1.218. Su tabla es ahora una lista de RANGOS angulares '
            '(ángulo hasta, c, phi), como documenta la referencia este tipo '
            'de resistencia, así que las mismas filas significarían otra '
            'cosa. Abre el material, revisa la tabla como rangos y adóptala '
            'con «Adoptar esta forma», o edítala.',
        'The table must be a list of (angle to, c, phi) rows.':
            'La tabla tiene que ser una lista de filas (ángulo hasta, c, '
            'phi).',
        'Row {i} is not three numbers (angle to, c, phi): {row}.':
            'La fila {i} no son tres números (ángulo hasta, c, phi): {row}.',
        'The ranges must be ordered counter-clockwise: row {next} ends at '
        '{end_next:g} degrees, not after row {i} ({end_i:g}).':
            'Los rangos tienen que ir en sentido antihorario: la fila {next} '
            'acaba en {end_next:g}°, no después de la fila {i} ({end_i:g}).',
        "The first range starts at -90 degrees, so its 'angle to' must be "
        'above -90; got {first:g}.':
            'El primer rango empieza en -90°, así que su «ángulo hasta» '
            'tiene que ser mayor que -90; vale {first:g}.',
        'A and B must satisfy 0 <= A <= B degrees; got A = {a:g}, B = {b:g}.':
            'A y B tienen que cumplir 0 <= A <= B grados; valen A = {a:g}, B '
            '= {b:g}.',
        'The envelope needs sigci > 0, mb > 0, s >= 0 and 0 < a <= 1, all '
        'finite; got sigci = {sigci:g}, mb = {mb:g}, s = {s:g}, a = {a:g}.':
            'La envolvente necesita sigci > 0, mb > 0, s >= 0 y 0 < a <= 1, '
            'todos finitos; valen sigci = {sigci:g}, mb = {mb:g}, s = {s:g}, '
            'a = {a:g}.',
        'The envelope needs sigci > 0, m > 0 and s >= 0, all finite; got '
        'sigci = {sigci:g}, m = {m:g}, s = {s:g}.':
            'La envolvente necesita sigci > 0, m > 0 y s >= 0, todos '
            'finitos; valen sigci = {sigci:g}, m = {m:g}, s = {s:g}.',
        'Joint {j}: A and B must satisfy 0 <= A <= B <= 90 degrees; got A = '
        '{a}, B = {b}.':
            'Junta {j}: A y B tienen que cumplir 0 <= A <= B <= 90°; valen A '
            '= {a}, B = {b}.',
        'The base needs a strength: a material or a model of its own.':
            'La base necesita una resistencia: un material o un modelo '
            'propio.',
        'use_base_if_weaker must be true or false, not {value}.':
            'use_base_if_weaker tiene que ser verdadero o falso, no {value}.',
        "The anisotropy is defined by 'angle' or 'surface', not {value}.":
            "La anisotropía se define por 'angle' o 'surface', no {value}.",
        'The angle of joint {j} must be a number of degrees.':
            'El ángulo de la junta {j} tiene que ser un número de grados.',
        'Joint {j} needs a strength: a material or a model of its own.':
            'La junta {j} necesita una resistencia: un material o un modelo '
            'propio.',
        'Joint {j} must name its anisotropic surface.':
            'La junta {j} tiene que nombrar su superficie anisótropa.',
        'At least one joint is needed, with its angle and its strength.':
            'Hace falta al menos una junta, con su ángulo y su resistencia.',
        'The mapping function is one of {choices}, not {value}.':
            'La función de transición es una de {choices}, no {value}.',
        'The strength model of {child} cannot be built: {error}':
            'El modelo de resistencia de {child} no se puede construir: '
            '{error}',
        '{child} holds a Generalized Anisotropic model; it takes a plain '
        'strength.':
            '{child} tiene un modelo anisótropo generalizado; necesita una '
            'resistencia simple.',
        'The joint selection is one of {choices}, not {value}.':
            'La selección de juntas es una de {choices}, no {value}.',
        'the base':
            'la base',
        'joint {n}':
            'la junta {n}',
        'rule {n}':
            'la regla {n}',
        'The base':
            'La base',
        'Joint {n}':
            'La junta {n}',
        'Rule {n}':
            'La regla {n}',
        'The table has no rows: at least one (normal stress, cohesion, '
        'friction angle) row is needed.':
            'La tabla no tiene filas: hace falta al menos una fila (tensión '
            'normal, cohesión, ángulo de rozamiento).',
        'The table must be a list of (normal stress, cohesion, friction '
        'angle) rows.':
            'La tabla tiene que ser una lista de filas (tensión normal, '
            'cohesión, ángulo de rozamiento).',
        'Row {i} is not three numbers (normal stress, cohesion, friction '
        'angle): {row}.':
            'La fila {i} no son tres números (tensión normal, cohesión, '
            'ángulo de rozamiento): {row}.',
        'The normal stresses must increase strictly: row {next} ({s_next:g}) '
        'does not exceed row {i} ({s_i:g}).':
            'Las tensiones normales tienen que crecer estrictamente: la fila '
            '{next} ({s_next:g}) no supera a la fila {i} ({s_i:g}).',
        'Point {i}: the friction angle must be in [0, 90), got {phi:g}.':
            'Punto {i}: el ángulo de rozamiento tiene que estar en [0, 90); '
            'vale {phi:g}.',
        'Point {i}: the cohesion must be zero or more, got {c:g}.':
            'Punto {i}: la cohesión tiene que ser cero o más; vale {c:g}.',
        'The table has no points: at least one {what} point is needed.':
            'La tabla no tiene puntos: hace falta al menos un punto {what}.',
        'The interpolation method must be one of {choices}, got {value}.':
            'El método de interpolación tiene que ser uno de {choices}; vale '
            '{value}.',
        'The table must be a list of {what} points.':
            'La tabla tiene que ser una lista de puntos {what}.',
        'Point {i} is not {what}: {point}.':
            'El punto {i} no es {what}: {point}.',
        'Point {i} repeats the place ({x:g}, {y:g}): two strengths for one '
        'point.':
            'El punto {i} repite el lugar ({x:g}, {y:g}): dos resistencias '
            'para un mismo punto.',
        'The function type must be one of {choices}, got {value}.':
            'El tipo de función tiene que ser uno de {choices}; vale '
            '{value}.',
        'Rule {i} must go from a lower to a higher angle within [-90, 90] '
        'degrees; it goes from {amin:g} to {amax:g}.':
            'La regla {i} tiene que ir de un ángulo menor a otro mayor '
            'dentro de [-90, 90]°; va de {amin:g} a {amax:g}.',
        'The angles of rule {i} are not numbers.':
            'Los ángulos de la regla {i} no son números.',
        'There are no rules: at least one range, from -90 to +90 degrees, '
        'with its strength model, is needed.':
            'No hay reglas: hace falta al menos un rango, de -90 a +90°, con '
            'su modelo de resistencia.',
        'Rule {next} must start where rule {i} ends ({end:g} degrees); it '
        'starts at {start:g}, which leaves the angles between {end:g} and '
        '{start:g} degrees with no strength.':
            'La regla {next} tiene que empezar donde acaba la regla {i} '
            '({end:g}°); empieza en {start:g}, lo que deja sin resistencia '
            'los ángulos entre {end:g} y {start:g}°.',
        'the input is one of {choices}, not {value}.':
            'la entrada es una de {choices}, no {value}.',
        'The strength model of rule {i} cannot be built: {error}':
            'El modelo de resistencia de la regla {i} no se puede construir: '
            '{error}',
        'Rule {i} has no strength model.':
            'La regla {i} no tiene modelo de resistencia.',
        'The rules must be a list of {{angle_min, angle_max, model}} '
        'objects.':
            'Las reglas tienen que ser una lista de objetos {{angle_min, '
            'angle_max, model}}.',
        'Rule {i} is not an {{angle_min, angle_max, model}} object: {rule}.':
            'La regla {i} no es un objeto {{angle_min, angle_max, model}}: '
            '{rule}.',
        'Rule {next} must start where rule {i} ends ({end:g} degrees); it '
        'starts at {start:g}, which overlaps it, so part of a range can '
        'never be reached.':
            'La regla {next} tiene que empezar donde acaba la regla {i} '
            '({end:g}°); empieza en {start:g}, lo que la solapa, así que '
            'parte de un rango no se puede alcanzar nunca.',
        'use_parent_water must be true or false, not {value}.':
            'use_parent_water tiene que ser verdadero o falso, no {value}.',
        'The first range starts at -90 degrees; it starts at {first:g}.':
            'El primer rango empieza en -90°; empieza en {first:g}.',
        'The Generalized Anisotropic material {name!r} links an anisotropic '
        'surface. Its angle ranges are ABSOLUTE slice base inclinations, '
        'measured from the horizontal, as the reference defines this input; '
        "until 0.1.225 OGR subtracted the surface's bedding from the base "
        'angle first, so the same ranges would now select other rules. Open '
        'the material, review the ranges as absolute inclinations and accept '
        'it: the link is removed.':
            'El material anisótropo generalizado {name!r} enlaza una '
            'superficie anisótropa. Sus rangos de ángulos son inclinaciones '
            'ABSOLUTAS de la base de la dovela, medidas desde la horizontal, '
            'como define la referencia esta entrada; hasta la 0.1.225, OGR '
            'restaba antes la estratificación de la superficie al ángulo de '
            'la base, así que los mismos rangos elegirían ahora otras '
            'reglas. Abre el material, revisa los rangos como inclinaciones '
            'absolutas y acéptalo: el enlace se quita.',
        'The last range must end at +90 degrees; it ends at {end:g}.':
            'El último rango tiene que acabar en +90°; acaba en {end:g}.',
        '{who} links {other}, another Generalized Anisotropic material; a '
        'range takes a plain strength model.':
            '{who} enlaza {other}, otro material anisótropo generalizado; un '
            'rango necesita un modelo de resistencia simple.',
        '{who} links a material that is not in the project.':
            '{who} enlaza un material que no está en el proyecto.',
        '{who} links the material itself.':
            '{who} se enlaza a sí mismo.',
        'Material {name!r}, {model}: {why}':
            'En el material {name!r}, {model}: {why}',
        'Point {i} holds a value that is not finite.':
            'El punto {i} tiene un valor que no es finito.',
        'The table has no points: at least one (normal stress, shear '
        'strength) point is needed.':
            'La tabla no tiene puntos: hace falta al menos un punto (tensión '
            'normal, resistencia al corte).',
        'Point {i}: the shear strength must be zero or more, got {tau:g}.':
            'Punto {i}: la resistencia al corte tiene que ser cero o más; '
            'vale {tau:g}.',
        'The table must be a list of (normal stress, shear strength) points.':
            'La tabla tiene que ser una lista de puntos (tensión normal, '
            'resistencia al corte).',
        'Point {i} is not two numbers (normal stress, shear strength): '
        '{point}.':
            'El punto {i} no son dos números (tensión normal, resistencia al '
            'corte): {point}.',
        'The normal stresses must increase strictly: point {next} '
        '({s_next:g}) does not exceed point {i} ({s_i:g}).':
            'Las tensiones normales tienen que crecer estrictamente: el '
            'punto {next} ({s_next:g}) no supera al punto {i} ({s_i:g}).',
        'Row {i} holds a value that is not finite.':
            'La fila {i} tiene un valor que no es finito.',
        'Row {i}: the cohesion must be ≥ 0 and the friction angle in [0, '
        '90), got c = {c:g}, phi = {phi:g}.':
            'Fila {i}: la cohesión tiene que ser ≥ 0 y el ángulo de '
            'rozamiento estar en [0, 90); vale c = {c:g}, phi = {phi:g}.',
        'A{side} and B{side} must satisfy 0 <= A{side} <= B{side} <= 90 '
        'degrees; got A{side} = {a:g}, B{side} = {b:g}.':
            'A{side} y B{side} tienen que cumplir 0 <= A{side} <= B{side} <= '
            '90°; valen A{side} = {a:g}, B{side} = {b:g}.',
        'The bedding strength function: {why}':
            'La función de resistencia de la estratificación: {why}',
        'The rock mass strength function: {why}':
            'La función de resistencia del macizo rocoso: {why}',
        'The bedding strength function: {error}.':
            'La función de resistencia de la estratificación: {error}.',
        'The rock mass strength function: {error}.':
            'La función de resistencia del macizo rocoso: {error}.',
        'The Snowden Modified Anisotropic Linear material {name!r} was saved '
        'by a version before 0.1.229, with c1, phi1, c2, phi2 and a single B '
        'and a cosine transition of the friction ANGLE. The model is now the '
        'one the reference documents: a linear transition of the shear '
        'strength between a bedding and a rock mass strength function, with '
        'A1, B1, A2 and B2. The material shows the nearest such form (A1 = '
        'A2 = 0, B1 = B2 = B, one C/Phi row per function), whose numbers are '
        'not the old ones: review it and accept it.':
            'El material anisótropo lineal modificado de Snowden {name!r} se '
            'guardó con una versión anterior a la 0.1.229, con c1, phi1, c2, '
            'phi2, una sola B y una transición coseno del ÁNGULO de '
            'rozamiento. El modelo es ahora el que documenta la referencia: '
            'una transición lineal de la resistencia al corte entre una '
            'función de resistencia de la estratificación y otra del macizo '
            'rocoso, con A1, B1, A2 y B2. El material enseña la forma así '
            'más cercana (A1 = A2 = 0, B1 = B2 = B, una fila c/φ por '
            'función), cuyos números no son los de antes: revísala y '
            'adóptala con «Adoptar esta forma», o edítala.',
        '{model} is not a shear-normal or a C/Phi function.':
            '{model} no es una función tangencial/normal ni una función c/φ.',
        'The anisotropic surface is read by the joints of {users}; change '
        'them first.':
            'La superficie anisótropa la leen las juntas de {users}; '
            'cámbialas antes.',
        'joint {j} names an anisotropic surface that is not in the model.':
            'la junta {j} nombra una superficie anisótropa que no está en el '
            'modelo.',
        # v0.1.351 (D335) — Snowden's two functions
        'the bedding function cannot be built: {error}':
            'la función de la estratificación no se puede construir: {error}',
        'the rock mass function cannot be built: {error}':
            'la función del macizo rocoso no se puede construir: {error}',
        'the bedding function must be a Shear/Normal Function or a C/Phi '
        'Function, got {data}':
            'la función de la estratificación tiene que ser una función '
            'tangencial/normal o una función c/φ; es {data}',
        'the rock mass function must be a Shear/Normal Function or a C/Phi '
        'Function, got {data}':
            'la función del macizo rocoso tiene que ser una función '
            'tangencial/normal o una función c/φ; es {data}',
        # v0.1.352 (D335) -- seepage, transient, back analysis, sweep, calculator
        'D = 2 makes mb undefined (28 − 14 D = 0); it has been clamped to '
        '1.999.':
            'Con D = 2, mb queda indefinido (28 − 14 D = 0); se ha limitado '
            'a 1.999.',
        'GSI was clamped to the range 0 to 100.':
            'El GSI se ha limitado al intervalo de 0 a 100.',
        '{n} composite surface(s) were left out: back analysis is written in '
        'the circular form of the method, which does not hold on the '
        'straight stretches of a composite. Turn Composite Surfaces off to '
        'back-analyse this model, and read the result as being about '
        'circular surfaces only.':
            'Se dejaron fuera {n} superficie(s) compuesta(s): el '
            'retroanálisis está escrito en la forma circular del método, que '
            'no se cumple en los tramos rectos de una superficie compuesta. '
            'Desactiva Superficies compuestas para retroanalizar este '
            'modelo, y lee el resultado como referido solo a superficies '
            'circulares.',
        # v0.1.428 (D396) — las superficies del usuario entran en el
        # retroanálisis, y con ellas tres cosas que no se decían
        "{n} surface(s) were left out: Bishop's back analysis takes moments "
        "about the centre of a circle, and these are not circles. Choose "
        "Janbu or Janbu Corrected to back-analyse them.":
            'Se dejaron fuera {n} superficie(s): el retroanálisis de Bishop '
            'toma momentos respecto al centro de un círculo, y estas no son '
            'círculos. Elige Janbu o Janbu corregido para retroanalizarlas.',
        '{n} surface(s) that the post-analysis checks reject (m-alpha, '
        'tension) needed more force than any admissible one, and were left '
        'out: a surface that cannot be the critical one cannot govern the '
        'support either.':
            '{n} superficie(s) que rechazan las comprobaciones posteriores al '
            'cálculo (m-alfa, tracción) necesitaban más fuerza que cualquier '
            'superficie admisible, y se dejaron fuera: una superficie que no '
            'puede ser la crítica tampoco puede gobernar la fuerza de '
            'soporte.',
        'The surface that needs the most force is one the post-analysis '
        'checks reject (m-alpha, tension): the project lets an inadmissible '
        'surface be the critical one, and the back analysis follows it.':
            'La superficie que más fuerza necesita es una que rechazan las '
            'comprobaciones posteriores al cálculo (m-alfa, tracción): el '
            'proyecto permite que una superficie inadmisible sea la crítica, '
            'y el retroanálisis lo sigue.',
        'The post-analysis checks (m-alpha, tension) reject every surface '
        'the run analysed; as for the critical surface, the back analysis '
        'then reports the one that needs the most force among them all.':
            'Las comprobaciones posteriores al cálculo (m-alfa, tracción) '
            'rechazan todas las superficies que analizó el cálculo; como con '
            'la superficie crítica, el retroanálisis da entonces la que más '
            'fuerza necesita de todas ellas.',
        'The surface that needs the most force is one the user defined by '
        'hand, not one the search generated.':
            'La superficie que más fuerza necesita es una que el usuario '
            'definió a mano, no una que generase la búsqueda.',
        'The strength envelope depends on the normal stress, and on at least '
        'one slice the stress it is read at did not settle on the stress the '
        'method resolves at the target factor of safety; the surface was '
        'left out rather than back-analysed at a point the method does not '
        'use.':
            'La envolvente de resistencia depende de la tensión normal, y en '
            'al menos una dovela la tensión a la que se lee no convergió a '
            'la que resuelve el método con el factor de seguridad objetivo; '
            'la superficie se dejó fuera en vez de retroanalizarla en un '
            'punto que el método no usa.',
        '{n} surface(s) were left out: The strength envelope depends on the '
        'normal stress, and on at least one slice the stress it is read at '
        'did not settle on the stress the method resolves at the target '
        'factor of safety; the surface was left out rather than '
        'back-analysed at a point the method does not use.':
            'Se dejaron fuera {n} superficie(s): la envolvente de '
            'resistencia depende de la tensión normal, y en al menos una '
            'dovela la tensión a la que se lee no convergió a la que '
            'resuelve el método con el factor de seguridad objetivo; se '
            'dejaron fuera en vez de retroanalizarlas en un punto que el '
            'método no usa.',
        'No surface could be back-analysed. Check the target factor of '
        'safety and the search settings.':
            'No se pudo retroanalizar ninguna superficie. Revisa el factor '
            'de seguridad objetivo y los ajustes de la búsqueda.',
        # v0.1.441 (D418) -- the two surfaces a back analysis leaves out
        '{n} surface(s) below the target factor were left out: the force at '
        'elevation {y:.7g} does not touch their sliding mass, so it cannot '
        'raise their factor. Check them separately, or move the force.':
            'Se dejaron fuera {n} superficie(s) que están por debajo del '
            'factor objetivo: la fuerza a la cota {y:.7g} no toca su masa '
            'deslizante, así que no puede subir su factor. Compruébalas '
            'aparte, o mueve la fuerza.',
        'Every surface that could be back-analysed already reaches the '
        'target factor: no support force is needed.':
            'Todas las superficies que se podían retroanalizar alcanzan ya '
            'el factor objetivo: no hace falta fuerza de soporte.',
        'The force at elevation {y:.7g} does not touch the sliding mass of '
        'any of the {n} surface(s) below the target factor, so no support '
        'force is reported: each of those masses meets the ground over part '
        'of the range of elevations {lo:.2f} to {hi:.2f}.':
            'La fuerza a la cota {y:.7g} no toca la masa deslizante de '
            'ninguna de las {n} superficie(s) que están por debajo del '
            'factor objetivo, así que no se da fuerza de soporte: cada una '
            'de esas masas llega al terreno en una parte del tramo de cotas '
            '{lo:.2f} a {hi:.2f}.',
        'This surface already reaches the target factor ({factor:.4g}): it '
        'needs no support force.':
            'Esta superficie ya alcanza el factor objetivo ({factor:.4g}): '
            'no necesita fuerza de soporte.',
        'The force at elevation {y:.7g} does not touch the sliding mass of '
        'this surface, which meets the ground between elevations {lo:.2f} '
        'and {hi:.2f}: no support force is reported.':
            'La fuerza a la cota {y:.7g} no toca la masa deslizante de esta '
            'superficie, que llega al terreno entre las cotas {lo:.2f} y '
            '{hi:.2f}: no se da fuerza de soporte.',
        # v0.1.516 (D467) -- with Bishop, the force above the centre
        '{n} surface(s) below the target factor were left out: with Bishop, the force at elevation {y:.7g} is above the centre of their circle, so its moment turns the mass the way it slides and no force into the slope can raise their factor. Check them separately, or move the force below their centre.':
            'Se dejaron fuera {n} superficie(s) que están por debajo del factor objetivo: con Bishop, la fuerza a la cota {y:.7g} está por encima del centro de su círculo, así que su momento hace girar la masa en el sentido en que desliza y ninguna fuerza hacia el talud puede subir su factor. Compruébalas aparte, o baja la fuerza por debajo de su centro.',
        'With Bishop, the force at elevation {y:.7g} is above the centre of the circle of each of the {n} surface(s) below the target factor that it touches, so no support force is reported: its moment turns the mass the way it slides, and no force into the slope can raise their factor.':
            'Con Bishop, la fuerza a la cota {y:.7g} está por encima del centro del círculo de cada una de las {n} superficie(s) que están por debajo del factor objetivo y que toca, así que no se da fuerza de soporte: su momento hace girar la masa en el sentido en que desliza, y ninguna fuerza hacia el talud puede subir su factor.',
        'With Bishop, the force at elevation {y:.7g} is above the centre of this circle ({yc:.7g}): its moment turns the mass the way it slides, so no force into the slope can raise its factor, and no support force is reported.':
            'Con Bishop, la fuerza a la cota {y:.7g} está por encima del centro de este círculo ({yc:.7g}): su momento hace girar la masa en el sentido en que desliza, así que ninguna fuerza hacia el talud puede subir su factor, y no se da fuerza de soporte.',
        'Back analysis is only available for {methods}.':
            'El retroanálisis solo está disponible para {methods}.',
        'search failed: {error}':
            'la búsqueda falló: {error}',
        'The target factor of safety must be positive.':
            'El factor de seguridad objetivo tiene que ser positivo.',
        'Could not build the search for: {methods}':
            'No se ha podido construir la búsqueda para: {methods}',
        'The groundwater analysis produced no field: {why}':
            'El análisis de agua subterránea no dio ningún campo: {why}',
        'empty mesh':
            'malla vacía',
        'the seepage face never settled: {unsettled} boundary node(s) still '
        "want to switch between 'P = 0' and 'no flow' ({frozen} were frozen "
        'by the switch budget of {budget}). The free surface this reports is '
        'not the converged one.':
            'la cara de rezume no se estabilizó: {unsettled} nodo(s) del '
            'contorno siguen queriendo cambiar entre «P = 0» y «sin flujo» '
            '({frozen} quedaron congelados por el límite de {budget} '
            'cambios). La superficie libre que se da no es la convergida.',
        'final solve failed':
            'falló la resolución final',
        'initial steady state failed':
            'falló el estado permanente inicial',
        'initial steady state failed: {why}':
            'falló el estado permanente inicial: {why}',
        'the initial steady state did not converge':
            'el estado permanente inicial no convergió',
        'the initial steady state did not converge: {why}':
            'el estado permanente inicial no convergió: {why}',
        'linear solve failed':
            'falló la resolución del sistema lineal',
        'the mesh has {n} flat element(s) (three collinear nodes): nodes '
        'under them do not count as boundary and the conductivity matrix is '
        'badly conditioned. Regenerate the mesh.':
            'la malla tiene {n} elemento(s) plano(s) (tres nodos alineados): '
            'los nodos bajo ellos no cuentan como contorno y la matriz de '
            'conductividad está mal condicionada. Regenera la malla.',
        'no Dirichlet (head) boundary condition: the problem is singular. '
        'Prescribe Total Head, Pressure Head or Zero Pressure somewhere on '
        'the boundary.':
            'no hay ninguna condición de contorno de altura (Dirichlet): el '
            'problema es singular. Impón Altura total, Altura de presión o '
            'Presión nula en algún tramo del contorno.',
        'no time step computed':
            'no se calculó ningún paso de tiempo',
        'linear solve failed at Picard iteration {it}':
            'falló la resolución del sistema lineal en la iteración de '
            'Picard {it}',
        'Picard iteration did not converge in {steps} steps (last change '
        '{change:.3e} m), and the rescue is switched off.':
            'La iteración de Picard no convergió en {steps} pasos (último '
            'cambio {change:.3e} m), y el rescate está desactivado.',
        'Picard iteration did not converge in {steps} steps (last change '
        '{change:.3e} m), and neither did the rescue (Anderson acceleration, '
        "then continuation with Newton's method; last change "
        '{rescue_change:.3e} m). A permeability function that drops many '
        'decades over a short suction range is the usual cause: check the '
        'curves of the materials near the water table.':
            'La iteración de Picard no convergió en {steps} pasos (último '
            'cambio {change:.3e} m), y el rescate tampoco (aceleración de '
            'Anderson y después continuación con el método de Newton; último '
            'cambio {rescue_change:.3e} m). La causa habitual es una función '
            'de permeabilidad que cae muchos órdenes de magnitud en un '
            'intervalo corto de succión: revisa las curvas de los materiales '
            'cerca del nivel freático.',
        'Picard iteration did not converge in {steps} steps (last change '
        '{change:.3e} m), and neither did the rescue (Anderson acceleration, '
        "then continuation with Newton's method; last change "
        '{rescue_change:.3e} m). The continuation stopped where its path of '
        'solutions turns back; the road that follows the path across such '
        'turns works only when every material has a User Defined '
        'permeability curve, and this model has others.':
            'La iteración de Picard no convergió en {steps} pasos (último '
            'cambio {change:.3e} m), y el rescate tampoco (aceleración de '
            'Anderson y después continuación con el método de Newton; último '
            'cambio {rescue_change:.3e} m). La continuación se detuvo donde '
            'su camino de soluciones da la vuelta; el camino que sigue esas '
            'vueltas solo funciona cuando todos los materiales tienen una '
            'curva de permeabilidad definida por el usuario, y este modelo '
            'tiene otras.',
        'stage {k}: some time steps did not converge; try more time steps or '
        'more Picard iterations per step':
            'etapa {k}: algunos pasos de tiempo no convergieron; prueba con '
            'más pasos de tiempo o más iteraciones de Picard por paso',
        'The drawdown level sweep needs a Rapid Drawdown analysis: enable it '
        'in Project Settings > Groundwater > Advanced.':
            'El barrido de niveles de desembalse necesita un análisis de '
            'desembalse rápido: actívalo en Ajustes de proyecto > Agua '
            'subterránea > Avanzado.',
        'No analysis method selected.':
            'No hay ningún método de análisis seleccionado.',
        # v0.1.353 (D335) -- statistics, design standard, factoring
        'The standard is enabled but every factor is 1.0, so nothing '
        'changed.':
            'La norma está activada pero todos los coeficientes valen 1.0, '
            'así que no ha cambiado nada.',
        'Loads: each one is factored as a whole, by its action and by '
        'whether it drives the sliding of the surface: a permanent load by '
        '{pu:g} or {pf:g}, a variable one by {vu:g} or {vf:g}.':
            'Cargas: cada una se afecta entera, según su acción y según '
            'empuje o no el deslizamiento de la superficie: una carga '
            'permanente por {pu:g} o {pf:g}, una variable por {vu:g} o '
            '{vf:g}.',
        'Every load takes the variable-action factor ({factor:g}): a load '
        'carries no action type in this version.':
            'Todas las cargas toman el coeficiente de las acciones variables '
            '({factor:g}): en esta versión una carga no lleva tipo de '
            'acción.',
        'Material {name!r}: {note}.':
            'En el material {name!r}: {note}.',
        'no partial factors applied':
            'sin coeficientes parciales aplicados',
        'Seismic: kh and kv multiplied by {factor:g}.':
            'Sismo: kh y kv multiplicados por {factor:g}.',
        'Seismic: the factor {factor:g} is not applied — the run seeks the '
        'critical seismic coefficient, so there is no coefficient to factor.':
            'Sismo: no se aplica el coeficiente {factor:g}, porque el '
            'análisis busca el coeficiente sísmico crítico y no hay '
            'coeficiente que afectar.',
        '{standard}: {materials} material(s) and {loads} load(s) factored':
            '{standard}: {materials} material(es) y {loads} carga(s) '
            'afectados por los coeficientes',
        'Soil weight: the permanent-action factor {unfavourable:g} '
        'multiplies the weight of the slices whose base drives the sliding, '
        'and {favourable:g} that of the others.':
            'Peso del terreno: el coeficiente de las acciones permanentes '
            '{unfavourable:g} multiplica el peso de las dovelas cuya base '
            'empuja el deslizamiento, y {favourable:g} el de las demás.',
        'Soil weight: the permanent-action factor {factor:g} multiplies the '
        'weight of every slice (single source assumption).':
            'Peso del terreno: el coeficiente de las acciones permanentes '
            '{factor:g} multiplica el peso de cada dovela (hipótesis de '
            'fuente única).',
        '{label}: its model cannot be built, so it was not factored':
            '{label}: su modelo no se puede construir, así que no se le han '
            'aplicado los coeficientes',
        'a table saved as points before 0.1.218 is refused by the analysis, '
        'so it was not factored':
            'una tabla guardada como puntos antes de la 0.1.218 la rechaza '
            'el análisis, así que no se le han aplicado los coeficientes',
        'a material saved before 0.1.229 is refused by the analysis, so it '
        'was not factored':
            'un material guardado antes de la 0.1.229 lo rechaza el '
            'análisis, así que no se le han aplicado los coeficientes',
        '{model}: this strength model declares no partial factor, so it was '
        'NOT factored.':
            '{model}: este modelo de resistencia no declara ningún '
            'coeficiente parcial, así que NO se le han aplicado.',
        'bedding: {note}':
            'estratificación: {note}',
        'rock mass: {note}':
            'macizo rocoso: {note}',
        'its bedding function cannot be built, so it was not factored':
            'su función de la estratificación no se puede construir, así que '
            'no se le han aplicado los coeficientes',
        'its rock mass function cannot be built, so it was not factored':
            'su función del macizo rocoso no se puede construir, así que no '
            'se le han aplicado los coeficientes',
        'all {n} samples failed on the deterministic critical surface, so '
        'this method has no probability of failure. Reasons: {reasons}.':
            'las {n} muestras fallaron sobre la superficie crítica '
            'determinista, así que este método no tiene probabilidad de '
            'rotura. Causas: {reasons}.',
        'all {n} samples produced no valid surface, so this method has no '
        'probability of failure. Reasons: {reasons}.':
            'ninguna de las {n} muestras dio una superficie válida, así que '
            'este método no tiene probabilidad de rotura. Causas: {reasons}.',
        '{case} in {n}':
            '{case} en {n}',
        'along weak layers over {spans}':
            'por capas débiles en {spans}',
        'on no weak layer':
            'sin ninguna capa débil',
        'a {stype} along weak layers over {spans}':
            'una {stype} por capas débiles en {spans}',
        'a {stype} on no weak layer':
            'una {stype} sin ninguna capa débil',
        'inadmissible (-101)':
            'inadmisible (-101)',
        '-112 m-alpha':
            '-112 m-alfa',
        '-120 tensile stress':
            '-120 tracción',
        'The deterministic critical surface is a composite one, and '
        'Composite Surfaces is off in the project the samples run on, so '
        'that surface cannot be formed again; this method was skipped.':
            'La superficie crítica determinista es compuesta, y Superficies '
            'compuestas está desactivada en el proyecto sobre el que corren '
            'las muestras, así que esa superficie no se puede volver a '
            'formar; así que no se ha calculado este método.',
        '{label} x {n}':
            '{label} × {n}',
        'The project handed to this statistical run is the design-factored '
        'copy an analysis computes on, not the model: its samples would '
        'overwrite factored values with unfactored ones and be factored a '
        'second time. Pass the model itself; every sample is prepared like '
        'the analysis.':
            'El proyecto que recibe este análisis estadístico es la copia '
            'afectada por los coeficientes de cálculo sobre la que calcula '
            'un análisis, no el modelo: sus muestras sobrescribirían valores '
            'minorados con valores sin minorar y se minorarían otra vez. '
            'Pasa el propio modelo; cada muestra se prepara como el '
            'análisis.',
        '{failed} of {n} samples could not be evaluated; check the variable '
        'ranges.':
            '{failed} de {n} muestras no se pudieron evaluar; revisa los '
            'intervalos de las variables.',
        '{n} of {total} samples answered for another weak-layer case of the '
        'deterministic surface':
            '{n} de {total} muestras respondieron por otro caso de capas '
            'débiles de la superficie determinista',
        '{n} of {total} samples answered for another sliding mass of the '
        'deterministic circle':
            '{n} de {total} muestras respondieron por otra masa deslizante '
            'del círculo determinista',
        '{n} of {total} samples had the deterministic circle as their '
        'critical surface, answering for another sliding mass':
            '{n} de {total} muestras tuvieron el círculo determinista como '
            'superficie crítica, respondiendo por otra masa deslizante',
        'The sweep of {label} answered for another weak-layer case of the '
        'deterministic surface at {n} of {total} points, from {lo:g} to '
        '{hi:g}':
            'El barrido de {label} respondió por otro caso de capas débiles '
            'de la superficie determinista en {n} de {total} puntos, de '
            '{lo:g} a {hi:g}',
        'The sweep of {label} answered for another sliding mass of the '
        'deterministic circle at {n} of {total} points, from {lo:g} to '
        '{hi:g}':
            'El barrido de {label} respondió por otra masa deslizante del '
            'círculo determinista en {n} de {total} puntos, de {lo:g} a '
            '{hi:g}',
        'inadmissible':
            'inadmisible',
        'no admissible surface':
            'ninguna superficie admisible',
        'no critical surface':
            'ninguna superficie crítica',
        'the deterministic run left no critical surface for this method, so '
        'there is nothing to re-evaluate.':
            'el análisis determinista no dejó superficie crítica para este '
            'método, así que no hay nada que volver a evaluar.',
        # v0.1.542 (D477) -- a deterministic result the engine declares invalid
        'the deterministic result handed to this run is not a valid factor '
        'of safety ({reason}), so its surface was not sampled; this method '
        'was skipped.':
            'el resultado determinista que recibe este cálculo no es un '
            'factor de seguridad válido ({reason}), así que su superficie no '
            'se muestreó; este método se ha omitido.',
        'the deterministic result handed to this run is not a valid factor '
        'of safety ({reason}), so no deterministic factor of safety is given '
        'for this method; its samples searched anew and do not depend on it.':
            'el resultado determinista que recibe este cálculo no es un '
            'factor de seguridad válido ({reason}), así que no se da factor '
            'de seguridad determinista para este método; sus muestras '
            'buscaron de nuevo y no dependen de él.',
        'the method did not converge': 'el método no convergió',
        'its factor of safety, {value:g}, is not positive':
            'su factor de seguridad, {value:g}, no es positivo',
        'No deterministic result: run the regular analysis first so the '
        'global minimum surface is known.':
            'No hay resultado determinista: ejecuta antes el análisis normal '
            'para que se conozca la superficie del mínimo global.',
        'not a registered analysis method, so it was not computed.':
            'no es un método de análisis registrado, así que no se ha '
            'calculado.',
        'No variable has a range: enter a relative minimum and maximum for '
        'at least one parameter.':
            'Ninguna variable tiene intervalo: introduce un mínimo y un '
            'máximo relativos para al menos un parámetro.',
        'no result':
            'sin resultado',
        'no sample was drawn, so this method has no probability of failure.':
            'no se extrajo ninguna muestra, así que este método no tiene '
            'probabilidad de rotura.',
        'The deterministic result carries no serialised surface, so there is '
        'nothing to re-evaluate.':
            'El resultado determinista no lleva la superficie guardada, así '
            'que no hay nada que volver a evaluar.',
        'No random variables defined. At least one model input parameter '
        'must be given a statistical distribution.':
            'No hay variables aleatorias definidas. Al menos un parámetro '
            'del modelo tiene que tener una distribución estadística.',
        'The deterministic critical surface does not re-evaluate to itself '
        'on the project the samples run on (it answers for x from {x0:.2f} '
        'to {x1:.2f}, {there_type}, instead of x from {hx0:.2f} to '
        '{hx1:.2f}, {home_type}); a setting that decides the sliding mass, '
        'such as Composite Surfaces or a surface filter, differs between the '
        'two runs, so this method was skipped.':
            'La superficie crítica determinista no se reproduce a sí misma '
            'en el proyecto sobre el que corren las muestras (responde por x '
            'de {x0:.2f} a {x1:.2f}, {there_type}, en vez de x de {hx0:.2f} '
            'a {hx1:.2f}, {home_type}); un ajuste que decide la masa '
            'deslizante, como Superficies compuestas o un filtro de '
            'superficies, es distinto en los dos análisis, así que no se ha '
            'calculado este método.',
        'The deterministic critical surface does not re-evaluate to itself '
        'on the project the samples run on (it answers for the same mass as '
        '{there}, instead of {home}); a setting that decides the weak-layer '
        'case, such as the weak-layer handling or a suppressed weak layer, '
        'differs between the two runs, so this method was skipped.':
            'La superficie crítica determinista no se reproduce a sí misma '
            'en el proyecto sobre el que corren las muestras (responde por '
            'la misma masa como {there}, en vez de {home}); un ajuste que '
            'decide el caso de capas débiles, como el tratamiento de capas '
            'débiles o una capa débil suprimida, es distinto en los dos '
            'análisis, así que no se ha calculado este método.',
        '{failed} of {n} searches produced no valid surface.':
            '{failed} de {n} búsquedas no dieron ninguna superficie válida.',
        'raised {exc}':
            'lanzó {exc}',
        'x from {x0:.2f} to {x1:.2f}':
            'x de {x0:.2f} a {x1:.2f}',
        'x from {x0:.2f} to {x1:.2f} in {n}':
            'x de {x0:.2f} a {x1:.2f} en {n}',
        '{head} ({where}), not for its own ({own}).':
            '{head} ({where}), no por el suyo ({own}).',
        '{head} ({where}), not for its own ({own}); {below} of the {total} '
        'with a factor below 1 are among them, and the probability of '
        'failure counts them.':
            '{head} ({where}), no por el suyo ({own}); {below} de las '
            '{total} con un factor por debajo de 1 están entre ellas, y la '
            'probabilidad de rotura las cuenta.',
        '{head} ({where}), not for its own (x from {x0:.2f} to {x1:.2f}).':
            '{head} ({where}), no por la suya (x de {x0:.2f} a {x1:.2f}).',
        '{head} ({where}), not for its own (x from {x0:.2f} to {x1:.2f}); '
        '{below} of the {total} with a factor below 1 are among them, and '
        'the probability of failure counts them.':
            '{head} ({where}), no por la suya (x de {x0:.2f} a {x1:.2f}); '
            '{below} de las {total} con un factor por debajo de 1 están '
            'entre ellas, y la probabilidad de rotura las cuenta.',
        "The deterministic critical surface is of type '{stype}', which a "
        'statistical run cannot re-evaluate; this method was skipped.':
            "La superficie crítica determinista es de tipo '{stype}', que un "
            'análisis estadístico no puede volver a evaluar; así que no se '
            'ha calculado este método.',
        "The deterministic critical surface is of type '{stype}' on a base "
        "of type '{btype}', which a statistical run cannot re-evaluate; this "
        'method was skipped.':
            "La superficie crítica determinista es de tipo '{stype}' sobre "
            "una base de tipo '{btype}', que un análisis estadístico no "
            'puede volver a evaluar; así que no se ha calculado este método.',
        'unstated':
            'sin causa declarada',
        'no longer matches the model: {key}':
            'ya no corresponde al modelo: {key}',
        'none of the {n} random variables matches the model: {keys}':
            'ninguna de las {n} variables aleatorias corresponde al modelo: '
            '{keys}',
        '{n} of the {total} random variables no longer match the model and '
        'were not sampled: {keys}':
            '{n} de las {total} variables aleatorias ya no corresponden al '
            'modelo y no se han muestreado: {keys}',
        '{n} of the {total} random variables no longer match the model and '
        'were not swept: {keys}':
            '{n} de las {total} variables aleatorias ya no corresponden al '
            'modelo y no se han barrido: {keys}',
        # v0.1.423 (D372) -- a hydraulic variable reaches no factor
        'Every random variable is hydraulic ({keys}), and no statistical run '
        'solves the seepage again for each sample, so none of them can move '
        'a factor of safety and nothing was computed.':
            'Todas las variables aleatorias son hidráulicas ({keys}), y '
            'ningún análisis estadístico vuelve a resolver la filtración en '
            'cada muestra, así que ninguna puede mover un factor de '
            'seguridad y no se ha calculado nada.',
        # v0.1.465 (D357)
        "Sarma's method takes the face strength given by hand (in its "
        'settings or at vertices of a surface) as it is in every sample: no '
        'random variable reaches it, so the spread of the result does not '
        'include its own.':
            'El método de Sarma toma la resistencia de cara dada a mano (en '
            'sus ajustes o en vértices de una superficie) tal cual en cada '
            'muestra: ninguna variable aleatoria llega a ella, así que la '
            'dispersión del resultado no incluye la suya.',
        '{n} of the {total} random variables are hydraulic and reach no '
        'factor of safety, because no statistical run solves the seepage '
        'again for each sample: {keys}':
            '{n} de las {total} variables aleatorias son hidráulicas y no '
            'llegan a ningún factor de seguridad, porque ningún análisis '
            'estadístico vuelve a resolver la filtración en cada muestra: '
            '{keys}',
        'hydraulic, and the seepage is not solved again for each point, so '
        'it was not swept: {key}':
            'hidráulica, y la filtración no se vuelve a resolver en cada '
            'punto, así que no se ha barrido: {key}',
        # v0.1.453 (the review of D416) -- what a run does not sample, and why
        'No random variable can be sampled, so nothing was computed: '
        '{reasons}':
            'No se puede muestrear ninguna variable aleatoria, así que no se '
            'ha calculado nada: {reasons}',
        '{n} of the {total} random variables cannot be sampled and were left '
        'out: {reasons}':
            '{n} de las {total} variables aleatorias no se pueden muestrear y '
            'se han dejado fuera: {reasons}',
        'no distribution ({keys})': 'sin distribución ({keys})',
        # v0.1.501 (D441) -- the sensitivity's variables without a range
        '{n} of the {total} random variables have no range (their relative minimum and maximum are both zero), so the sensitivity analysis did not sweep them: {keys}':
            '{n} de las {total} variables aleatorias no tienen rango (su mínimo y su máximo relativos son los dos cero), así que el análisis de sensibilidad no las barrió: {keys}',
        '{n} of the {total} random variables has no range (its relative minimum and maximum are both zero), so the sensitivity analysis did not sweep it: {keys}':
            '{n} de las {total} variables aleatorias no tiene rango (su mínimo y su máximo relativos son los dos cero), así que el análisis de sensibilidad no la barrió: {keys}',
        'an empty range ({keys})': 'con el rango vacío ({keys})',
        'no standard deviation ({keys})': 'sin desviación típica ({keys})',
        'a mean that is not positive in a distribution of positive values '
        'only ({keys})':
            'con una media que no es positiva en una distribución solo de '
            'valores positivos ({keys})',
        'The correlation of {key} with {other} was not applied: {other} is '
        'not sampled.':
            'La correlación de {key} con {other} no se ha aplicado: {other} '
            'no se muestrea.',
        # v0.1.425 (D376) -- samples that break a rule the run refuses
        '{n} of the {total} samples break a rule for which the analysis is '
        'refused, and were evaluated anyway: {rules}':
            '{n} de las {total} muestras incumplen una regla por la que el '
            'análisis se rechaza, y se han evaluado igualmente: {rules}',
        '{n} of the {total} points of the sweep break a rule for which the '
        'analysis is refused, and were evaluated anyway: {rules}':
            '{n} de los {total} puntos del barrido incumplen una regla por la '
            'que el análisis se rechaza, y se han evaluado igualmente: '
            '{rules}',
        '{n} times, the first: {rule}':
            '{n} veces; la primera: {rule}',
        'The deterministic critical surface runs along a weak layer from a '
        'composite one, and Composite Surfaces is off in the project the '
        'samples run on, so that surface cannot be formed again; this method '
        'was skipped.':
            'La superficie crítica determinista va por una capa débil a '
            'partir de una superficie compuesta, y Superficies compuestas '
            'está desactivada en el proyecto sobre el que corren las '
            'muestras, así que esa superficie no se puede volver a formar; '
            'así que no se ha calculado este método.',
        # v0.1.354 (D335) -- the DXF export
        "The 'ezdxf' package is required to export DXF files.":
            "Hace falta el paquete 'ezdxf' para exportar archivos DXF.",
        'failed':
            'falló',
        'mesh ({error})':
            'malla ({error})',
        'image {path} (file not found or not readable): drawn as its frame':
            'imagen {path} (no se encuentra el archivo o no se puede leer): '
            'se dibuja su marco',
        '{method_id} critical surface ({kind})':
            'superficie crítica de {method_id} ({kind})',
        '{total} entities — {layers}':
            '{total} entidades — {layers}',
        'Could not write the DXF file: {error}':
            'No se ha podido escribir el archivo DXF: {error}',
        # v0.1.355 (D335) -- the PDF report
        'Analysis Methods Used':
            'Métodos de análisis usados',
        'Analysis Options':
            'Opciones de análisis',
        'Attempted':
            'Intentadas',
        'Author':
            'Autor',
        'Base\nMat.':
            'Mat.\nbase',
        'Base σ':
            'σ en la base',
        'Centre':
            'Centro',
        'Company':
            'Empresa',
        'Critical Surface by Method':
            'Superficie crítica por método',
        'Interpretation Views':
            'Vistas de la interpretación',
        'Date Created':
            'Fecha de creación',
        'Disabled':
            'Desactivado',
        'Enabled':
            'Activado',
        'Factor of Safety (FS)':
            'Factor de seguridad (FS)',
        'Factored':
            'Coeficientes aplicados',
        'Failure Direction':
            'Dirección de rotura',
        'General Settings':
            'Ajustes generales',
        'Global Minimums':
            'Mínimos globales',
        # v0.1.447 (D424) -- a critical polyline, identified
        'Axis Location':
            'Posición del eje de momentos',
        'Global Minimum Coordinates':
            'Coordenadas de los mínimos globales',
        # v0.1.449 (D408) -- a Ky or a Newmark run: why the surface is the
        # critical one (the lowest Ky of the method whose block it is), and
        # its factor as a datum of it, never as a minimum
        'the one with the lowest Ky of this method':
            'la de menor Ky de este método',
        # OGR Core 0.2.13 (D437) — with up-slope displacement allowed, the
        # critical surface is the one that moves most, net
        'the one with the largest net Newmark displacement of this method':
            'la de mayor desplazamiento neto de Newmark de este método',
        '{0} of this surface':
            '{0} de esta superficie',
        '{0} of this surface, kh = {1:g}':
            '{0} de esta superficie, kh = {1:g}',
        'Vertex':
            'Vértice',
        'Imperial Units':
            'Unidades imperiales',
        'Invalid':
            'Inválidas',
        'Left Slip Surface Endpoint':
            'Extremo izquierdo de la superficie de rotura',
        'List of Coordinates':
            'Lista de coordenadas',
        "Load '{0}'":
            "Carga '{0}'",
        'Material Properties':
            'Propiedades de los materiales',
        'Maximum Iterations':
            'Iteraciones máximas',
        'Method: {0}':
            'Método: {0}',
        'Metric Units':
            'Unidades métricas',
        'No valid critical surface found.':
            'No se encontró ninguna superficie crítica válida.',
        'Number of Slices':
            'Número de dovelas',
        # v0.1.417 (D351) -- the «File» row of a project never saved
        'not saved':
            'sin guardar',
        'ODF':
            'FSD',
        'OGR Slip2D — Slope Stability Analysis':
            'OGR Slip2D — Análisis de estabilidad de taludes',
        'Over-design Factor':
            'Factor de sobredimensionamiento',
        'Page {0}':
            'Página {0}',
        'Permeability Units':
            'Unidades de permeabilidad',
        'Project Title':
            'Título del proyecto',
        'Radius Increment':
            'Incremento de radio',
        'Report Generated':
            'Informe generado',
        'Right Slip Surface Endpoint':
            'Extremo derecho de la superficie de rotura',
        'Sat. Unit Weight':
            'Peso específico sat.',
        'Search Method':
            'Método de búsqueda',
        'Shear str.':
            'Resist. al corte',
        'Slice Data (Global Minimum Query)':
            'Datos de las dovelas (consulta del mínimo global)',
        # v0.1.635 (D533)
        'Slice Data of Chosen Surfaces':
            'Datos de las dovelas de las superficies elegidas',
        'This surface could not be divided into slices.':
            'Esta superficie no se ha podido dividir en dovelas.',
        'Standard':
            'Norma',
        'Surface Type':
            'Tipo de superficie',
        'Time Units':
            'Unidades de tiempo',
        'Tolerance':
            'Tolerancia',
        'Total Slice Area':
            'Área total de las dovelas',
        'Units of Measurement':
            'Unidades de medida',
        'Valid':
            'Válidas',
        'Valid / Invalid Surfaces':
            'Superficies válidas / inválidas',
        'Weight':
            'Peso',
        'Weight\nfactor':
            'Coef.\ndel peso',
        'Width':
            'Ancho',
        'cm/second':
            'cm/segundo',
        'days':
            'días',
        'feet/second':
            'pies/segundo',
        'hours':
            'horas',
        'meters/second':
            'metros/segundo',
        'permanent':
            'permanente',
        'seconds':
            'segundos',
        '{0}, drives the sliding: × {1:g}':
            '{0}, empuja el deslizamiento: × {1:g}',
        '{0}, resists the sliding: × {1:g}':
            '{0}, resiste el deslizamiento: × {1:g}',
        # v0.1.355 (D335) -- the report's figures
        'critical centre':
            'centro crítico',
        'critical surface':
            'superficie crítica',
        'minimum factor of safety':
            'factor de seguridad mínimo',
        'minimum over-design factor':
            'factor de sobredimensionamiento mínimo',
        # v0.1.450 (D423) -- the scale of a Ky or a Newmark run's figure:
        # what the run minimises, at each slip centre
        'minimum Ky':
            'Ky mínimo',
        'maximum Newmark displacement':
            'desplazamiento de Newmark máximo',
        # v0.1.352 (D335) -- the runner's refusals
        'The back analysis supports {methods}, not {method}.':
            'El retroanálisis admite {methods}, no {method}.',
        "The model has no visible annotation.":
            "El modelo no tiene ninguna anotación visible.",
        # v0.1.339 (D336) — the options of the PDF report
        "Critical surface of each method":
            "Superficie crítica de cada método",
        # v0.1.450 (D423) -- the contours of a seismic run are of its number
        "One figure per method: the model, that method's critical surface "
        "and, with a grid of slip centres, the contours at each centre of "
        "the number the run reports: the minimum factor of safety or, on a "
        "Ky or a Newmark run, the minimum Ky or the maximum Newmark "
        "displacement.":
            "Una figura por método: el modelo, la superficie crítica de ese "
            "método y, con una rejilla de centros, las isolíneas en cada "
            "centro del número que da el cálculo: el factor de seguridad "
            "mínimo o, en un cálculo de Ky o de Newmark, el Ky mínimo o el "
            "desplazamiento de Newmark máximo.",
        "Framing":
            "Encuadre",
        "Model and search area":
            "Modelo y área de búsqueda",
        "The model and every slip centre the search evaluated, the same "
        "frame in every figure so that they compare.":
            "El modelo y todos los centros que evaluó la búsqueda, con el "
            "mismo encuadre en todas las figuras para que se puedan comparar.",
        "The lines, texts, dimensions, axes and images drawn with the Tools "
        "menu.":
            "Las líneas, textos, cotas, ejes e imágenes dibujados con el menú "
            "Herramientas.",
        "No search of this run has a grid of slip centres.":
            "Ninguna búsqueda de este cálculo tiene una rejilla de centros.",
        "Generate":
            "Generar",
        # v0.1.315 (D293) — the note of the hydraulic dialog, wrapped
        "<i>Names and colours are defined in Properties > Define "
        "Materials.</i>":
            "<i>Los nombres y los colores se definen en Propiedades > "
            "Definir materiales.</i>",
        # v0.1.313 (D313) — a support whose ends coincide
        "A support needs two different points: its head and tail coincide.":
            "Un soporte necesita dos puntos distintos: su cabeza y su cola "
            "coinciden.",
        # v0.1.310 (D309) — Restore Defaults restores what the pages show
        "Puts the values shown on these pages back to their defaults. "
        "Nothing is written until Apply or OK; settings edited elsewhere "
        "(the search grid, the slope limits, back analysis, the transient "
        "stages) are kept.":
            "Devuelve a su valor por defecto lo que muestran estas páginas. "
            "No se escribe nada hasta Aplicar o Aceptar; los ajustes que se "
            "editan en otros sitios (la rejilla de búsqueda, los límites del "
            "talud, el retroanálisis, las etapas del transitorio) se "
            "conservan.",
        # v0.1.307 (D295) — the state at t = 0, kept apart from the stages
        "initial state of the transient":
            "estado inicial del transitorio",
        "0: t = 0 (initial state)": "0: t = 0 (estado inicial)",
        "initial state": "estado inicial",
        "conditions of the transient stages":
            "condiciones de las etapas del transitorio",
        "Transient: {0} stage(s) solved; final u from {1:.1f} to {2:.1f}":
            "Transitorio: {0} etapa(s) resuelta(s); u final de {1:.1f} a {2:.1f}",
        "  (stages not converged: {0})":
            "  (etapas sin converger: {0})",
        "  (default properties used for: {0})":
            "  (propiedades por defecto en: {0})",
        "  ({0} methods computed — open Interpret for full results)":
            "  ({0} métodos calculados — abre Interpretar para verlos todos)",
        "External {0}.":
            "Contorno exterior {0}.",
        " Old segment preserved as Material Boundary.":
            " El tramo anterior se conserva como contorno de material.",
        "Region at ({0:.2f}, {1:.2f}) — no material assigned":
            "Región en ({0:.2f}, {1:.2f}) — sin material asignado",
        "Region — current: {0}":
            "Región — material actual: {0}",
        "Geometry Cleanup Report":
            "Informe de limpieza de la geometría",
        "Total boundaries: {0}":
            "Contornos en total: {0}",
        # without gender: since 0.1.433 it follows the type's name, and five
        # of the nine are feminine («Línea piezométrica: … — SE CORTA A SÍ
        # MISMO», review of 0.1.433)
        "CROSSES ITSELF at ({0:.3f}, {1:.3f})":
            "SE AUTOINTERSECA en ({0:.3f}, {1:.3f})",
        "TOUCHES OR FOLDS BACK ON ITSELF at ({0:.3f}, {1:.3f})":
            "SE TOCA O VUELVE SOBRE SÍ en ({0:.3f}, {1:.3f})",
        "NOT CLOSED (external)":
            "SIN CERRAR (exterior)",
        "{0} duplicate vertices":
            "{0} vértices duplicados",
        "  [{0}] {1} '{2}': {3} vertices — {4}":
            "  [{0}] {1} «{2}»: {3} vértices — {4}",
        # v0.1.611 (D520) — the ends the region builder extends
        "one end is extended, see below":
            "un extremo se prolonga, ver abajo",
        "both ends are extended, see below":
            "los dos extremos se prolongan, ver abajo",
        "Ends inside the model and on no other boundary. The regions are "
        "built with them extended in a straight line to the external "
        "boundary:":
            "Extremos dentro del modelo y sin tocar ningún otro contorno. Las "
            "regiones se forman prolongándolos en línea recta hasta el "
            "contorno exterior:",
        "and beyond, where the line enters the model again":
            "y más allá, donde la línea vuelve a entrar en el modelo",
        "across {0}": "a través de {0}",
        "Inter-boundary intersections: ":
            "Cortes entre contornos: ",
        "Duplicate vertices removed: {0} (tolerance {1:.3g} m)":
            "Vértices duplicados eliminados: {0} (tolerancia {1:.3g} m)",
        "Critical drawdown level ({0}): {1}, FS = {2:.4f}":
            "Nivel de desembalse crítico ({0}): {1}, FS = {2:.4f}",
        "PF = {0:.2f} %, beta = {1:.3f}":
            "PF = {0:.2f} %, β = {1:.3f}",
        "probabilistic run failed":
            "el análisis probabilista falló",
        # v0.1.352 (D335) -- the two fallbacks the window wrote without tr()
        "sensitivity run failed":
            "el análisis de sensibilidad falló",
        "Back analysis failed.": "El retroanálisis falló.",
        "most sensitive: {0}":
            "la más influyente: {0}",
        "{0}. {1} ({2} pts)":
            "{0}. {1} ({2} puntos)",
        "<b>Project:</b> {0}<br><b>Boundaries:</b> {1}<br><b>Materials:</b> {2}<br><b>Supports:</b> {3}<br><b>Distributed loads:</b> {4}<br><b>Line loads:</b> {5}<br><b>Bounding box:</b> {6}<br><b>Search:</b> {7}<br><b>Author:</b> {8}":
            "<b>Proyecto:</b> {0}<br><b>Contornos:</b> {1}<br><b>Materiales:</b> {2}<br><b>Soportes:</b> {3}<br><b>Cargas repartidas:</b> {4}<br><b>Cargas lineales:</b> {5}<br><b>Rectángulo envolvente:</b> {6}<br><b>Búsqueda:</b> {7}<br><b>Autor:</b> {8}",
        "Distributed: {0:.1f} kN/m² ({1:.1f}, {2:.1f}) → ({3:.1f}, {4:.1f})  [{5}]":
            "Repartida: {0:.1f} kN/m² ({1:.1f}, {2:.1f}) → ({3:.1f}, {4:.1f})  [{5}]",
        "Line: {0:.1f} kN/m at ({1:.1f}, {2:.1f})  [{3}]":
            "Lineal: {0:.1f} kN/m en ({1:.1f}, {2:.1f})  [{3}]",
        "Generate FE Mesh":
            "Generar malla de elementos finitos",
        "Approximate number of elements:":
            "Número aproximado de elementos:",
        "Images (*.png *.jpg *.jpeg *.bmp);;All files (*)":
            "Imágenes (*.png *.jpg *.jpeg *.bmp);;Todos los archivos (*)",
        "Choose the method to modify the External Boundary:":
            "Elige cómo modificar el contorno exterior:",
        "[{0}] {1} '{2}' ({3} verts)":
            "[{0}] {1} «{2}» ({3} vértices)",
        # v0.1.432 (D399) -- a boundary that keeps its default name, by its
        # type alone; the kinds of focus object, as their menu entries; the
        # tool tips of the two disabled water levels of the tension crack
        "[{0}] {1} ({2} verts)":
            "[{0}] {1} ({2} vértices)",
        "[{0}] {1} (1 vert)":
            "[{0}] {1} (1 vértice)",
        "[{0}] {1} '{2}' (1 vert)":
            "[{0}] {1} «{2}» (1 vértice)",
        'Focus Window': 'Ventana de foco',
        'Focus Line': 'Línea de foco',
        'Focus Point': 'Punto de foco',
        'Focus Tangent': 'Tangente de foco',
        "No Water Table defined in this model. Add one first.":
            "Este modelo no tiene nivel freático. Añade uno primero.",
        "No Piezometric Lines defined. Add one first.":
            "No hay líneas piezométricas. Añade una primero.",
        "Boundary:":
            "Contorno:",
        "The Water Pressure Grid is read only with a grid groundwater method (Project Settings > Groundwater > Method), which also says what its values are.":
            "La rejilla de presiones de agua solo se lee con un método de agua por rejilla (Ajustes de proyecto > Agua subterránea > Método), que además dice qué son sus valores.",
        # v0.1.290 (D291) — the 26 menu actions of MainWindow._mk and the messages
        # of the main window, now tr() templates
        "Generate Report...":
            "Generar informe...",
        "Zoom Mouse":
            "Zoom con el ratón",
        "Select":
            "Seleccionar",
        "Water Pressure Grid...":
            "Rejilla de presiones de agua...",
        "Back Analysis of Support Force...":
            "Retroanálisis de la fuerza de soporte...",
        "Random Variables...":
            "Variables aleatorias...",
        "Compute Statistics":
            "Calcular estadística",
        "Show Statistics":
            "Mostrar estadística",
        "Define Hydraulic Properties...":
            "Definir propiedades hidráulicas...",
        "Generate FE Mesh...":
            "Generar malla de elementos finitos...",
        "Reset FE Mesh":
            "Borrar la malla de elementos finitos",
        "Set Boundary Conditions...":
            "Definir condiciones de contorno...",
        "Transient Groundwater...":
            "Agua subterránea transitoria...",
        "Compute Groundwater":
            "Calcular agua subterránea",
        "Interpret Groundwater":
            "Interpretar agua subterránea",
        "Move Boundary":
            "Mover contorno",
        "Copy Boundary":
            "Copiar contorno",
        "Scale Boundary...":
            "Escalar contorno...",
        "Rotate Boundary...":
            "Rotar contorno...",
        "Expand / Shrink External...":
            "Expandir / contraer el contorno exterior...",
        "Convert Boundary...":
            "Convertir contorno...",
        "Edit Coordinates...":
            "Editar coordenadas...",
        "Selection Filter...":
            "Filtro de selección...",
        "Stretch Support":
            "Estirar soporte",
        "Define Tension Crack...":
            "Definir grieta de tracción...",
        "Terminal":
            "Terminal de Python",
        "Tool: {0} — interactive placement scheduled for next release":
            "Herramienta: {0} — la colocación interactiva llegará en una versión próxima",
        "Report saved to {0}":
            "Informe guardado en {0}",
        "Report generated successfully:\n{0}":
            "Informe generado:\n{0}",
        # v0.1.637 (D561)
        "There is no printer installed. Export Image writes the view to a "
        "file.":
            "No hay ninguna impresora instalada. Exportar imagen guarda la "
            "vista en un archivo.",
        "Printed to the file {0}": "Impreso en el archivo {0}",
        "Sent to the printer {0}": "Enviado a la impresora {0}",
        "the printer did not start the page":
            "la impresora no empezó la página",
        "There is nothing to print: draw or open a model first.":
            "No hay nada que imprimir: dibuja o abre antes un modelo.",
        "Canvas image copied to clipboard.":
            "Imagen del lienzo copiada al portapapeles.",
        "Grid set to Auto (computed from model bounding box)":
            "Rejilla en automático (calculada del rectángulo que envuelve el modelo)",
        "Grid: {0}×{1} intervals ({2}×{3} centres) in x∈[{4:.1f}, {5:.1f}], y∈[{6:.1f}, {7:.1f}]":
            "Rejilla: {0}×{1} intervalos ({2}×{3} centros) en x∈[{4:.1f}, {5:.1f}], y∈[{6:.1f}, {7:.1f}]",
        "Click two opposite corners on the canvas. The dialog will update with the picked bounds; press OK to apply.":
            "Pulsa dos esquinas opuestas en el lienzo. El diálogo se actualizará con los límites elegidos; pulsa Aceptar para aplicarlos.",
        "FE mesh cleared":
            "Malla de elementos finitos borrada",
        # v0.1.369 (D343) -- el metodo por su nombre y la fuerza con sus unidades
        "Back analysis ({0}): required force {1:.1f} {7} for FS = {2:g}  (active {3:.1f} {7}, passive {4:.1f} {7}; surface FoS without support {5:.4f}, {6} surfaces)":
            "Retroanálisis ({0}): fuerza necesaria {1:.1f} {7} para FS = {2:g}  (activa {3:.1f} {7}, pasiva {4:.1f} {7}; FS de la superficie sin soporte {5:.4f}, {6} superficies)",
        "Groundwater solved in {0} iterations; u from {1:.1f} to {2:.1f}{3}":
            "Agua subterránea resuelta en {0} iteraciones; u de {1:.1f} a {2:.1f}{3}",
        "Support added ({0} total). Click again to add another, or Esc to finish.":
            "Soporte añadido ({0} en total). Pulsa otra vez para añadir otro, o Esc para terminar.",
        "Click two points along the slope boundary; pattern will be generated automatically.":
            "Pulsa dos puntos sobre el contorno del talud; el patrón se generará solo.",
        "Pattern generated: {0} supports added ({1} total).":
            "Patrón generado: {0} soportes añadidos ({1} en total).",
        "Click the start point of the load on a boundary, then the end point. Esc to cancel.":
            "Pulsa el punto inicial de la carga sobre un contorno y después el final. Esc para cancelar.",
        "Distributed Load added: {0:.1f} kN/m² between ({1:.2f},{2:.2f}) and ({3:.2f},{4:.2f})":
            'Carga distribuida añadida: {0:.1f} kN/m² entre ({1:.2f},{2:.2f}) y ({3:.2f},{4:.2f})',
        "Click on a boundary to place the line load. Esc to cancel.":
            "Pulsa sobre un contorno para colocar la carga lineal. Esc para cancelar.",
        "Deleted {0} distributed + {1} line loads.":
            "Eliminadas {0} cargas repartidas y {1} lineales.",
        "Line Load added at ({0:.2f}, {1:.2f}): {2:.1f} kN/m":
            "Carga lineal añadida en ({0:.2f}, {1:.2f}): {2:.1f} kN/m",
        "Pick a material, then click a region on the canvas to paint it.":
            "Elige un material y pulsa una región del lienzo para pintarla.",
        "Painted region with '{0}'.":
            "Región pintada con «{0}».",
        # v0.1.432 (D399) -- «contorno» carries the gender, so the five
        # feminine types agree too («Añadido Línea de desembalse» did not)
        "Added {0} with {1} vertices":
            "Contorno añadido: {0}, con {1} vértices",
        # v0.1.432 (D399) -- the singular, for a Block Search point
        "Added {0} with 1 vertex":
            "Contorno añadido: {0}, con 1 vértice",
        "Vertex inserted":
            "Vértice insertado",
        "Moved {0} by ({1:+.2f}, {2:+.2f})":
            "Contorno movido: {0} ({1:+.2f}, {2:+.2f})",
        "Vertex deleted":
            "Vértice eliminado",
        "Vertex moved":
            "Vértice movido",
        "External offset by {0:+.2f} m":
            "Contorno exterior desplazado {0:+.2f} m",
        "Demo slope loaded.":
            "Talud de ejemplo cargado.",
        "Current project has unsaved changes. Save first?":
            "El proyecto tiene cambios sin guardar. ¿Guardar primero?",
        # v0.1.549 (spec 011) -- a double click on a .ogr that is gone
        "{0} not found: a new project is open instead.":
            "No se encuentra {0}: queda abierto un proyecto nuevo.",
        "Loaded {0}":
            "Cargado {0}",
        "Saved {0}":
            "Guardado {0}",
        "No analysis results available. Run Compute first.":
            "No hay resultados de análisis. Calcula primero.",
        "Surface search configured: {0}":
            "Búsqueda de superficies configurada: {0}",
        "No mesh generated. An External boundary with a valid closed polygon is required.":
            "No se generó la malla. Hace falta un contorno exterior que sea un polígono cerrado válido.",
        "No FE mesh to reset":
            "No hay malla de elementos finitos que borrar",
        "{0} random variable(s) defined":
            "{0} variable(s) aleatoria(s) definida(s)",
        "Run Compute Statistics first.":
            "Calcula primero la estadística.",
        "Define some materials first.":
            "Define primero algún material.",
        "Generate the FE mesh first.":
            "Genera primero la malla de elementos finitos.",
        "Boundary conditions: {0} nodes, {1} segments":
            "Condiciones de contorno: {0} nodos, {1} segmentos",
        "Transient: {0}, {1} stage(s)":
            "Transitorio: {0}, {1} etapa(s)",
        "Compute the groundwater analysis first.":
            "Calcula primero el agua subterránea.",
        "Water pressure grid: {0} points":
            "Rejilla de presiones de agua: {0} puntos",
        "No methods produced results.":
            "Ningún método dio resultados.",
        "Statistics of an earlier model: compute them again.":
            "Estadística de un modelo anterior: vuelve a calcularla.",
        "Narrower than asked for: the model is too tall. ":
            "Más estrecha de lo pedido: el modelo es demasiado alto. ",
        "With a result ({0}): {1}; open Interpret.":
            "Con resultado ({0}): {1}; abre Interpretar.",
        "{0}: no critical surface.":
            "{0}: sin superficie crítica.",
        "No valid failure surface found.":
            "No se encontró ninguna superficie de rotura válida.",
        "Run Compute first (Ctrl+T).":
            "Calcula primero (Ctrl+T).",
        "{0} support types defined":
            "{0} tipos de soporte definidos",
        "No support types":
            "No hay tipos de soporte",
        "No support types are defined yet.\n\nOpen Properties → Define Support... first to create at least one support type.":
            "Aún no hay tipos de soporte.\n\nAbre primero Propiedades → Definir soporte... y crea al menos uno.",
        "No support types are defined yet.\n\nOpen Properties → Define Support... first.":
            "Aún no hay tipos de soporte.\n\nAbre primero Propiedades → Definir soporte....",
        "Support deleted ({0} remain). Click another or Esc to finish.":
            "Soporte eliminado (quedan {0}). Pulsa otro o Esc para terminar.",
        "Support deleted.":
            "Soporte eliminado.",
        "Seismic records: {0}":
            "Registros sísmicos: {0}",
        "No loads in the project.":
            "El proyecto no tiene cargas.",
        "No Tension Crack boundary in the project.\n\nAdd one first via Boundaries → Add Tension Crack.":
            "El proyecto no tiene grieta de tracción.\n\nAñade una primero en Contornos → Añadir grieta de tracción.",
        "Tension Crack: {0}":
            "Grieta de tracción: {0}",
        "No materials defined yet.\nUse Properties → Define Materials… first.":
            "Aún no hay materiales.\nUsa primero Propiedades → Definir materiales….",
        "Pick a material in the Assign panel first.":
            "Elige primero un material en el panel de asignación.",
        "Draw the External Boundary first.":
            "Dibuja primero el contorno exterior.",
        "Added vertex ({0:+.3f}, {1:+.3f})":
            "Vértice añadido ({0:+.3f}, {1:+.3f})",
        "Activate a boundary drawing tool first (Ctrl+1 … Ctrl+6).":
            "Activa primero una herramienta de dibujo de contornos (Ctrl+1 … Ctrl+6).",
        "Deleted {0}":
            "Contorno eliminado: {0}",
        "Copied {0}":
            "Contorno copiado: {0}",
        "Moved {0} by ({1:.2f}, {2:.2f})":
            "Contorno movido: {0} ({1:.2f}, {2:.2f})",
        "Converted to {0}":
            "Convertido en {0}",
        "Assign Material by Clicking applies to Material and Weak Layer boundaries only. Use Properties → Assign Materials Panel to paint regions.":
            "Asignar material con clic solo se aplica a contornos de material y a capas débiles. Para pintar regiones, usa Propiedades → Panel de asignar materiales.",
        "Material assigned.":
            "Material asignado.",
        "Click and drag a vertex to move it.":
            "Pulsa y arrastra un vértice para moverlo.",
        "Region at ({0:.2f}, {1:.2f}) → {2}":
            "Región en ({0:.2f}, {1:.2f}) → {2}",
        "No region under ({0:.2f}, {1:.2f}).":
            "No hay ninguna región en ({0:.2f}, {1:.2f}).",
        "Cannot delete — boundary must keep at least 2 vertices.":
            "No se puede eliminar: el contorno debe conservar al menos 2 vértices.",
        # v0.1.415 (D353) — the result first, the boundary after it
        "Scaled ×{0}: {1}": "Escalado ×{0}: {1}",
        "Rotated {0:g}°: {1}": "Rotado {0:g}°: {1}",
        "Expand / Shrink":
            "Expandir / contraer",
        "No External Boundary in the project.":
            "El proyecto no tiene contorno exterior.",
        "Expand / Shrink External":
            "Expandir / contraer el contorno exterior",
        "Simplified from {0} to {1} vertices":
            "Simplificado de {0} a {1} vértices",
        "Coordinates updated":
            "Coordenadas actualizadas",
        "Selection filter: {0}":
            "Filtro de selección: {0}",
        "Select Boundary":
            "Elegir contorno",
        "No boundaries defined.":
            "No hay contornos definidos.",
        "Current project has unsaved changes. Load demo anyway?":
            "El proyecto tiene cambios sin guardar. ¿Cargar el ejemplo de todos modos?",
        "Could not open project:\n{0}":
            "No se pudo abrir el proyecto:\n{0}",
        "The 'reportlab' package is required for PDF reports.\nInstall it with:  pip install reportlab":
            "Para los informes PDF hace falta el paquete «reportlab».\nInstálalo con:  pip install reportlab",
        "Failed to generate report:\n{0}":
            "No se pudo generar el informe:\n{0}",
        "Mesh generation failed: {0}":
            "Falló la generación de la malla: {0}",
        "Hydraulic properties updated":
            "Propiedades hidráulicas actualizadas",
        "Transient analysis produced no results.":
            "El análisis transitorio no dio resultados.",
        "Seismic load: k_h = {0:+.3f}, k_v = {1:+.3f}":
            "Carga sísmica: k_h = {0:+.3f}, k_v = {1:+.3f}",
        "Seismic load disabled":
            "Carga sísmica desactivada",
        "Deleted Distributed Load: {0:.1f} kN/m²":
            'Carga distribuida eliminada: {0:.1f} kN/m²',
        "Replace External Boundary":
            "Sustituir el contorno exterior",
        "An External Boundary already exists. Replace it with the new one?\n\n(The old external will be removed; material boundaries remain untouched.)":
            "Ya hay un contorno exterior. ¿Sustituirlo por el nuevo?\n\n(Se quitará el exterior anterior; los contornos de material no cambian.)",
        "External Boundary replaced with {0} vertices":
            "Contorno exterior sustituido por uno de {0} vértices",
        "Click and drag the boundary to move it.":
            "Pulsa y arrastra el contorno para moverlo.",
        "Failed: {0}":
            "Falló: {0}",
        "Unexpected failure: {0}":
            "Fallo inesperado: {0}",
        "Deleted Line Load: {0:.1f} kN/m":
            "Carga lineal eliminada: {0:.1f} kN/m",
        "Drawing discarded (External already exists).":
            "Dibujo descartado (ya hay un contorno exterior).",
        "expanded":
            "expandido",
        "shrunk":
            "contraído",
        "External Boundary successfully <b>{0}</b>.<br><br>Do you want to convert the deleted segments of the original External Boundary into a Material Boundary?<br><br>(This is useful if you want to keep the original ground surface as a geological reference — e.g. for a fill or an excavation.)":
            "Contorno exterior <b>{0}</b> correctamente.<br><br>¿Quieres convertir los tramos eliminados del contorno exterior original en un contorno de material?<br><br>(Sirve para conservar la superficie original del terreno como referencia geológica, p. ej. en un relleno o una excavación.)",
        "Expand/Shrink: FIRST click must be ON the External (snap — green cross). Intermediate points go OUTSIDE (expand) or INSIDE (shrink). LAST click must also be ON the External. Right-click → Done when finished.":
            "Expandir/contraer: el PRIMER clic debe caer SOBRE el contorno exterior (forzado — cruz verde). Los puntos intermedios van FUERA (expandir) o DENTRO (contraer). El ÚLTIMO clic también debe caer SOBRE el contorno exterior. Clic derecho → Hecho al terminar.",
        # v0.1.289 (D290) — the language notice, now true: the choice is saved
        "Language changed. Restart OGR Slip2D to see the menus and toolbars in it.":
            "Idioma cambiado. Reinicia OGR Slip2D para ver en él los menús y las barras de herramientas.",
        # v0.1.288 (D289) — why a groundwater entry is disabled
        "Needs a finite-element groundwater method: choose one in Project Settings > Groundwater.":
            "Necesita un método de agua subterránea por elementos finitos: elígelo en Ajustes de proyecto > Agua subterránea.",
        "Needs the finite-element mesh: Groundwater > Mesh.":
            "Necesita la malla de elementos finitos: Agua subterránea > Malla.",
        "Needs a groundwater result: compute the groundwater first.":
            "Necesita un resultado de agua subterránea: calcula primero el agua.",
        # v0.1.286 (D287) — rules.MATERIAL_IN_USE
        "{0} cannot be removed: {1} region(s) and {2} weak layer(s) use it. Assign them another material first.": "{0} no se puede quitar: lo usan {1} región(es) y {2} capa(s) débil(es). Asígnales otro material primero.",
        # v0.1.280 (D284): rules.MESH_ORPHAN_ELEMENTS / MESH_OF_ANOTHER_MODEL
        "{0} element(s) of the mesh belong to a material that no longer exists. Regenerate the mesh.":
            "{0} elemento(s) de la malla pertenecen a un material que ya no existe. Regenera la malla.",
        "The mesh was generated for another geometry or material assignment. Regenerate the mesh.":
            "La malla se generó para otra geometría u otra asignación de materiales. Regenera la malla.",
        "Negative pore pressure cutoff":
            "Tope de presión intersticial negativa",
        "Cutoff value:": "Valor del tope:",
        "Caps the matric suction used in the shear strength. It bites "
        "wherever a material declares Unsaturated Shear Strength "
        "parameters — EITHER of them: with phi_b it bounds the extra "
        "cohesion, and with an air entry value it bounds the negative "
        "pore pressure itself. Only a material with both at zero is "
        "unaffected.":
            'Acota la succión matricial que entra en la resistencia. Muerde siempre que un material declare parámetros de resistencia no saturada, y basta CUALQUIERA de los dos: con phi_b acota la cohesión añadida, y con un valor de entrada de aire acota la propia presión intersticial negativa. Solo un material con los dos a cero no se entera.',

        "This project has no transient groundwater stages, so there is "
        "no factor-of-safety history to compute. Turn on Transient "
        "Groundwater and define the stages first.":
            "Este proyecto no tiene etapas de filtración transitoria, "
            "así que no hay historia del factor de seguridad que "
            "calcular. Activa antes la filtración transitoria y define "
            "las etapas.",
        "No material takes its pore pressure from the finite-element "
        "seepage field, so the stage factors of safety would ignore the "
        "computed water pressures entirely.":
            "Ningún material toma su presión intersticial del campo de "
            "filtración por elementos finitos, así que los factores por "
            "etapa ignorarían por completo las presiones calculadas.",
        # v0.1.270 (D268)
        "The initial steady state of the transient analysis did not "
        "converge, so every stage starts from an unconverged field (see "
        "each stage's initial-state warning).":
            "El permanente inicial del análisis transitorio no convergió, "
            "así que todas las etapas parten de un campo no convergido "
            "(véase el aviso del estado inicial de cada etapa).",

        # --- v0.1.155 · notas del análisis -------------------------
        "Analysis Notes": "Notas del análisis",
        "Analysis Notes...": "Notas del análisis...",
        "Note": "Nota",
        "Copy all": "Copiar todo",
        "Model": "Modelo",
        "The last analysis produced no notes.":
            "El último análisis no ha generado ninguna nota.",
        "%d note(s) from the last analysis. They report what the run "
        "decided or could not do; none of them changes a factor of "
        "safety.":
            "%d nota(s) del último análisis. Informan de lo que el "
            "cálculo decidió o no pudo hacer; ninguna de ellas cambia un "
            "factor de seguridad.",
        "%s  [+%d more — Analysis > Analysis Notes]":
            "%s  [+%d más — Análisis > Notas del análisis]",
        # --- v0.1.363 (D340) · los avisos de los otros cálculos, en el
        # panel bajo su nombre, y la barra diciendo que están ahí.
        "{0}  [{1} note(s) — Analysis > Analysis Notes]":
            "{0}  [{1} nota(s) — Análisis > Notas del análisis]",
        "Stage {0}: t = {1:g}": "Etapa {0}: t = {1:g}",
        # --- v0.1.366 (D362) · Cancelar que para, y la fase de la
        # optimización en el diálogo de progreso.
        "Cancelling...": "Cancelando...",
        "Optimizing the critical surface...":
            "Optimizando la superficie crítica...",
        "{0} cancelled: nothing was changed.":
            "Se ha cancelado «{0}»: no se ha cambiado nada.",
        # --- v0.1.400 (D385) · el archivo de resultados, fuera del hilo de
        # la ventana: lo que se dice al esperarlo y si no se pudo escribir.
        "Saving the results file...":
            "Guardando el archivo de resultados...",
        "The results file could not be saved: {0}":
            "No se pudo guardar el archivo de resultados: {0}",
        # --- v0.1.370 (D344) · las fórmulas de Definir materiales que llevan
        # palabras (los símbolos, iguales), y textos fijos que seguían en inglés.
        # Las fórmulas solo de símbolos no llevan entrada: tr() las devuelve tal cual.
        'c and tan φ vary linearly with angle to bedding':
            'c y tan φ varían linealmente con el ángulo respecto a la estratificación',
        'τ = f(σ′ₙ)  (piecewise-linear table)':
            'τ = f(σ′ₙ)  (tabla lineal a tramos)',
        'τ = c(σ′ₙ) + σ′ₙ · tan φ(σ′ₙ)  (c, φ interpolated)':
            'τ = c(σ′ₙ) + σ′ₙ · tan φ(σ′ₙ)  (c, φ interpolados)',
        'τ = f(σ′ₙ)  (step function table)':
            'τ = f(σ′ₙ)  (tabla de función escalonada)',
        'cu(x, y), or c(x, y) + σ′ₙ · tan φ(x, y), interpolated':
            'cu(x, y), o c(x, y) + σ′ₙ · tan φ(x, y), interpolados',
        'τ = A + σ′_v · S · OCR^m  (≥ su_min)':
            'τ = A + σ′_v · S · OCR^m  (≥ su_mín)',
        '(c, φ) per range of base angle, −90° to +90°':
            '(c, φ) por intervalo del ángulo de base, de −90° a +90°',
        'material per range of base angle, −90° to +90°':
            'material por intervalo del ángulo de base, de −90° a +90°',
        'τ = (1 − t)·τ_bedding + t·τ_rock mass, t linear in the angle to bedding':
            'τ = (1 − t)·τ_estratificación + t·τ_macizo rocoso, t lineal en el ángulo respecto a la estratificación',
        'τ = c_top + Δc·(distance to slope)':
            'τ = c_top + Δc·(distancia al talud)',
        'SF': 'FS',
        'probability of failure': 'probabilidad de rotura',
        'Probability of failure (%)': 'Probabilidad de rotura (%)',
        'Length dimension': 'Cota de longitud',
        'Angle dimension': 'Cota angular',
        'Axes': 'Ejes',
        'Water level symbol': 'Símbolo de nivel de agua',
        'Image': 'Imagen',
        '{0}_report.pdf': '{0}_informe.pdf',
        'analysis': 'análisis',
        'PDF Files (*.pdf)': 'Archivos PDF (*.pdf)',
        'OGR Project (*.ogr *.json);;All Files (*)': 'Proyecto OGR (*.ogr *.json);;Todos los archivos (*)',
        'OGR Project (*.ogr);;All Files (*)': 'Proyecto OGR (*.ogr);;Todos los archivos (*)',
        'DXF drawings (*.dxf);;All files (*)': 'Dibujos DXF (*.dxf);;Todos los archivos (*)',
        'OGR projects (*.ogr);;All files (*)': 'Proyectos OGR (*.ogr);;Todos los archivos (*)',
        'PNG (*.png);;SVG (*.svg);;All files (*)': 'PNG (*.png);;SVG (*.svg);;Todos los archivos (*)',
        'CSV (*.csv);;All files (*)': 'CSV (*.csv);;Todos los archivos (*)',
        'Text (*.txt);;CSV (*.csv)': 'Texto (*.txt);;CSV (*.csv)',
        'Import grid points': 'Importar puntos de la rejilla',
        'CSV / text files (*.csv *.txt *.dat);;All files (*)': 'CSV / archivos de texto (*.csv *.txt *.dat);;Todos los archivos (*)',

        # --- v0.1.160 · cadenas que dejan de nombrar al
        # producto de referencia, y los nombres de paleta, que se
        # enseñaban sin traducir. «Viridis» no lleva entrada a
        # propósito: es nombre propio, igual que «Monte Carlo».
        "Rainbow (24 bands)": "Arcoíris (24 bandas)",
        "Stability": "Estabilidad",
        "Hot to cold": "De cálido a frío",
        "Blue to red": "De azul a rojo",
        "Greyscale": "Escala de grises",
        "Accessible": "Accesible",
        "Draw polyline (recommended)":
            "Dibujar polilínea (recomendado)",
        "Numeric offset (all edges by a fixed distance)":
            "Desplazamiento numérico (todos los lados una distancia "
            "fija)",
        "c-coefficient in T_k = T_0 · exp(-c · k^(1/n)). "
        "Default 8.0, from Su (2009).":
            "Coeficiente c de T_k = T_0 · exp(-c · k^(1/n)). "
            "Por defecto 8,0, de Su (2009).",

        # --- v0.1.218 · D209: la función anisótropa por tramos --------
        "Angle to (°)": "Ángulo hasta (°)",
        "c (kPa)": "c (kPa)",
        "φ (°)": "φ (°)",
        "This table was saved as interpolated points by a version "
        "before 0.1.218. Each row is now a range (angle to, c, φ), as the "
        "reference documents this strength type: review it, then adopt it "
        "or edit it.":
            'Esta tabla se guardó como puntos interpolados con una versión anterior a la 0.1.218. Cada fila es ahora un tramo (ángulo hasta, c, φ), como documenta la referencia este tipo de resistencia: revísala y después adóptala o edítala.',
        "Row %d of the table is not three numbers.":
            "La fila %d de la tabla no son tres números.",
        "In material %s:": "En el material %s:",

        # --- v0.1.225 · D218 y D216: Generalized Anisotropic y A, B -----
        "This material links an anisotropic surface. Since 0.1.225 "
        "its ranges are absolute slice base inclinations, measured "
        "from the horizontal, as the reference defines them; before, "
        "the surface's bedding was subtracted first. Accepting keeps "
        "the ranges and removes the link.":
            "Este material enlaza una superficie anisótropa. Desde la "
            "0.1.225 sus tramos son inclinaciones absolutas de la base de "
            "la dovela, medidas desde la horizontal, como los define la "
            "referencia; antes se restaba primero el buzamiento de la "
            "superficie. Al aceptar se conservan los tramos y se quita el "
            "enlace.",

        # --- v0.1.227 · D217: tablas con unidades y filas que no son números
        "Normal stress (%s)": "Tensión normal (%s)",
        "Shear strength (%s)": "Resistencia al corte (%s)",
        "Cohesion (%s)": "Cohesión (%s)",
        "Friction angle (°)": "Ángulo de rozamiento (°)",
        # --- v0.1.246 · D229: la Discrete Function de la referencia
        "X (%s)": "Coordenada x (%s)",
        "Y (%s)": "Coordenada y (%s)",
        "Cohesion cu (%s)": "Resistencia sin drenaje cu (%s)",
        "Data points:": "Puntos de datos:",
        "Function type:": "Tipo de función:",
        "Interpolation method:": "Método de interpolación:",
        "Undrained (phi = 0)": "Sin drenaje (φ = 0)",
        "Drained (c, phi)": "Drenado (c, φ)",
        "Inverse Distance": "Inverso de la distancia",
        "TIN Triangulation": "Triangulación TIN",
        "Thin Plate Spline": "Spline de placa delgada",
        "Linear by Elevation": "Lineal por cota",
        "Where the method cannot answer (outside the triangles of a TIN, a spline that cannot be solved), a local thin plate spline over the ten nearest points does, and inverse distance where that fails too.":
            "Donde el método no puede responder (fuera de los triángulos "
            "de un TIN, un spline que no se puede resolver), responde un "
            "spline de placa delgada local con los diez puntos más "
            "próximos, y el inverso de la distancia si también falla.",
        # --- v0.1.248 · D231a: «Angle or Surface» de Generalized
        "Input type:": "Tipo de entrada:",
        "Angle Range": "Rango de ángulos",
        "Angle or Surface": "Ángulo o superficie",
        "Base material:": "Material base:",
        "Anisotropy definition:": "Definición de la anisotropía:",
        "Angle": "Ángulo",
        "Surface": "Superficie",
        "Mapping function:": "Función de transición:",
        "A and B": "A y B",
        "Cosine": "Coseno",
        "Linear": "Lineal",
        "Several joints:": "Varias juntas:",
        "Worst case": "Peor caso",
        "Closest": "Más próxima",
        "Use the base material where it is weaker":
            "Usar el material base donde sea más débil",
        "Joints:": "Juntas:",
        "Joint angle (°)": "Ángulo de la junta (°)",
        "Half-width A (°)": "Semiancho A (°)",
        "Transition end B (°)": "Fin de la transición B (°)",
        # --- v0.1.249 · D231b: juntas por superficie
        "Anisotropic surface": "Superficie anisótropa",
        "Draw an anisotropic surface first to define the joints by "
        "surface.":
            'Dibuja antes una superficie anisótropa para definir las juntas por superficie.',
        "(a surface no longer in the model)":
            "(una superficie que ya no está en el modelo)",
        "Row %d of the table: A and B must be numbers.":
            "Fila %d de la tabla: A y B tienen que ser números.",
        "This anisotropic surface is read by the joints of a Generalized "
        "Anisotropic material: change them first.":
            'Esta superficie anisótropa la leen las juntas de un material anisótropo generalizado: cámbialas primero.',
        "How the strength goes from the joint's to the base's as the slice "
        "base turns away from the joint: A and B as in Anisotropic Linear, "
        "the S-shaped cosine curve (sin² of the offset) or a straight line "
        "from 0 to 90 degrees.":
            "Cómo pasa la resistencia de la de la junta a la de la base "
            "según la base de la dovela se aparta de la junta: A y B como en "
            "Anisotropic Linear, la curva en S del coseno (sen² del desfase) "
            "o una recta de 0 a 90 grados.",
        "Worst case: the joint that gives the lowest strength. Closest: the "
        "joint most closely aligned with the slice base, the first of the "
        "list on a tie.":
            "Peor caso: la junta que da la menor resistencia. Más próxima: "
            "la junta más alineada con la base de la dovela; en empate, la "
            "primera de la lista.",
        "Row %d of the table: the angle, A and B must be numbers.":
            "Fila %d de la tabla: el ángulo, A y B tienen que ser números.",
        # --- v0.1.247 · D230: el agua de los hijos de Generalized
        "Use the water parameters of the parent material":
            "Usar los parámetros de agua del material padre",
        "Ticked, every slice base takes the water of this material. "
        "Unticked, a base whose range takes a material takes that "
        "material's water (water surface, Hu, Ru, grid, B-bar and "
        "unsaturated strength). The weight is always this material's, "
        "and the rapid drawdown always the range's material's.":
            "Marcada, la base de cada dovela toma el agua de este material. "
            "Desmarcada, una base cuyo tramo toma un material toma el agua "
            "de ese material (superficie de agua, Hu, Ru, rejilla, B̄ y "
            "resistencia no saturada). El peso es siempre el de este "
            "material, y el desembalse rápido siempre el del material del "
            "tramo.",
        "Row %d of the table is not %d numbers.":
            "La fila %d de la tabla no son %d números.",
        "Unsaturated shear strength angle. 0 means matric suction "
        "does not contribute to strength (conservative default).":
            "Ángulo de resistencia no saturada. Con 0 la succión matricial "
            "no aporta resistencia (valor por defecto, conservador).",
        "Air entry value: matric suction below which the saturated "
        "friction angle still governs (bilinear envelope).":
            "Valor de entrada de aire: succión matricial por debajo de la "
            "cual sigue rigiendo el ángulo de rozamiento saturado "
            "(envolvente bilineal).",

        # --- v0.1.228 · D218b: el editor de tramos de Generalized ------
        "Angle ranges:": "Tramos de ángulo:",
        "(own model: %s)": "(modelo propio: %s)",
        "(own model: %s; its link is broken)":
            "(modelo propio: %s; su enlace está roto)",
        "Row %d of the table: «angle to» is not a number.":
            "Fila %d de la tabla: «ángulo hasta» no es un número.",
        "%s cannot be removed: the ranges of %s take its strength. Change "
        "them first.":
            'No se puede quitar %s: los tramos de %s toman su resistencia. Cámbialos antes.',

        # --- v0.1.229 · D215: Snowden de la referencia y la función C/Phi
        "Bedding Strength Function...":
            "Función de resistencia de la estratificación...",
        "Rock Mass Strength Function...":
            "Función de resistencia del macizo rocoso...",
        "Define Bedding Strength Function":
            "Definir la función de resistencia de la estratificación",
        "Define Rock Mass Strength Function":
            "Definir la función de resistencia del macizo rocoso",
        "Shear-Normal function": "Función corte-normal",
        "Cohesion-Friction function": "Función cohesión-fricción",
        "(not a valid function)": "(no es una función válida)",
        "%s, %d row(s)": "%s, %d fila(s)",
        "This function is not a shear-normal or a C/Phi function; a new "
        "one is shown.":
            "Esta función no es corte-normal ni C/Phi; se muestra una "
            "nueva.",
        "This material was saved by a version before 0.1.229, with c1, "
        "φ1, c2, φ2 and a single B and a cosine transition. The model is "
        "now the reference's: a linear transition between a bedding and a "
        "rock mass strength function, with A1, B1, A2 and B2. What is "
        "shown is the nearest such form, whose numbers are not the old "
        "ones: review it, then adopt it or edit it.":
            'Este material se guardó con una versión anterior a la 0.1.229, con c1, φ1, c2, φ2, un solo B y una transición en coseno. El modelo es ahora el de la referencia: una transición lineal entre una función de resistencia de la estratificación y otra del macizo rocoso, con A1, B1, A2 y B2. Lo que se enseña es la forma de ese modelo más parecida, cuyos números no son los de antes: revísalo y después adóptalo o edítalo.',

        # --- v0.1.219 · D206: el sismo, sólo sobre el suelo -------------
        "<b>Pseudo-static seismic load.</b><br>"
        "Applied to every slice as a body force proportional to the "
        "weight of its soil; distributed and line loads and ponded "
        "water carry none.<br><br>"
        "<i>k_h ≥ 0 → always in the direction of failure</i><br>"
        "<i>k_v positive → downward (gravity-like)</i>":
            "<b>Carga sísmica pseudoestática.</b><br>"
            "Se aplica a cada dovela como una fuerza de masa proporcional "
            "al peso de su suelo; las cargas repartidas y lineales y el "
            "agua embalsada no llevan ninguna.<br><br>"
            "<i>k_h ≥ 0 → siempre en el sentido de la rotura</i><br>"
            "<i>k_v positivo → hacia abajo (como la gravedad)</i>",
        "The stored k_h was negative (%g). k_h is a magnitude that "
        "always acts in the direction of failure: enter it positive.":
            'El k_h guardado era negativo (%g). k_h es una magnitud que actúa siempre en el sentido de la rotura: introdúcelo positivo.',

        # --- v0.1.566 · D536: la resistencia nula de una base en tracción -
        'Slice base strength': 'Resistencia de la base de la dovela',
        'Zero shear strength for a base in tension':
            'Resistencia al corte nula en una base en tracción',
        'A slice base in tension whose strength c + σ′·tan φ′ would be '
        'negative resists nothing: τ = max(0, c + σ′·tan φ′). The cohesion '
        'is kept while that sum stays positive. Off, the base resists with '
        'the negative strength the straight envelope gives below σ′ = 0, '
        'which pulls the mass down the slope. Read by every method except '
        "Sarma's; the reference program applies the same rule by default.":
            'Una base de dovela en tracción cuya resistencia c + σ′·tan φ′ '
            'saldría negativa no resiste nada: τ = máx(0, c + σ′·tan φ′). '
            'La cohesión se conserva mientras esa suma siga siendo positiva. '
            'Desactivado, la base resiste con la resistencia negativa que da '
            'la envolvente recta por debajo de σ′ = 0, que tira de la masa '
            'talud abajo. Lo leen todos los métodos salvo el de Sarma; el '
            'programa de referencia aplica la misma regla por defecto.',
        'Zero shear strength for a base in tension is off (Project Settings '
        '> Methods): a slice base in tension whose strength c + σ′·tan φ′ '
        'is negative resists with that negative strength, which pulls the '
        "mass down the slope. Every method but Sarma's reads it; the "
        'reference program applies the zero strength by default.':
            'La resistencia al corte nula en una base en tracción está '
            'desactivada (Ajustes de proyecto > Métodos): una base de '
            'dovela en tracción cuya resistencia c + σ′·tan φ′ es negativa '
            'resiste con esa resistencia negativa, que tira de la masa talud '
            'abajo. La leen todos los métodos salvo el de Sarma; el programa '
            'de referencia aplica la resistencia nula por defecto.',
        'The decimal mark is the point: write 1.2, not 1,2.':
            'El separador decimal es el punto: escribe 1.2, no 1,2.',
        'Load Latest Results':
            'Cargar los últimos resultados',
        'There is a more recent result of this model: load it with Data > Load Latest Results.':
            'Hay un resultado más reciente de este modelo: cárgalo con Datos > Cargar los últimos resultados.',
        'There is no more recent result to load.':
            'No hay un resultado más reciente que cargar.',
        'Latest results loaded.':
            'Últimos resultados cargados.',
        'Force polygon: closed':
            'Polígono de fuerzas: cierra',
        'Force polygon: open by {0:.3g} kN/m':
            'Polígono de fuerzas: quedan {0:.3g} kN/m sin cerrar',
        'Horizontal force (kN/m)':
            'Fuerza horizontal (kN/m)',
        'Vertical force (kN/m)':
            'Fuerza vertical (kN/m)',
        'N is the total normal: it includes U.':
            'N es la normal total: incluye U.',
        'Dotted outside the mass ({0} of {1} faces): {2}':
            'De puntos, fuera de la masa ({0} de {1} caras): {2}',
        'a sign of tension there.':
            'señal de tracción en esa zona.',
        'this method does not give where the interslice forces act.':
            'este método no da dónde actúan las fuerzas entre dovelas.',
        'Outside the slice: {0}; {1}':
            'Fuera de la dovela: {0}; {1}',
        'The value goes from {0} to {1}.':
            'El valor va de {0} a {1}.',
        'it is the line its forces give, not the one the method assumes.':
            'es la línea que dan sus fuerzas, no la que supone el método.',
        # v0.1.624 (D528, spec 012 RF-10) -- the tip of a surface's factor
        'defined by the user':
            'definida por el usuario',
        'optimised':
            'optimizada',
        'Resisting and driving moments':
            'Momentos resistente y motor',
        'not applicable':
            'no aplica',
        'this method solves no moment equation':
            'este método no resuelve una ecuación de momentos',
        'the result does not carry the forces on the slice bases':
            'el resultado no lleva las fuerzas en las bases de las dovelas',
        'the forces the result carries do not give back its factor of safety':
            'las fuerzas que lleva el resultado no devuelven su factor de seguridad',
        'Resisting moment':
            'Momento resistente',
        'Driving moment':
            'Momento motor',
        'Active support moment':
            'Momento de los soportes activos',
        'Largest single support force':
            'Mayor fuerza de un solo soporte',
        'Total support force':
            'Fuerza total de los soportes',
        'Area of the slices':
            'Área de las dovelas',
        'Horizontal width':
            'Anchura horizontal',
        'Average height':
            'Altura media',
        # v0.1.624 (spec 012, RF-1 to RF-3) -- the data of a slice
        'Base x left (m)':
            'x de base izquierda (m)',
        'Base x right (m)':
            'x de base derecha (m)',
        'Top x left (m)':
            'x de techo izquierda (m)',
        'Top y left (m)':
            'y de techo izquierda (m)',
        'Top x right (m)':
            'x de techo derecha (m)',
        'Top y right (m)':
            'y de techo derecha (m)',
        'Horizontal seismic force, +x (kN/m)':
            'Fuerza sísmica horizontal, +x (kN/m)',
        'Vertical seismic force, downwards (kN/m)':
            'Fuerza sísmica vertical, hacia abajo (kN/m)',
        '─ Pore pressure ─':
            '─ Presión intersticial ─',
        'Positive pore pressure (kPa)':
            'Presión intersticial positiva (kPa)',
        'Initial pore pressure (kPa)':
            'Presión intersticial inicial (kPa)',
        'Excess pore pressure (kPa)':
            'Exceso de presión intersticial (kPa)',
        'Frictional part of τ_f (kPa)':
            'Parte friccional de τ_f (kPa)',
        'Cohesive part of τ_f (kPa)':
            'Parte cohesiva de τ_f (kPa)',
        'm-alpha coefficient':
            'Coeficiente m-alpha',
        'Strength parameters':
            'Parámetros de resistencia',
        'Resultant left (kN/m)':
            'Resultante izquierda (kN/m)',
        'Resultant right (kN/m)':
            'Resultante derecha (kN/m)',
        'Resultant angle left (°)':
            'Ángulo de la resultante izquierda (°)',
        'Resultant angle right (°)':
            'Ángulo de la resultante derecha (°)',
        'its strength model has no such parameter':
            'su modelo de resistencia no tiene ese parámetro',
        '%d values':
            '%d valores',
        "only Sarma's method solves it":
            'solo la resuelve el método de Sarma',
        'there is no solved result':
            'no hay un resultado resuelto',
        'this method does not resolve the interslice forces':
            'este método no resuelve las fuerzas entre dovelas',
        'the interslice forces could not be recovered':
            'no se pudieron recuperar las fuerzas entre dovelas',
        'no force on this face':
            'no hay fuerza en esta cara',
        'no horizontal seismic coefficient':
            'sin coeficiente sísmico horizontal',
        'no vertical seismic coefficient':
            'sin coeficiente sísmico vertical',
        'this method does not use vertical slices':
            'este método no usa dovelas verticales',
        'the strength of this base is not of the form c + σ′·tan φ':
            'la resistencia de esta base no es de la forma c + σ′·tan φ',
        'the pore pressure is not negative':
            'la presión intersticial no es negativa',
        'the pore pressure is not positive':
            'la presión intersticial no es positiva',
        'no pressure of undrained loading was computed':
            'no se ha calculado presión de una carga sin drenaje',
        'the water of a wedge is kept as one resultant':
            'el agua de una cuña se guarda como una sola resultante',
        'Previous slice, to the left':
            'Dovela anterior, a la izquierda',
        'Next slice, to the right':
            'Dovela siguiente, a la derecha',
        'Rows...':
            'Filas...',
        'Choose the rows of the table':
            'Elegir las filas de la tabla',
        'Copy Row':
            'Copiar fila',
        'Copy Table':
            'Copiar tabla',
        'Rows of the slice table':
            'Filas de la tabla de la dovela',
        # v0.1.624 (spec 012, RF-4) -- the values drawn on the surface
        'Normal stress on the base':
            'Tensión normal en la base',
        'Effective normal stress on the base':
            'Tensión normal efectiva en la base',
        'Shear strength of the base':
            'Resistencia al corte de la base',
        'Frictional part of the strength':
            'Parte friccional de la resistencia',
        'Cohesive part of the strength':
            'Parte cohesiva de la resistencia',
        'Pore pressure on the base':
            'Presión intersticial en la base',
        'Normal force on the base':
            'Fuerza normal en la base',
        'Weight of the slice':
            'Peso de la dovela',
        'max {0}':
            'máx. {0}',
        'min {0}':
            'mín. {0}',
        'Values on the Surface':
            'Valores sobre la superficie',
        'Bars':
            'Barras',
        'Maximum and minimum':
            'Máximo y mínimo',
        'All values':
            'Todos los valores',
        'Negative values on the opposite side':
            'Los valores negativos, al lado contrario',
        'pixels':
            'píxeles',
        'metres':
            'metros',
        'Draw as:':
            'Dibujar como:',
        'Labels:':
            'Rótulos:',
        'Size of the largest:':
            'Tamaño del mayor:',
        'Draw Values on Surface...':
            'Dibujar valores sobre la superficie...',
        'This surface has no value of it to draw.':
            'Esta superficie no tiene ningún valor de ese dato que dibujar.',
        # v0.1.624 (spec 012, RF-5) -- annotating an Interpret figure
        'Methods Table on the View':
            'Tabla de métodos en la vista',
        'Factor Label on Surface':
            'Rótulo del factor en la superficie',
        'Remove Factor Labels':
            'Quitar los rótulos del factor',
        'No surface has a factor label.':
            'Ninguna superficie tiene rótulo del factor.',
        'This surface already has its label: drag it.':
            'Esta superficie ya tiene su rótulo: arrástralo.',
        'Drag the table to place it. It is drawn in Interpret only: not saved in the model.':
            'Arrastra la tabla para colocarla. Se dibuja solo en Interpretar: no se guarda en el modelo.',
        'Drag the label to place it. It is drawn in Interpret only: not saved in the model.':
            'Arrastra el rótulo para colocarlo. Se dibuja solo en Interpretar: no se guarda en el modelo.',
        'The main window no longer has this model open: the annotations are kept with the model, and cannot be changed from here.':
            'La ventana principal ya no tiene abierto este modelo: las anotaciones se guardan con el modelo y desde aquí no se pueden cambiar.',
        'no valid surface':
            'sin superficie válida',
        # v0.1.624 (spec 012, RF-6) -- printing with a scale and a title block
        'Everything drawn':
            'Todo lo dibujado',
        'What the view shows':
            'Lo que muestra la vista',
        'Round, to fit':
            'Redonda, la que quepa',
        'This one:':
            'Esta:',
        'Title block':
            'Cajetín',
        'Area:':
            'Zona:',
        'Scale:':
            'Escala:',
        'Figure No.:':
            'Figura n.º:',
        'Figure No.':
            'Figura n.º',
        'Refresh':
            'Actualizar',
        'The view shows nothing to print.':
            'La vista no muestra nada que imprimir.',
        'At this scale the area does not fit on the page: only its middle is printed.':
            'A esta escala la zona no cabe en la página: solo se imprime su centro.',
        'Project':
            'Proyecto',
        'Critical result':
            'Resultado crítico',
        'Search':
            'Búsqueda',
        'Notice':
            'Aviso',
        'Scale':
            'Escala',
        'Printed':
            'Impreso',
        'Program':
            'Programa',
        'Results of an earlier version of the model':
            'Resultados de una versión anterior del modelo',
        # v0.1.623 (D529) -- who signs a new project
        'New projects':
            'Proyectos nuevos',
        'Written in the Project Summary of the projects you start from now on; the ones you open keep theirs.':
            'Se escriben en el Resumen del proyecto de los que empieces a partir de ahora; los que abras conservan los suyos.',
        # v0.1.625 (spec 012, RF-7 to RF-9)
        'All the surfaces analysed':
            'Todas las superficies analizadas',
        'The minimum of each grid centre':
            'La mínima de cada centro de la rejilla',
        'The ones the view shows':
            'Las que muestra la vista',
        'Surfaces:':
            'Superficies:',
        'Columns':
            'Columnas',
        'Left end X':
            'X del extremo izquierdo',
        'Right end X':
            'X del extremo derecho',
        'Factor of safety or error code':
            'Factor de seguridad o código de error',
        'Drawn by the user':
            'Dibujada por el usuario',
        'Factor against Lambda...':
            'Factor frente a lambda...',
        'Factor by Method...':
            'Factor por método...',
        'Only one method was computed: there is nothing to compare.':
            'Solo se ha calculado un método: no hay nada que comparar.',
        'Critical result of each method':
            'Resultado crítico de cada método',
        'This surface has no solution to plot against lambda.':
            'Esta superficie no tiene solución que dibujar frente a lambda.',
        'Solving this surface again does not give the factor the run published: there is no curve to trust.':
            'Al resolver otra vez esta superficie no sale el factor que publicó el cálculo: no hay una curva de la que fiarse.',
        '{0} against lambda: {1}':
            '{0} frente a lambda: {1}',
        'Moment equilibrium':
            'Equilibrio de momentos',
        'Force equilibrium':
            'Equilibrio de fuerzas',
        'λ = %.4f, factor = %.4f':
            'λ = %.4f; factor = %.4f',
        'They do not cross: nearest at λ = %.4f, factor = %.4f':
            'No se cortan: lo más cerca, en λ = %.4f; factor = %.4f',
        'Only Spencer and GLE/Morgenstern-Price solve for lambda.':
            'Solo Spencer y GLE/Morgenstern-Price resuelven lambda.',
        # v0.1.625 (spec 012, RF-12 and RF-13)
        'In its own panel':
            'En su panel',
        'Top left corner':
            'Esquina superior izquierda',
        'Top right corner':
            'Esquina superior derecha',
        'Bottom left corner':
            'Esquina inferior izquierda',
        'Bottom right corner':
            'Esquina inferior derecha',
        'Position:':
            'Posición:',
        'With a background':
            'Con fondo',
        'In a corner of the view: covers the drawing behind the legend.':
            'En una esquina de la vista: tapa el dibujo que queda detrás de la leyenda.',
        'Reset View':
            'Restablecer la vista',
        'The view is as it opened.':
            'La vista está como al abrir la ventana.',
    },
}

_LANG = "en"
_LISTENERS: list[Callable[[str], None]] = []


def set_language(code: str) -> None:
    """Switch the active language. Emits a notification to listeners."""
    global _LANG
    if code not in _DICTS:
        raise KeyError(f"Unknown language '{code}'. Available: {list(_DICTS)}")
    _LANG = code
    for cb in list(_LISTENERS):
        try:
            cb(code)
        except Exception:  # noqa: BLE001
            pass


def current_language() -> str:
    return _LANG


def available_languages() -> list[str]:
    return list(_DICTS.keys())


def on_language_changed(cb: Callable[[str], None]) -> None:
    _LISTENERS.append(cb)


def tr(key: str) -> str:
    """Translate ``key`` into the active language (falls back to the key)."""
    return _DICTS.get(_LANG, {}).get(key, key)


def add_translations(lang: str, mapping: dict[str, str]) -> None:
    """Register additional translations at runtime (for plugins)."""
    _DICTS.setdefault(lang, {}).update(mapping)
