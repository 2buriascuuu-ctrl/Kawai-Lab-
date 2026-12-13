# Obtener el instalador EXE de Windows

Este proyecto incluye una compilación automática para Windows x64. Cuando se sube el proyecto a la rama `main` o `master`, GitHub Actions ejecuta las pruebas, empaqueta la aplicación y crea el instalador con Inno Setup.

## Preparación del repositorio

1. Crea un repositorio vacío y privado llamado `KawaiiPhysicsLab` en <https://github.com/new?name=KawaiiPhysicsLab&visibility=private>.
2. No marques las opciones para crear README, `.gitignore` ni licencia; el repositorio debe quedar vacío.
3. Cuando esté creado, comparte aquí el enlace del repositorio. El proyecto se podrá cargar directamente usando la conexión de GitHub.

## Obtener el instalador

1. La primera subida del código a `main` o `master` inicia automáticamente el flujo **Construir instalador Windows**.
2. Abre la pestaña **Actions** del repositorio y selecciona la ejecución más reciente.
3. Comprueba que termina con una marca verde.
4. En **Artifacts**, descarga `KawaiiPhysicsLab-Windows-Installer` y descomprímelo.
5. Ejecuta `KawaiiPhysicsLab-Setup-0.3.0-x64.exe` para instalar la aplicación.

## Qué instala

- `KawaiiPhysicsLab.exe` y las bibliotecas que necesita.
- Acceso directo en el menú Inicio.
- Acceso directo en el escritorio como opción.
- Asociación opcional de proyectos `.kplab`.
- Los proyectos del usuario se guardan fuera de la carpeta de instalación y se conservan al desinstalar.

## Alcance de esta versión

La aplicación de esta versión importa OBJ, GLB y glTF. La lectura FBX nativa, la extracción completa de pesos y esqueleto, la simulación física exacta de Kawaii Physics y la exportación de assets nativos de Unreal todavía no están terminadas. El instalador debe probarse en Windows 10/11 x64 antes de considerarlo una publicación final.
