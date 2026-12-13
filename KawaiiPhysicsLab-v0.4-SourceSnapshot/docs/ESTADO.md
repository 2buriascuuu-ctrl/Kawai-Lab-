# Estado de Kawaii Physics Lab v0.3.0

## Implementado y probado en lógica

- Esquema de proyecto v2 con migración de proyectos v1.
- Guardado atómico de proyectos `.kplab` y copias de respaldo al sobrescribir archivos.
- Grupos con raíz, huesos de referencia, huesos excluidos, parámetros, curvas y notas.
- Evaluación e interpolación lineal de curvas.
- Solver local de cadena con anclaje, conservación aproximada de longitudes, plano y límites esféricos internos.
- Perfil JSON de transferencia e informe Markdown.
- Pruebas unitarias de proyectos, migraciones, curvas, solver y exportación.

## Interfaz incluida en el código

- Visor 3D de OBJ/GLB/glTF.
- Árbol de nodos de escena.
- Editor de grupos y parámetros.
- Editor gráfico de curvas.
- Biblioteca de ocho presets.
- Previsualización de cadenas.
- Comparación A/B de parámetros entre grupos.
- Exportadores JSON/Markdown.

La interfaz y el paquete Windows todavía requieren ejecución de humo en Windows real: el entorno actual de construcción no tiene instaladas PySide6/PyVistaQt y no puede validar el visor gráfico.

## Pendiente para cubrir el alcance completo solicitado

- Lector FBX nativo con jerarquía, geometría, bind poses y pesos de skinning.
- Selección de huesos real validada contra un esqueleto skinned.
- Deformación de malla y reproducción/retarget de animación para previsualización.
- Solver XPBD más fiel al plugin, con constraints, colisiones y ajuste de substeps.
- Primitivas de colisión editables (spherical, capsule, planar) y comparación A/B.
- Adaptador comprobado contra el código exacto de Kawaii Physics v1.11.1 para UE4.27.
- Pruebas de aceptación con modelos reales de My Hero Ultra Rumble y validación dentro del juego.
- Build, instalación, apertura y desinstalación probadas en Windows 10/11 x64.

## Compatibilidad declarada

El proyecto está orientado a UE4.27 / Kawaii Physics 1.11.1. Las exportaciones son perfiles de apoyo, no assets nativos de Unreal. Los parámetros se basan en la documentación pública del plugin; antes de publicar un adaptador automático debe comprobarse contra la versión exacta del plugin usada por el proyecto.
