# Integración de las mejoras de Claude

## Incluido en esta fase

- Núcleo CPU de Linear Blend Skinning (LBS) con matrices Assimp, pesos completos y validación de datos.
- Cargador de mallas con pesos y jerarquía mediante assimp_py.
- Exportador de grupos de física hacia dos perfiles del plugin Kawaii Physics (1.22.0 y 1.11.1).
- Generación de JSON auditable, guía de integración y script Python para el editor de Unreal cuando el perfil lo permite.
- Acción de interfaz para exportar a Unreal.
- Reproducción y scrubbing de clips FBX compatibles, con evaluación de pistas y CPU LBS conectados al viewport.
- Importación de clips independientes mediante coincidencia exacta de nombres de nodos y persistencia de sus rutas en proyectos.
- Pruebas automatizadas para LBS, lectura skinneada y exportación.

## Limitaciones explícitas

- El skinning LBS se conecta al viewport durante la evaluación de animación y puede recibir overrides locales derivados del preview físico.
- El preview físico ahora puede recopilar huesos reales descendientes de una root chain, simularlos con pose animada y devolver transformaciones locales finales al skinning.
- El script generado para Unreal no ha sido ejecutado dentro de un editor Unreal real.
- La exportación no instala plugins en un juego empaquetado ni crea por sí sola un mod instalable para My Hero Ultra Rumble.
- El round-trip FBX continúa dependiendo de la prueba nativa de Windows ya existente.

## Criterio de integración

Esta mejora se aplica como overlay sobre la base funcional v0.3/v0.4. Se conservan el workflow de Windows y el instalador. La siguiente fase debe completar integración de físicas por cadena y obtener validación del build/instalador en Windows y del plugin objetivo dentro de Unreal.
