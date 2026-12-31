; LeagueHelper per-user desktop installer (Inno Setup 6.x).
; Build with tools\build_exe.ps1. Application files live under LocalAppData\Programs;
; writable state lives separately under LocalAppData\LeagueHelper.

#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

#define AppName "LeagueHelper"
#define AppPublisher "leaguebuilderguy"
#define AppURL "https://github.com/leaguebuilderguy/LeagueHelper"
#define PayloadDir "..\dist\LeagueHelper"

[Setup]
AppId={{7C2E9A54-3B1D-4E8F-9A6B-2D5C8F1E4A70}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
AppPublisherURL={#AppURL}
AppSupportURL={#AppURL}/issues
AppUpdatesURL={#AppURL}/releases/latest
DefaultDirName={localappdata}\Programs\{#AppName}
DisableProgramGroupPage=yes
DefaultGroupName={#AppName}
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename={#AppName}-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
SetupIconFile=..\build\desktop\LeagueHelper.ico
WizardImageFile=..\build\desktop\LeagueHelper-Wizard.bmp
WizardSmallImageFile=..\build\desktop\LeagueHelper-Wizard-Small.bmp
UninstallDisplayIcon={app}\LeagueHelper.exe
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
MinVersion=10.0
CloseApplications=yes
RestartApplications=no
UninstallDisplayName={#AppName} {#AppVersion}

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"
Name: "startup"; Description: "Start LeagueHelper when I sign in"; GroupDescription: "Additional options:"; Flags: unchecked
Name: "launchnow"; Description: "Launch LeagueHelper now"; GroupDescription: "Additional options:"

[Files]
Source: "{#PayloadDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs; Excludes: "build_intent.txt.bak,coach_latest.txt,coach_latest.json,death_latest.txt,death_latest.json,alert_latest.json,game_epoch.json,dashboard_token.txt,champion.json,items.json,update_state.json,last_run.tmp,*.log,*.err,*.pyc,__pycache__\*,ui\data\*,.update\*"
Source: "..\dist\MicrosoftEdgeWebView2Setup.exe"; DestDir: "{tmp}"; Flags: deleteafterinstall

[Icons]
Name: "{group}\LeagueHelper"; Filename: "{app}\LeagueHelper.exe"; WorkingDir: "{app}"
Name: "{group}\Uninstall LeagueHelper"; Filename: "{uninstallexe}"
Name: "{autodesktop}\LeagueHelper"; Filename: "{app}\LeagueHelper.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "LeagueHelper"; ValueData: """{app}\LeagueHelper.exe"""; Flags: uninsdeletevalue; Tasks: startup

[Run]
Filename: "{tmp}\MicrosoftEdgeWebView2Setup.exe"; Parameters: "/silent /install"; StatusMsg: "Installing Microsoft Edge WebView2 Runtime..."; Flags: waituntilterminated; Check: not IsWebView2Installed
Filename: "{app}\LeagueHelper.exe"; Description: "Launch LeagueHelper"; Flags: postinstall nowait skipifsilent; Tasks: launchnow

[UninstallDelete]
Type: files; Name: "{app}\.update_in_progress"

[Code]
function IsWebView2Installed(): Boolean;
var
  Root: String;
  FindRec: TFindRec;
begin
  Result := False;
  Root := ExpandConstant('{localappdata}\Microsoft\EdgeWebView\Application');
  if DirExists(Root) then
  begin
    if FindFirst(Root + '\*\msedgewebview2.exe', FindRec) then
    begin
      Result := True;
      FindClose(FindRec);
    end;
  end;
  if Result then Exit;
  Root := ExpandConstant('{pf32}\Microsoft\EdgeWebView\Application');
  if DirExists(Root) then
  begin
    if FindFirst(Root + '\*\msedgewebview2.exe', FindRec) then
    begin
      Result := True;
      FindClose(FindRec);
    end;
  end;
end;
