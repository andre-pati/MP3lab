[Setup]
AppName=MP3Lab Audio Converter
AppVersion=1.0.0
DefaultDirName={commonpf}\MP3Lab
DefaultGroupName=MP3Lab
OutputBaseFilename=MP3Lab_Setup
OutputDir=output
Compression=lzma
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64compatible
SetupIconFile=app\assets\favicon.ico
UninstallDisplayIcon={app}\MP3Lab.exe
DisableProgramGroupPage=yes

[Files]
Source: "dist\MP3Lab\*"; DestDir: "{app}"; Flags: recursesubdirs

[Icons]
Name: "{commondesktop}\MP3Lab"; Filename: "{app}\MP3Lab.exe"
Name: "{group}\MP3Lab"; Filename: "{app}\MP3Lab.exe"

[Run]
Filename: "{app}\MP3Lab.exe"; Description: "Executar MP3Lab agora"; Flags: nowait postinstall skipifsilent
