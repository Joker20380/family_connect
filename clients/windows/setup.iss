#ifndef BuildLabel
#define BuildLabel "pilot-unsigned"
#endif
#ifndef AppVersion
#error AppVersion must be supplied by build.ps1 from FamilyConnect.csproj
#endif
[Setup]
AppId={{68D949A5-515C-4328-901F-C870A270FD01}
AppName=Tact VPN
AppVersion={#AppVersion}
AppPublisher=Tact VPN
DefaultDirName={autopf}\Tact VPN
DefaultGroupName=Tact VPN
ArchitecturesAllowed=x64os
ArchitecturesInstallIn64BitMode=x64os
PrivilegesRequired=admin
MinVersion=10.0.17763
SetupLogging=yes
OutputDir=dist
OutputBaseFilename=FamilyConnect-Setup-{#AppVersion}-{#BuildLabel}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
SetupIconFile=app.ico
UninstallDisplayIcon={app}\family-connect-door.ico
CloseApplications=yes
ChangesAssociations=yes
#ifdef SignedRelease
SignTool=familyconnect
SignedUninstaller=yes
#endif
[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"
[Files]
Source: "prepare-install.ps1"; Flags: dontcopy
Source: "app.ico"; DestDir: "{app}"; DestName: "family-connect-door.ico"; Flags: ignoreversion
Source: "build\publish\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[InstallDelete]
; Shortcuts of the versions named Family Connect and family_connect.
Type: files; Name: "{autoprograms}\Family Connect.lnk"
Type: files; Name: "{autodesktop}\Family Connect.lnk"
Type: files; Name: "{autoprograms}\family_connect.lnk"
Type: files; Name: "{autodesktop}\family_connect.lnk"
[Registry]
Root: HKLM; Subkey: "Software\Classes\familyconnect"; ValueType: string; ValueData: "URL:Tact VPN invitation"; Flags: uninsdeletekey
Root: HKLM; Subkey: "Software\Classes\familyconnect"; ValueType: string; ValueName: "URL Protocol"; ValueData: ""
Root: HKLM; Subkey: "Software\Classes\familyconnect\shell\open\command"; ValueType: string; ValueData: """{app}\FamilyConnect.exe"" ""%1"""
[Icons]
Name: "{autoprograms}\Tact VPN"; Filename: "{app}\FamilyConnect.exe"; IconFilename: "{app}\family-connect-door.ico"
Name: "{autodesktop}\Tact VPN"; Filename: "{app}\FamilyConnect.exe"; IconFilename: "{app}\family-connect-door.ico"; Tasks: desktopicon
[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked
[UninstallRun]
Filename: "{app}\FamilyConnect.exe"; Parameters: "/remove-service"; Flags: runhidden waituntilterminated; RunOnceId: "RemoveFamilyConnectService"
[Code]
function FailureDetail(const ReportPath: String; ExitCode: Integer): String;
var Detail: AnsiString;
begin
  Result := ' Code: ' + IntToStr(ExitCode) + '.';
  if LoadStringFromFile(ReportPath, Detail) then
    Result := Result + ' ' + String(Detail);
  Log(Result);
end;
function PrepareToInstall(var NeedsRestart: Boolean): String;
var ExitCode: Integer; ReportPath, Params: String;
begin
  Result := '';
  ExtractTemporaryFile('prepare-install.ps1');
  ReportPath := ExpandConstant('{tmp}\prepare-result.txt');
  Params := '-NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "' +
    ExpandConstant('{tmp}\prepare-install.ps1') + '" -ReportPath "' + ReportPath + '"';
  if not Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),
      Params, '', SW_HIDE, ewWaitUntilTerminated, ExitCode) then
    Result := 'Cannot start service preparation. / Не удалось запустить подготовку служб.' + FailureDetail(ReportPath, ExitCode)
  else if ExitCode <> 0 then
    Result := 'Cannot prepare Tact VPN services. / Не удалось подготовить службы Tact VPN.' + FailureDetail(ReportPath, ExitCode);
end;
procedure CurStepChanged(CurStep: TSetupStep);
var ExitCode: Integer; ReportPath: String;
begin
  if CurStep = ssPostInstall then
  begin
    ReportPath := ExpandConstant('{tmp}\service-result.txt');
    if not Exec(ExpandConstant('{app}\FamilyConnect.exe'), '/install-service "' + ReportPath + '"',
        '', SW_HIDE, ewWaitUntilTerminated, ExitCode) then
      RaiseException('Cannot start Tact VPN. / Не удалось запустить Tact VPN.' + FailureDetail(ReportPath, ExitCode))
    else if ExitCode <> 0 then
      RaiseException('Cannot install Tact VPN service. / Не удалось установить службу Tact VPN.' + FailureDetail(ReportPath, ExitCode));
  end;
end;
