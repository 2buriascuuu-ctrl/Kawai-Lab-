# Compilar instalador Windows

## Requisitos de la máquina de compilación
- Windows 10/11 x64.
- Python 3.12 x64.
- Inno Setup 6.
- Conexión a internet para descargar dependencias.

## Pasos
1. Extraer el proyecto.
2. Abrir PowerShell dentro de la carpeta del proyecto.
3. Ejecutar `Set-ExecutionPolicy -Scope Process Bypass`.
4. Ejecutar `./build_windows.ps1`.
5. El instalador aparecerá en `release/KawaiiPhysicsLab-Setup-0.3.0-x64.exe` si todas las etapas terminan correctamente.

El script crea un entorno virtual, instala dependencias, ejecuta `pytest`, empaqueta la aplicación con PyInstaller e invoca Inno Setup. En el equipo de usuario final no se requieren estas herramientas.
