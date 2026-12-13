# Kawaii Physics Lab 0.4.3

## Capacidades de esta reconstrucción

- Visor OpenGL ligero basado en PySide6, PyQtGraph y PyOpenGL.
- Importación FBX a través de assimp_py 1.2.0, con lectura de mallas, jerarquía de nodos, huesos, influencias de skinning, materiales básicos, UV y clips de animación.
- Ajustes de rotación Euler por hueso que se guardan en el proyecto `.kplab`.
- Reproductor de clips FBX: importación de clips del personaje y de archivos independientes compatibles, selección, reproducción/pausa, bucle, velocidad, scrubbing y avance/retroceso por fotograma.
- Evaluación de traslación, rotación y escala de pistas Assimp en un tiempo/fotograma explícito, con interpolación quaternion y deformación CPU LBS conectada al viewport.
- Los archivos de animación independientes se guardan como rutas del proyecto `.kplab`; deben seguir accesibles desde el equipo donde se abra el proyecto.
- Exportación FBX modificada desde el FBX de origen mediante un puente C++ estático basado en Assimp 6.0.6.
- Verificación de ida y vuelta reabriendo el archivo exportado y comparando cantidades de mallas, vértices, caras, huesos, pesos, animaciones y canales UV.
- Presets, curvas, grupos y simulador de cadenas simplificado heredados de la base v0.3.

## HUB de editor persistente (primer hito integrado)

- El visor 3D permanece en el centro mientras los espacios de trabajo existentes están disponibles en un dock lateral; la Timeline queda separada en la parte inferior.
- Outliner acoplable a la izquierda con búsqueda y filtros de mallas/huesos.
- Inspector acoplable a la derecha con estado de materiales/texturas y controles de transformación del hueso seleccionado.
- Los paneles se pueden mover, desacoplar y cerrar; el layout es una reorganización de los widgets existentes, no una reescritura del importador ni del simulador.
- La Timeline controla clips FBX y actualiza la pose y las mallas con skinning en el viewport persistente. El reproductor evalúa las claves importadas con Assimp; no implementa retargeting entre esqueletos.

## HUB reorganizado y render de malla

- El shader `shaded` de PyQtGraph se usa para la malla; el nombre anterior `default` no corresponde a un shader registrado por PyQtGraph y podía dejar las superficies sin dibujar aunque el esqueleto y el recuento de mallas aparecieran.
- La pestaña antigua de “Personaje 3D” ya no duplica el visor en el espacio de herramientas. El visor queda central, Timeline abajo, Outliner a la izquierda y Details/Herramientas como paneles laterales conmutables.
- El logotipo original se muestra en la barra superior; los comandos del proyecto, animación y físicas están agrupados en menús superiores, con un diálogo “Acerca de”.
- Los meshes sin mapas de textura/material conservan el color de visualización de fallback. El muestreo de texturas en vértices sigue siendo una aproximación y no equivale a un material GPU/PBR.

## Límites conocidos

- La simulación es una previsualización simplificada; no es una réplica exacta del solver de Kawaii Physics.
- No existe aún un catálogo/sincronizador de personajes o tunings de MHUR. Antes de añadir una fuente remota hay que verificar que exista una API pública/documentada y su formato; la app no solicita ni almacena claves de descifrado. Se podrá considerar importar manifests estructurados que el usuario ya tenga exportados.
- La exportación de esta versión modifica las transformaciones de los huesos seleccionados y las pistas de rotación correspondientes. No modifica la topología, no genera assets `.uasset` y no crea un mod instalable de MHUR.
- La comprobación de exportación es estructural y no sustituye una revisión visual en Unreal Engine/Blender con modelos de producción.
- Las texturas/UV se conservan a través de la ruta nativa FBX siempre que Assimp pueda leerlas y exportarlas. La vista previa muestra geometría, UV y color difuso básico, no todos los nodos/materiales FBX.
- Los modelos con nombres de huesos duplicados se detectan al exportar y se rechazan para evitar modificar un nodo ambiguo.
- La simulación física sigue siendo un preview genérico y no se integra aún en la evaluación del reproductor. No hay caché/re-simulación determinista de la simulación sobre la timeline.
- Las texturas incrustadas FBX (*N) siguen sin extraerse con `assimp_py`; las texturas externas se muestran como aproximación por color por vértice, no como material GPU de resolución completa.
- La importación de clips independientes exige que todos los nodos animados existan con nombres coincidentes en la jerarquía del personaje. No se hace retargeting ni se valida compatibilidad semántica del rig.

## Compilación Windows x64

Ejecuta `build_windows.ps1` desde Windows con Python 3.12 x64, CMake, Git y Inno Setup 6 instalados. El script compila el puente nativo, ejecuta las pruebas unitarias y la prueba FBX de ida y vuelta y solo entonces crea el instalador.

## Visor de personaje y materiales (0.4.3)

- El viewport muestra la malla como contenido principal; el esqueleto pasa a ser un overlay opcional.
- Incluye selector de cámara (3/4, frente, lado, atrás y superior), encuadre del
  personaje y ayuda visible para orbitar, desplazar y acercar/alejar.
- Agrupa los controles de materiales, alambre, esqueleto, suelo y ejes en la
  barra del visor, con tooltips para aclarar cada opción.
- Lee rutas de mapas difusos desde materiales FBX y resuelve rutas absolutas y relativas junto al modelo.
- Cuando la textura externa está disponible, toma muestras de color usando UV y las aplica como colores por vértice para previsualización en el viewport. Es una aproximación de visualización, no un shader PBR ni una sustitución de las texturas originales al exportar.
- Si la textura no existe o es incrustada no expuesta por Assimp, el inspector indica el estado y usa el color difuso del material como respaldo.

## Corrección de importación de FBX (0.4.2)

- Pillow (`PIL`) se declara como dependencia de ejecución para decodificar texturas e imágenes de materiales FBX.
- PyInstaller recopila el paquete `PIL` y sus submódulos para evitar `No module named 'PIL'` al importar personajes.
- Se añade una prueba de disponibilidad de Pillow dentro del entorno empaquetado.

## Mejoras integradas en la rama de desarrollo

- Núcleo CPU de Linear Blend Skinning (LBS), conectado al reproductor y al viewport. El estado final combina pose animada, overrides manuales y resultados de la cadena física.
- Exportador de grupos a dos perfiles de Kawaii Physics para Unreal Engine (1.22.0 y 1.11.1), con JSON, guía y script de editor en el perfil compatible.
- La ejecución del script dentro de Unreal Engine no se ha verificado. La salida no genera por sí sola un mod instalable de MHUR.

Ver \`docs/CLAUDE_INTEGRATION.md\` para alcance y siguientes pasos.
