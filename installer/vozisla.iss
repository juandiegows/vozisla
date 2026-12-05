; Instalador de VozIsla (Inno Setup 6). Compilar con installer\build.ps1, que pasa /DAppVersion.
; Instalación por usuario (sin administrador). Copia la app y uv; las dependencias (Python 3.12, Whisper,
; CUDA) se descargan al instalar desde uv.lock, con versiones fijadas.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{6F5C2A8E-3B1D-4C8A-9E2F-7A1B5D9C0E42}
AppName=VozIsla
AppVersion={#AppVersion}
AppVerName=VozIsla {#AppVersion}
AppPublisher=Juan Diego Mejía Maestre
AppPublisherURL=https://github.com/juandiegows/vozisla
AppSupportURL=https://github.com/juandiegows/vozisla/issues
AppUpdatesURL=https://github.com/juandiegows/vozisla/releases
DefaultDirName={localappdata}\Programs\VozIsla
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
; Inno 6.7 activa RedirectionGuard y los procesos hijos lo heredan: bloquea el enlace (junction) que uv crea
; para Python y la instalación de dependencias falla (error 448). Protege contra escaladas de privilegios, que
; aquí no aplican: el instalador corre sin administrador, en la carpeta del propio usuario.
RedirectionGuard=no
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
AppMutex=VozIslaRunning
CloseApplications=yes
LicenseFile=..\LICENSE
SetupIconFile=..\src\vozisla\assets\vozisla.ico
UninstallDisplayIcon={app}\vozisla.ico
UninstallDisplayName=VozIsla
OutputDir=..\dist
OutputBaseFilename=VozIsla-Setup-{#AppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\src\vozisla\*"; DestDir: "{app}\src\vozisla"; Excludes: "__pycache__,*.pyc"; Flags: recursesubdirs ignoreversion
Source: "..\pyproject.toml"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\uv.lock"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\src\vozisla\assets\vozisla.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "instalar-dependencias.cmd"; DestDir: "{app}"; Flags: ignoreversion
Source: "build\uv.exe"; DestDir: "{app}\bin"; Flags: ignoreversion
Source: "build\uv-LICENSE-MIT"; DestDir: "{app}\bin"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\VozIsla"; Filename: "{app}\.venv\Scripts\pythonw.exe"; Parameters: "-P -m vozisla"; WorkingDir: "{app}"; IconFilename: "{app}\vozisla.ico"; Comment: "Dictado de voz a texto"
Name: "{autodesktop}\VozIsla"; Filename: "{app}\.venv\Scripts\pythonw.exe"; Parameters: "-P -m vozisla"; WorkingDir: "{app}"; IconFilename: "{app}\vozisla.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\instalar-dependencias.cmd"; WorkingDir: "{app}"; StatusMsg: "Descargando Python y Whisper (≈200 MB; ≈1,5 GB con GPU NVIDIA)…"; Flags: waituntilterminated; Check: not WizardSilent
Filename: "{app}\instalar-dependencias.cmd"; Parameters: "silencioso"; WorkingDir: "{app}"; StatusMsg: "Descargando Python y Whisper (≈200 MB; ≈1,5 GB con GPU NVIDIA)…"; Flags: waituntilterminated runhidden; Check: WizardSilent
Filename: "{app}\.venv\Scripts\pythonw.exe"; Parameters: "-P -m vozisla"; WorkingDir: "{app}"; Description: "{cm:LaunchProgram,VozIsla}"; Flags: nowait postinstall skipifsilent

[Registry]
; La app crea este valor si activas «Iniciar con Windows»: se borra al desinstalar
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "VozIsla"; Flags: uninsdeletevalue dontcreatekey

[UninstallDelete]
Type: filesandordirs; Name: "{app}\.venv"
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\cache"
Type: filesandordirs; Name: "{app}\src"
Type: files; Name: "{app}\instalacion.log"
Type: dirifempty; Name: "{app}"
