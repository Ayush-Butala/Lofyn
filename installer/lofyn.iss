; Lofyn Windows installer. Compile with Inno Setup 6.5+.
#ifndef AppVersion
  #define AppVersion "0.1.0"
#endif

[Setup]
AppId={{1D657E51-9D7F-4E23-9D34-84FA219E7C42}
AppName=Lofyn
AppVersion={#AppVersion}
AppPublisher=Ayush Butala
AppPublisherURL=https://github.com/Ayush-Butala/Lofyn
AppSupportURL=https://github.com/Ayush-Butala/Lofyn/issues
AppUpdatesURL=https://github.com/Ayush-Butala/Lofyn/releases
DefaultDirName={localappdata}\Programs\Lofyn
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64os
ArchitecturesInstallIn64BitMode=x64os
MinVersion=10.0.19045
SourceDir=..
OutputDir=dist
OutputBaseFilename=LofynSetup
SetupIconFile=frontend\lofyn.ico
UninstallDisplayIcon={app}\frontend\lofyn.ico
UninstallDisplayName=Lofyn
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
DisableWelcomePage=no
InfoBeforeFile=installer\lofyn_install_info.txt
SetupLogging=yes
CloseApplications=no
RestartApplications=no
AllowNoIcons=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"

; Explicit application payload. Never include .venv, local data, models, Git,
; test fixtures, development backups, benchmark output or previous builds.
[Files]
Source: "backend\*.py"; DestDir: "{app}\backend"; Flags: ignoreversion
Source: "frontend\*.html"; DestDir: "{app}\frontend"; Flags: ignoreversion
Source: "frontend\*.css"; DestDir: "{app}\frontend"; Flags: ignoreversion
Source: "frontend\*.js"; DestDir: "{app}\frontend"; Flags: ignoreversion
Source: "frontend\lofyn.ico"; DestDir: "{app}\frontend"; Flags: ignoreversion
Source: "frontend\lofyn.png"; DestDir: "{app}\frontend"; Flags: ignoreversion
Source: "launcher\*.py"; DestDir: "{app}\launcher"; Flags: ignoreversion
Source: "requirements.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "LICENSE"; DestDir: "{app}"; Flags: ignoreversion skipifsourcedoesntexist
Source: "installer\lofyn_setup.ps1"; DestDir: "{app}\installer"; Flags: ignoreversion
Source: "installer\lofyn_setup_progress.ps1"; DestDir: "{app}\installer"; Flags: ignoreversion
Source: "installer\lofyn_check_environment.py"; DestDir: "{app}\installer"; Flags: ignoreversion
Source: "installer\lofyn_desktop_setup.ps1"; DestDir: "{app}\installer"; Flags: ignoreversion
Source: "installer\lofyn_hardware.ps1"; DestDir: "{app}\installer"; Flags: ignoreversion
Source: "installer\model_catalog.json"; DestDir: "{app}\installer"; Flags: ignoreversion
Source: "installer\lofyn_models.ps1"; DestDir: "{app}\installer"; Flags: ignoreversion
Source: "installer\lofyn_model_setup.py"; DestDir: "{app}\installer"; Flags: ignoreversion
Source: "installer\lofyn_release_shortcuts.ps1"; DestDir: "{app}\installer"; Flags: ignoreversion

[Run]
Filename: "{app}\.venv\Scripts\pythonw.exe"; Parameters: """{app}\launcher\lofyn_launcher.py"""; WorkingDir: "{app}"; Description: "Launch Lofyn"; Flags: nowait postinstall skipifsilent; Check: InstallationReady

[UninstallRun]
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoLogo -NoProfile -ExecutionPolicy Bypass -File ""{app}\installer\lofyn_release_shortcuts.ps1"" -Remove"; WorkingDir: "{app}"; Flags: runhidden; RunOnceId: "LofynOwnedShortcuts"; Check: ManagedDirectory

[UninstallDelete]
; User data, ownership marker and shared Ollama models are deliberately retained.
Type: filesandordirs; Name: "{app}\.venv"; Check: ManagedDirectory

[Code]
var
  SetupReady: Boolean;
  FailureText: String;

function ManagedDirectory: Boolean;
begin
  Result := FileExists(ExpandConstant('{app}\.lofyn-managed-install'));
end;

function InstallationReady: Boolean;
begin
  Result := SetupReady;
end;

function DirectoryNotEmpty(const Path: String): Boolean;
var
  Entry: TFindRec;
begin
  Result := False;
  if FindFirst(AddBackslash(Path) + '*', Entry) then begin
    try
      repeat
        if (Entry.Name <> '.') and (Entry.Name <> '..') then begin
          Result := True;
          Break;
        end;
      until not FindNext(Entry);
    finally
      FindClose(Entry);
    end;
  end;
end;

function PortIsFree: Boolean;
var
  Code: Integer;
  Cmd: String;
begin
  { Never force-close another program. The local port is checked before
    updating or removing application files. }
  Cmd := '-NoLogo -NoProfile -NonInteractive -Command "' +
    '$c = New-Object System.Net.Sockets.TcpClient; ' +
    'try { $a = $c.BeginConnect(''127.0.0.1'',8000,$null,$null); ' +
    'if ($a.AsyncWaitHandle.WaitOne(700)) { $c.EndConnect($a); exit 20 }; exit 0 } ' +
    'catch [System.Net.Sockets.SocketException] { exit 0 } ' +
    'catch { exit 21 } finally { $c.Dispose() }"';
  Result := False;
  if Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),
          Cmd, '', SW_HIDE, ewWaitUntilTerminated, Code) then
    Result := Code = 0;
end;

function InitializeSetup: Boolean;
begin
  { The model chooser is intentionally interactive; never present a hidden
    chooser to an unattended setup. }
  Result := not WizardSilent;
  if not Result then
    Log('Silent setup is not supported by this interactive model installer.');
end;

procedure InitializeWizard;
begin
  SetupReady := False;
  FailureText := '';
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Target: String;
begin
  Result := '';
  Target := ExpandConstant('{app}');
  if DirExists(Target) and DirectoryNotEmpty(Target) and not ManagedDirectory then begin
    Result := 'Choose an empty folder or an existing installer-managed Lofyn folder. ' +
      'Setup will not overwrite an unrelated folder or your development checkout.';
    Exit;
  end;
  if not PortIsFree then
    Result := 'Close Lofyn and any other local service using port 8000, then retry. ' +
      'Setup will not stop those programs automatically.';
end;

function RunSetupProgress(const Extra: String): Boolean;
var
  Code: Integer;
  Params: String;
begin
  Result := False;
  Params := '-NoLogo -NoProfile -STA -ExecutionPolicy Bypass -File ' +
    AddQuotes(ExpandConstant('{app}\installer\lofyn_setup_progress.ps1')) + ' ' + Extra;
  { Keep an independent setup progress window responsive while the
    Inno wizard waits. The worker checks each child's exit code. }
  WizardForm.Hide;
  try
    try
      if ExecAndLogOutput(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),
        Params, ExpandConstant('{app}'), SW_SHOWNORMAL, ewWaitUntilTerminated, Code,
        nil) then begin
        if Code = 0 then
          Result := True
        else if Code = 2 then
          FailureText := 'Lofyn setup was cancelled. Completed work is retained.'
        else
          FailureText := 'A setup stage failed (exit ' + IntToStr(Code) + '). Check the logs in ' +
            ExpandConstant('{app}\data\setup_logs');
      end else
        FailureText := 'The progress window could not be started. Windows error ' + IntToStr(Code) + '.';
    except
      FailureText := 'Setup failed: ' + GetExceptionMessage;
    end;
  finally
    WizardForm.Show;
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  ShortcutArgs: String;
begin
  if CurStep = ssInstall then begin
    if not ForceDirectories(ExpandConstant('{app}')) then
      RaiseException('Could not create the Lofyn installation folder.');
    { Keep this marker even if setup is interrupted or app data is retained
      on uninstall, so a later installer may safely repair/reinstall. }
    if not SaveStringToFile(ExpandConstant('{app}\.lofyn-managed-install'),
       'Lofyn managed installation v1', False) then
      RaiseException('Could not mark the Lofyn installation folder.');
  end;
  if CurStep = ssPostInstall then begin
    ShortcutArgs := '';
    if WizardIsTaskSelected('desktopicon') then
      ShortcutArgs := '-Desktop';
    SetupReady := RunSetupProgress(ShortcutArgs);
    if not SetupReady then
      MsgBox('Lofyn is not ready yet.' + #13#10 + #13#10 +
        FailureText + #13#10 + #13#10 +
        'You can run this installer again to reuse the completed setup work.' + #13#10 + 'Setup log: ' + ExpandConstant('{log}'), mbError, MB_OK);
  end;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if (CurPageID = wpFinished) and not SetupReady then begin
    WizardForm.FinishedHeadingLabel.Caption := 'Lofyn setup is incomplete';
    WizardForm.FinishedLabel.Caption :=
      'The application files were copied, but a required setup step did not complete.' + #13#10 + #13#10 + FailureText + #13#10 + #13#10 +
      'Run the installer again to retry. Your completed downloads and existing data are retained.';
  end;
end;

function GetCustomSetupExitCode: Integer;
begin
  Result := 0;
  if not SetupReady then
    Result := 10;
end;

function InitializeUninstall: Boolean;
begin
  Result := PortIsFree;
  if not Result then
    MsgBox('Close Lofyn and wait for its local backend to stop before uninstalling.', mbError, MB_OK);
end;
