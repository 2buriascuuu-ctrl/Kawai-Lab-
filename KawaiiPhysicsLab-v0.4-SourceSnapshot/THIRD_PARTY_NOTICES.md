# Avisos de componentes de terceros — Kawaii Physics Lab 0.4

La aplicación integra componentes de terceros. Las versiones que finalmente
queden empaquetadas deben corresponder con sus avisos y licencias:

- **Assimp 6.0.6** (puente nativo FBX): BSD 3-Clause. Licencia en `Assimp_LICENSE.txt`.
- **assimp_py 1.2.0** (importación FBX desde Python): MIT. Licencia en `assimp_py_LICENSE.txt`.
- **PyQtGraph** (visor OpenGL): MIT. Licencia en `pyqtgraph_LICENSE.txt`.
- **PyOpenGL** (bindings OpenGL): distribución BSD-style; se instala como dependencia de ejecución.
- **PySide6 / Qt**: LGPLv3/GPLv3 o licencia comercial según componentes y forma de distribución. Se distribuyen bibliotecas dinámicas; las obligaciones de LGPL, avisos Qt y posibilidad de reemplazo deben revisarse antes de distribuir comercialmente.
- **NumPy**: BSD-3-Clause.
- **Trimesh**: MIT.
- **Pillow**: HPND License; used for image/texture decoding during FBX import. Its license and notices are provided by the Pillow package collected by PyInstaller.
- **PyInstaller**: GPLv2-or-later con excepción de empaquetado de aplicaciones; revisar la licencia incluida en la versión distribuida.
- **Inno Setup**: licencia propia; revisar las condiciones de la versión del compilador utilizada.

El código de Assimp y el binding Python están sujetos a licencias distintas; ambos avisos se incluyen por separado. El archivo FBX usado durante CI es una muestra de prueba descargada temporalmente y no se empaqueta en el instalador.

Kawaii Physics Lab no redistribuye el plugin Kawaii Physics de Unreal Engine ni afirma generar assets nativos del juego.

## Kawaii Physics (pafuhana1213)

- Repositorio: https://github.com/pafuhana1213/KawaiiPhysics
- Licencia MIT; aviso incluido en \`licenses/KawaiiPhysics_LICENSE.txt\`.
- Esta aplicación incluye listas de nombres de propiedades/enums extraídas de cabeceras públicas de Kawaii Physics 1.22.0 y 1.11.1 para validar y generar configuraciones.
- No redistribuye el plugin ni su código fuente.
