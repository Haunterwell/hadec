#ifndef Version
  #error Use installer\build.py
#endif
#define Name "HADEC - Deadlock vod cut"

[Setup]
AppId={{8B0C2C53-5C0B-4E55-9E65-6C0E6B0E9D41}
AppName={#Name}
AppVersion={#Version}
AppVerName={#Name} {#Version}
AppPublisher=Haunterwell
AppPublisherURL=https://github.com/Haunterwell/hadec
VersionInfoVersion={#Version}
; por usuario, sem pedir administrador
PrivilegesRequired=lowest
DefaultDirName={localappdata}\Programs\HADEC
DisableDirPage=no
DisableProgramGroupPage=yes
UninstallDisplayIcon={app}\HADEC.exe
UninstallDisplayName={#Name}
SetupIconFile=..\src\hadec\gui\icons\hadec.ico
LicenseFile=..\LICENSE
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.18362
CloseApplications=yes
RestartApplications=no
Compression=lzma2/max
SolidCompression=yes
OutputDir=..\dist
OutputBaseFilename=HADEC-Setup-{#Version}

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "pt"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[CustomMessages]
en.RemoveSettings=Also remove the HADEC settings and saved analyses?%n%nYour videos and clips are never removed.
pt.RemoveSettings=Remover também as configurações e as análises salvas do HADEC?%n%nSeus vídeos e clipes nunca são apagados.

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\HADEC\*"; DestDir: "{app}"; Excludes: "selftest.exe"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\HADEC"; Filename: "{app}\HADEC.exe"; AppUserModelID: "HADEC.DeadlockVodCut"
Name: "{autodesktop}\HADEC"; Filename: "{app}\HADEC.exe"; Tasks: desktopicon; AppUserModelID: "HADEC.DeadlockVodCut"

[Run]
Filename: "{app}\HADEC.exe"; Description: "{cm:LaunchProgram,HADEC}"; Flags: nowait postinstall skipifsilent

[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Data: String;
begin
  Data := ExpandConstant('{userappdata}\HADEC');
  if (CurUninstallStep = usPostUninstall) and (not UninstallSilent) and DirExists(Data) then
    if MsgBox(CustomMessage('RemoveSettings'), mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
    begin
      { somente o que o HADEC cria }
      DelTree(Data + '\settings.json*', False, True, False);
      DelTree(Data + '\analises\*.json*', False, True, False);
      DeleteFile(Data + '\erros.log');
      DeleteFile(Data + '\hadec.lock');
      RemoveDir(Data + '\analises');
      RemoveDir(Data);
    end;
end;
