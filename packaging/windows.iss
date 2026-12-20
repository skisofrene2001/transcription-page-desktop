; Installateur Windows (Inno Setup 6) — installation pour l'utilisateur courant, sans droits administrateur.
; iscc /DAppVersion=1.0.0 packaging\windows.iss

#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{8F3C2B71-5D4E-4A1B-9C77-7A2E5B1D0F42}
AppName=transcription.page
AppVersion={#AppVersion}
AppPublisher=transcription.page
AppPublisherURL=https://transcription.page
DefaultDirName={localappdata}\Programs\transcription.page
DefaultGroupName=transcription.page
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\release
OutputBaseFilename=transcription-page-{#AppVersion}-windows-x64-setup
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\transcription-page.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
; Application ouverte : sans force, la mise a jour silencieuse (winget) s'arrete avec le code 5.
CloseApplications=force
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

; Mise a jour : sans cela, les bibliotheques retirees depuis l'ancienne version restent sur le disque.
; _internal ne contient que des fichiers du programme (reglages et historique : APPDATA).
[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\transcription-page\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\transcription.page"; Filename: "{app}\transcription-page.exe"
Name: "{autodesktop}\transcription.page"; Filename: "{app}\transcription-page.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\transcription-page.exe"; Description: "{cm:LaunchProgram,transcription.page}"; Flags: nowait postinstall skipifsilent
