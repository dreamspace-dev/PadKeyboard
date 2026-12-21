; Inno Setup script for PadKeyboard
; Compile via: iscc /DAppVersion=<version_from_app_info> installer\PadKeyboard.iss

#ifndef AppVersion
  #error "AppVersion must be passed via /DAppVersion=... (read from app_info.py)"
#endif

[Setup]
AppId={{8D6D8C2B-4E91-4B2C-9E3A-1D7F0C84A910}
AppName=PadKeyboard
AppVersion={#AppVersion}
VersionInfoVersion={#AppVersion}
AppPublisher=dreamspace-dev
AppPublisherURL=https://github.com/dreamspace-dev
AppSupportURL=https://github.com/dreamspace-dev/PadKeyboard/issues
AppUpdatesURL=https://github.com/dreamspace-dev/PadKeyboard
DefaultDirName={autopf}\PadKeyboard
DefaultGroupName=PadKeyboard
AllowNoIcons=yes
PrivilegesRequired=admin
OutputDir=..\installer_output
OutputBaseFilename=PadKeyboard-Setup-{#AppVersion}
SetupIconFile=..\assets\padkeyboard.ico
UninstallDisplayIcon={app}\PadKeyboard.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
LicenseFile=..\LICENSE

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\PadKeyboard\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\vendor\ViGEmBus_1.22.0_x64_x86_arm64.exe"; DestDir: "{tmp}"; Flags: deleteafterinstall; Check: not IsViGEmBusInstalled

[Icons]
Name: "{group}\PadKeyboard"; Filename: "{app}\PadKeyboard.exe"
Name: "{group}\Uninstall PadKeyboard"; Filename: "{uninstallexe}"
Name: "{autodesktop}\PadKeyboard"; Filename: "{app}\PadKeyboard.exe"; Tasks: desktopicon

[Run]
Filename: "{tmp}\ViGEmBus_1.22.0_x64_x86_arm64.exe"; Parameters: "/exenoui /qn /norestart"; StatusMsg: "Installing ViGEmBus virtual gamepad driver..."; Flags: waituntilterminated; Check: not IsViGEmBusInstalled; AfterInstall: CheckViGEmBusResult
Filename: "{app}\PadKeyboard.exe"; Description: "{cm:LaunchProgram,PadKeyboard}"; Flags: nowait postinstall skipifsilent

[Code]
var
  ViGEmNeedsReboot: Boolean;

function IsViGEmBusInstalled(): Boolean;
begin
  Result := RegKeyExists(HKLM, 'SYSTEM\CurrentControlSet\Services\ViGEmBus');
end;

procedure CheckViGEmBusResult();
begin
  ViGEmNeedsReboot := True;
end;

function NeedRestart(): Boolean;
begin
  Result := ViGEmNeedsReboot and not IsViGEmBusInstalled();
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if (CurStep = ssPostInstall) and ViGEmNeedsReboot then
  begin
    if not IsViGEmBusInstalled() then
      MsgBox('ViGEmBus driver installation completed, or requires a Windows restart before virtual gamepad emulation becomes available.', mbInformation, MB_OK);
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  UserDataDir: String;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    UserDataDir := ExpandConstant('{userappdata}\PadKeyboard');
    if DirExists(UserDataDir) then
    begin
      if MsgBox('Do you also want to remove your PadKeyboard settings and custom game profiles in ' + UserDataDir + '?', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      begin
        DelTree(UserDataDir, True, True, True);
      end;
    end;
  end;
end;
