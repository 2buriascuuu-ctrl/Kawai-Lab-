; Kawaii Physics Lab — Inno Setup installer
#define AppName "Kawaii Physics Lab"
#define AppVersion "0.4.3"
#define AppPublisher "Kawaii Physics Lab"
#define AppExeName "KawaiiPhysicsLab.exe"

[Setup]
AppId={{B7B8F47D-47A9-4B3A-9A2A-5B5E3B70C821}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={localappdata}\Programs\Kawaii Physics Lab
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\release
OutputBaseFilename=KawaiiPhysicsLab-Setup-{#AppVersion}-x64
SetupIconFile=..\assets\kawaii_physics_lab.ico
UninstallDisplayIcon={app}\{#AppExeName}
ArchitecturesInstallIn64BitMode=x64
WizardStyle=modern
Compression=lzma2/ultra64
SolidCompression=yes
CloseApplications=yes
RestartApplications=no
Uninstallable=yes
ChangesAssociations=yes
; Los proyectos y preferencias se guardan fuera de {app} y se conservan al desinstalar.

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "Crear un acceso directo en el escritorio"; GroupDescription: "Accesos directos:"; Flags: unchecked
Name: "fileassoc"; Description: "Asociar archivos de proyecto .kplab"; GroupDescription: "Opciones adicionales:"; Flags: checkedonce

[Files]
Source: "..\dist\KawaiiPhysicsLab\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Kawaii Physics Lab"; Filename: "{app}\{#AppExeName}"; WorkingDir: "{app}"
Name: "{autodesktop}\Kawaii Physics Lab"; Filename: "{app}\{#AppExeName}"; WorkingDir: "{app}"; Tasks: desktopicon

[Registry]
Root: HKA; Subkey: "Software\Classes\.kplab"; ValueType: string; ValueName: ""; ValueData: "KawaiiPhysicsLab.Project"; Tasks: fileassoc; Flags: uninsdeletevalue
Root: HKA; Subkey: "Software\Classes\KawaiiPhysicsLab.Project"; ValueType: string; ValueName: ""; ValueData: "Proyecto de Kawaii Physics Lab"; Tasks: fileassoc; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\KawaiiPhysicsLab.Project\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\{#AppExeName},0"; Tasks: fileassoc
Root: HKA; Subkey: "Software\Classes\KawaiiPhysicsLab.Project\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExeName}"" ""%1"""; Tasks: fileassoc

[Run]
Filename: "{app}\{#AppExeName}"; Description: "Abrir Kawaii Physics Lab"; Flags: postinstall nowait skipifsilent
