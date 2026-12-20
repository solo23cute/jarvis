; Inno Setup script (free, jrsoftware.org). build_windows.bat compiles it into dist\Jarvis-Setup.exe.

[Setup]
AppName=Jarvis
AppVersion=3.6
AppPublisher=solo23cute
DefaultDirName={localappdata}\Programs\Jarvis
DefaultGroupName=Jarvis
PrivilegesRequired=lowest
; The installer lets you pick any folder or drive. Jarvis.exe also runs on its own from any folder.
DisableDirPage=no
OutputDir=..\dist
OutputBaseFilename=Jarvis-Setup
Compression=lzma
SolidCompression=yes
LicenseFile=..\LICENSE

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"

[Files]
Source: "..\dist\Jarvis.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Jarvis"; Filename: "{app}\Jarvis.exe"
Name: "{group}\Uninstall Jarvis"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Jarvis"; Filename: "{app}\Jarvis.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Jarvis.exe"; Description: "Start Jarvis now"; Flags: nowait postinstall skipifsilent
