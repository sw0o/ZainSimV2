; Inno Setup script for the Windows installer. Called by desktop/build-windows.ps1
; after PyInstaller has produced dist\ZainSim. Installs per user (no admin rights).
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{6F1C2B9E-5A3D-4C1E-9B7A-2E8D4F0A1C55}
AppName=ZainSim
AppVersion={#AppVersion}
AppPublisher=ZainSim
DefaultDirName={localappdata}\Programs\ZainSim
DefaultGroupName=ZainSim
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=ZainSim-Setup-{#AppVersion}
SetupIconFile=assets\icon.ico
UninstallDisplayIcon={app}\ZainSim.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\ZainSim\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\ZainSim"; Filename: "{app}\ZainSim.exe"
Name: "{autodesktop}\ZainSim"; Filename: "{app}\ZainSim.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\ZainSim.exe"; Description: "{cm:LaunchProgram,ZainSim}"; Flags: nowait postinstall skipifsilent
