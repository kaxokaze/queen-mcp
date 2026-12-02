; Inno Setup 6 installer definition
#define MyAppName "Queen MCP"
#define MyAppVersion "0.1.0"
#define MyAppPublisher "kaxokaze"
#define MyAppExeName "QueenMCP.exe"

[Setup]
AppId={{6D34CB21-5BD6-4A56-9D9D-9F4CFEF0C62B}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\Queen MCP
DefaultGroupName=Queen MCP
OutputDir=Output
OutputBaseFilename=Queen-MCP-Setup-{#MyAppVersion}-x64
ArchitecturesInstallIn64BitMode=x64
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
UninstallDisplayIcon={app}\{#MyAppExeName}

[Files]
Source: "..\dist\QueenMCP\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\Queen MCP"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\Queen MCP"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional icons:"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch Queen MCP"; Flags: postinstall nowait skipifsilent
