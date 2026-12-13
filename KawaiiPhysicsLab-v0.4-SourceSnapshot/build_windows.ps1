param(
    [string]$Python = "py",
    [string]$InnoCompiler = ""
)
$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

Write-Host "== Kawaii Physics Lab 0.4.3: compilación Windows x64 ==" -ForegroundColor Cyan
if (-not (Test-Path "assets\kawaii_physics_lab.ico")) { throw "Falta el icono de la aplicación." }

if ([string]::IsNullOrWhiteSpace($InnoCompiler) -or -not (Test-Path $InnoCompiler)) {
    $candidates = @()
    $command = Get-Command "ISCC.exe" -ErrorAction SilentlyContinue
    if ($command) { $candidates += $command.Source }
    foreach ($folder in @(
        [Environment]::GetFolderPath("ProgramFiles"),
        [Environment]::GetFolderPath("ProgramFilesX86")
    )) {
        if ($folder) { $candidates += (Join-Path $folder "Inno Setup 6\ISCC.exe") }
    }
    if ($env:ChocolateyInstall) {
        $chocoLib = Join-Path $env:ChocolateyInstall "lib"
        if (Test-Path $chocoLib) {
            $found = Get-ChildItem -Path $chocoLib -Filter "ISCC.exe" -File -Recurse -ErrorAction SilentlyContinue |
                Select-Object -First 1 -ExpandProperty FullName
            if ($found) { $candidates += $found }
        }
    }
    $InnoCompiler = $candidates | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
}
if ([string]::IsNullOrWhiteSpace($InnoCompiler) -or -not (Test-Path $InnoCompiler)) {
    throw "No se encontró ISCC.exe. El runner debe tener Inno Setup 6."
}
Write-Host "Inno Setup: $InnoCompiler" -ForegroundColor DarkCyan

if (-not (Get-Command cmake -ErrorAction SilentlyContinue)) {
    throw "CMake no está disponible en el runner de Windows."
}
$NativeDir = Join-Path $ProjectRoot "native\fbx_bridge"
$NativeBuild = Join-Path $NativeDir "build"
if (-not (Test-Path (Join-Path $NativeDir "CMakeLists.txt"))) {
    throw "No está presente native\fbx_bridge\CMakeLists.txt."
}
cmake -S $NativeDir -B $NativeBuild -DCMAKE_BUILD_TYPE=Release
if ($LASTEXITCODE -ne 0) { throw "CMake no pudo configurar Assimp 6.0.6." }
cmake --build $NativeBuild --config Release --target kpl_assimp_bridge --parallel 2
if ($LASTEXITCODE -ne 0) { throw "No se pudo compilar el puente nativo FBX." }

$Bridge = Get-ChildItem -Path $NativeBuild -Filter "kpl_assimp_bridge.exe" -File -Recurse |
    Select-Object -First 1 -ExpandProperty FullName
if (-not $Bridge) { throw "No se generó kpl_assimp_bridge.exe." }
New-Item -ItemType Directory -Force -Path (Join-Path $ProjectRoot "tools") | Out-Null
Copy-Item $Bridge (Join-Path $ProjectRoot "tools\kpl_assimp_bridge.exe") -Force
$env:KPL_ASSIMP_BRIDGE_PATH = Join-Path $ProjectRoot "tools\kpl_assimp_bridge.exe"
Write-Host "Puente FBX compilado: $env:KPL_ASSIMP_BRIDGE_PATH" -ForegroundColor Green

# Convert the public animated, skinned glTF test asset into a temporary FBX.
# It is used only by CI tests and is not copied into the application package.
if (-not $env:KPL_FBX_SOURCE_GLB -or -not (Test-Path $env:KPL_FBX_SOURCE_GLB)) {
    throw "No se proporcionó el modelo animado de prueba (GLB) para crear la muestra FBX."
}
$TestDir = Join-Path $env:RUNNER_TEMP "kpl-fbx-test"
New-Item -ItemType Directory -Force -Path $TestDir | Out-Null
$TestFbx = Join-Path $TestDir "fox_skeletal_test.fbx"
& $env:KPL_ASSIMP_BRIDGE_PATH "convert" $env:KPL_FBX_SOURCE_GLB $TestFbx
if ($LASTEXITCODE -ne 0) { throw "No se pudo preparar una muestra FBX con malla, huesos, pesos y animaciones." }
if (-not (Test-Path -LiteralPath $TestFbx -PathType Leaf)) { throw "No se generó el FBX real de prueba." }
$env:KPL_FBX_TEST_FILE = $TestFbx
Write-Host "FBX de prueba generado: $TestFbx" -ForegroundColor Green

if (Test-Path ".build-venv") { Remove-Item ".build-venv" -Recurse -Force }
& $Python -3.12 -m venv .build-venv
if ($LASTEXITCODE -ne 0) { throw "No se pudo crear el entorno Python 3.12 x64." }
$Py = Join-Path $ProjectRoot ".build-venv\Scripts\python.exe"
& $Py -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw "Falló la actualización de pip." }
& $Py -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Falló la instalación de dependencias." }

# Render the original SVG motion emblem into the Windows executable/installer icon.
$IconScript = @'
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer
from PIL import Image

root = Path.cwd()
svg = root / "kawaii_lab" / "assets" / "kpl_app_icon.svg"
png = root / "kawaii_lab" / "assets" / "kpl_logo_render.png"
ico = root / "assets" / "kawaii_physics_lab.ico"
renderer = QSvgRenderer(str(svg))
if not renderer.isValid():
    raise SystemExit(f"Invalid SVG brand asset: {svg}")
image = QImage(256, 256, QImage.Format.Format_ARGB32)
image.fill(Qt.GlobalColor.transparent)
painter = QPainter(image)
renderer.render(painter)
painter.end()
if not image.save(str(png), "PNG"):
    raise SystemExit("Could not rasterize the SVG brand asset.")
with Image.open(png) as source:
    source.convert("RGBA").save(str(ico), format="ICO",
        sizes=[(256,256),(128,128),(64,64),(48,48),(32,32),(16,16)])
print(f"Windows icon generated from {svg}: {ico}; runtime PNG: {png}")
'@ | Set-Content -LiteralPath "render_brand_icon.py" -Encoding utf8
& $Py "render_brand_icon.py"
if ($LASTEXITCODE -ne 0) { throw "No se pudo convertir el emblema SVG al icono de Windows." }
if (-not (Test-Path "kawaii_lab\assets\kpl_logo_render.png")) {
    throw "No se generó el PNG del emblema requerido por la aplicación empaquetada."
}

Write-Host "== Pruebas unitarias y de FBX real ==" -ForegroundColor Cyan
if (-not $env:KPL_FBX_TEST_FILE -or -not (Test-Path $env:KPL_FBX_TEST_FILE)) {
    throw "No se proporcionó un archivo FBX real para las pruebas."
}
& $Py -m pytest -q
if ($LASTEXITCODE -ne 0) { throw "Las pruebas fallaron; se cancela la compilación." }

if (Test-Path "build") { Remove-Item "build" -Recurse -Force }
if (Test-Path "dist") { Remove-Item "dist" -Recurse -Force }
if (Test-Path "release") { Remove-Item "release" -Recurse -Force }

$pyInstallerArgs = @(
    "--noconfirm",
    "--clean",
    "--windowed",
    "--onedir",
    "--name", "KawaiiPhysicsLab",
    "--icon", "assets\kawaii_physics_lab.ico",
    "--add-data", "presets;presets",
    "--add-data", "licenses;licenses",
    "--add-data", "kawaii_lab\unreal_export\data;kawaii_lab\unreal_export\data",
    "--add-data", "kawaii_lab\assets;kawaii_lab\assets",
    "--add-data", "assets\kawaii_physics_lab.ico;assets",
    "--add-data", "kawaii_lab\theme.qss;kawaii_lab",
    "--add-binary", "tools\kpl_assimp_bridge.exe;tools",
    "--collect-all", "PySide6",
    "--collect-all", "pyqtgraph",
    "--collect-all", "OpenGL",
    "--collect-all", "trimesh",
    "--collect-all", "PIL",
    "--collect-all", "assimp_py",
    "--hidden-import=PIL.Image",
    "--hidden-import=pyqtgraph.opengl",
    "--hidden-import=PySide6.QtOpenGLWidgets",
    "--hidden-import=assimp_py.assimp_py",
    "kawaii_lab\__main__.py"
)
& $Py -m PyInstaller @pyInstallerArgs
if ($LASTEXITCODE -ne 0) { throw "PyInstaller no pudo empaquetar la aplicación." }

# Construct the packaged main window using the native Windows Qt platform.
# QOpenGLWidget/pyqtgraph OpenGL viewports are not reliably initialized by Qt offscreen.
$env:QT_QPA_PLATFORM = "windows"
$env:QT_OPENGL = "software"
$env:QT_LOGGING_RULES = "qt.qpa.*=false"
$PackagedApp = Join-Path $ProjectRoot "dist\KawaiiPhysicsLab\KawaiiPhysicsLab.exe"
if (-not (Test-Path -LiteralPath $PackagedApp -PathType Leaf)) {
    throw "No se encontró el ejecutable principal empaquetado: $PackagedApp"
}
$SelfTestStage = Join-Path $env:TEMP "KPL-self-test-stage.txt"
Remove-Item -LiteralPath $SelfTestStage -Force -ErrorAction SilentlyContinue
$GuiProcess = Start-Process -FilePath $PackagedApp -ArgumentList "--self-test" -WorkingDirectory $ProjectRoot -PassThru
if (-not $GuiProcess.WaitForExit(60000)) {
    $stage = if (Test-Path -LiteralPath $SelfTestStage) { Get-Content -LiteralPath $SelfTestStage -Raw } else { "sin marcador; el proceso no alcanzó el arranque del auto-test" }
    try { $GuiProcess.Kill() } catch {}
    throw "El auto-test GUI superó 60 segundos. Última etapa registrada: $stage"
}
if ($GuiProcess.ExitCode -ne 0) {
    $stage = if (Test-Path -LiteralPath $SelfTestStage) { Get-Content -LiteralPath $SelfTestStage -Raw } else { "sin marcador" }
    throw "La aplicación empaquetada no pudo construir su interfaz principal (código $($GuiProcess.ExitCode)). Última etapa: $stage"
}
Write-Host "Prueba GUI con plataforma Qt nativa de Windows: ventana, viewport central y paneles acoplables creados." -ForegroundColor Green

New-Item -ItemType Directory -Force -Path "release" | Out-Null
& $InnoCompiler "installer\KawaiiPhysicsLab.iss"
if ($LASTEXITCODE -ne 0) { throw "Inno Setup no pudo crear el instalador." }

$Installer = Get-ChildItem -LiteralPath "release" -Filter "*.exe" -File | Select-Object -First 1
if (-not $Installer) { throw "Inno Setup no generó ningún instalador .exe." }
$stream = [System.IO.File]::OpenRead($Installer.FullName)
try {
    $signature = New-Object byte[] 2
    [void]$stream.Read($signature, 0, 2)
} finally {
    $stream.Dispose()
}
if ($signature[0] -ne 0x4D -or $signature[1] -ne 0x5A) {
    throw "El artefacto generado no contiene una cabecera ejecutable Windows MZ."
}
$hash = (Get-FileHash -LiteralPath $Installer.FullName -Algorithm SHA256).Hash
Write-Host ("Instalador Windows verificado: {0} | {1} bytes | SHA256 {2}" -f $Installer.Name, $Installer.Length, $hash) -ForegroundColor Green

# Install silently into a temporary directory to verify that the installer
# actually deploys the GUI executable and the bundled native FBX bridge.
$SmokeInstall = Join-Path $env:RUNNER_TEMP "KawaiiPhysicsLab-Installer-Smoke"
$InstallLog = Join-Path $env:RUNNER_TEMP "KawaiiPhysicsLab-Inno-Install.log"
if (Test-Path $SmokeInstall) { Remove-Item $SmokeInstall -Recurse -Force }
if (Test-Path $InstallLog) { Remove-Item $InstallLog -Force }

# Start-Process is used here so Windows receives a correctly quoted /DIR
# argument, and so we can capture the setup log even on silent-install errors.
$InstallArguments = @(
    "/VERYSILENT",
    "/SUPPRESSMSGBOXES",
    "/NORESTART",
    "/SP-",
    "/DIR=`"$SmokeInstall`"",
    "/LOG=`"$InstallLog`""
)
Write-Host "Ejecutando instalador: $($Installer.FullName)" -ForegroundColor DarkCyan
Write-Host "Directorio de prueba: $SmokeInstall" -ForegroundColor DarkCyan
$SetupProcess = Start-Process -FilePath $Installer.FullName -ArgumentList $InstallArguments -WorkingDirectory $env:RUNNER_TEMP -PassThru -Wait
Write-Host "Código de salida del instalador: $($SetupProcess.ExitCode)" -ForegroundColor DarkCyan
if ($SetupProcess.ExitCode -ne 0) {
    $setupDetails = if (Test-Path $InstallLog) { (Get-Content -LiteralPath $InstallLog -Tail 100) -join "`n" } else { "Inno Setup no produjo su registro." }
    throw "La instalación silenciosa de verificación terminó con error $($SetupProcess.ExitCode). Registro:`n$setupDetails"
}
if (-not (Test-Path -LiteralPath $SmokeInstall -PathType Container)) {
    $setupDetails = if (Test-Path $InstallLog) { (Get-Content -LiteralPath $InstallLog -Tail 100) -join "`n" } else { "Inno Setup no produjo su registro." }
    throw "Inno Setup devolvió código 0 pero no creó el directorio de destino. Registro:`n$setupDetails"
}

# PyInstaller 6.x may place bundled binaries at different depths depending
# on the bootloader layout. Find the installed files by name instead of
# assuming a fixed tools/ directory.
$InstalledApp = Get-ChildItem -LiteralPath $SmokeInstall -Filter "KawaiiPhysicsLab.exe" -File -Recurse -ErrorAction SilentlyContinue |
    Select-Object -First 1 -ExpandProperty FullName
$InstalledBridge = Get-ChildItem -LiteralPath $SmokeInstall -Filter "kpl_assimp_bridge.exe" -File -Recurse -ErrorAction SilentlyContinue |
    Select-Object -First 1 -ExpandProperty FullName
if (-not $InstalledApp) {
    $listing = (Get-ChildItem -LiteralPath $SmokeInstall -Force -Recurse -ErrorAction SilentlyContinue |
        Select-Object -First 80 -ExpandProperty FullName) -join "`n"
    throw "El instalador no desplegó KawaiiPhysicsLab.exe en $SmokeInstall. Archivos encontrados:`n$listing"
}
if (-not $InstalledBridge) {
    $listing = (Get-ChildItem -LiteralPath $SmokeInstall -Force -Recurse -ErrorAction SilentlyContinue |
        Select-Object -First 120 -ExpandProperty FullName) -join "`n"
    throw "El instalador no desplegó kpl_assimp_bridge.exe en $SmokeInstall. Archivos encontrados:`n$listing"
}
foreach ($path in @($InstalledApp, $InstalledBridge)) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        throw "El instalador no desplegó un archivo requerido: $path"
    }
    $fileStream = [System.IO.File]::OpenRead($path)
    try {
        $sig = New-Object byte[] 2
        [void]$fileStream.Read($sig, 0, 2)
    } finally {
        $fileStream.Dispose()
    }
    if ($sig[0] -ne 0x4D -or $sig[1] -ne 0x5A) {
        throw "El archivo instalado no tiene cabecera ejecutable Windows: $path"
    }
}
Write-Host "Prueba del instalador silencioso: EXE de la aplicación y puente FBX instalados." -ForegroundColor Green

$env:QT_QPA_PLATFORM = "windows"
$env:QT_OPENGL = "software"
$InstalledGuiProcess = Start-Process -FilePath $InstalledApp -ArgumentList "--self-test" -WorkingDirectory $SmokeInstall -PassThru
if (-not $InstalledGuiProcess.WaitForExit(60000)) {
    try { $InstalledGuiProcess.Kill() } catch {}
    throw "El auto-test GUI del ejecutable instalado superó el límite de 60 segundos."
}
if ($InstalledGuiProcess.ExitCode -ne 0) { throw "La aplicación instalada no pudo construir la ventana principal (código $($InstalledGuiProcess.ExitCode))." }
Write-Host "Prueba GUI del ejecutable instalado: correcta." -ForegroundColor Green

# Check that the bundled helper can still read a rigged model and write FBX.
$InstalledFixture = Join-Path $TestDir "installer_smoke.fbx"
& $InstalledBridge "convert" $env:KPL_FBX_SOURCE_GLB $InstalledFixture
if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $InstalledFixture -PathType Leaf)) {
    throw "El puente FBX incluido en el instalador no pudo ejecutarse."
}
Write-Host "Puente FBX instalado y ejecutable verificado." -ForegroundColor Green

$Uninstaller = Join-Path $SmokeInstall "unins000.exe"
$UserProjects = Join-Path $env:LOCALAPPDATA "KawaiiPhysicsLab\Projects"
New-Item -ItemType Directory -Force -Path $UserProjects | Out-Null
$UserDataMarker = Join-Path $UserProjects ".kpl_uninstall_smoke_marker"
Set-Content -LiteralPath $UserDataMarker -Value "preserve-user-data" -Encoding utf8

if (Test-Path -LiteralPath $Uninstaller) {
    & $Uninstaller /VERYSILENT /SUPPRESSMSGBOXES /NORESTART
    if ($LASTEXITCODE -ne 0) { throw "La desinstalación de prueba devolvió error $LASTEXITCODE." }
}
if (-not (Test-Path -LiteralPath $UserDataMarker -PathType Leaf)) {
    throw "La desinstalación eliminó datos del usuario fuera de la carpeta de instalación."
}
Remove-Item -LiteralPath $UserDataMarker -Force
Write-Host "Conservación de datos del usuario tras desinstalar: verificada." -ForegroundColor Green

