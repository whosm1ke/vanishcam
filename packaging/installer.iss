; The installer of VanishCam. Run packaging/build.py --installer ISCC.exe, it passes the version.
; Installs for the current user, so no administrator rights are needed.

[Setup]
AppId={{7C0B5D0E-3B5B-4C0E-9E57-6B1F2A4D8C31}
AppName=VanishCam
AppVersion={#Version}
AppPublisher=Michael Chernysh
AppPublisherURL=https://github.com/whosm1ke/vanishcam
AppSupportURL=https://github.com/whosm1ke/vanishcam/issues
VersionInfoVersion={#Version}
DefaultDirName={autopf}\VanishCam
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
; The running app holds this mutex: the installer asks to quit it first.
AppMutex=VanishCam
SetupIconFile=..\build\VanishCam.ico
UninstallDisplayIcon={app}\VanishCam.exe
WizardStyle=modern dynamic
Compression=lzma2/ultra64
SolidCompression=yes
OutputDir=..\dist
OutputBaseFilename=VanishCam-{#Version}-setup

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "uk"; MessagesFile: "compiler:Languages\Ukrainian.isl"

[CustomMessages]
en.DeleteSettings=Delete your settings, gestures, known faces and your own effects too?%n%nChoose No if you are going to install VanishCam again.
uk.DeleteSettings=Видалити також ваші налаштування, жести, знайомі обличчя й власні ефекти?%n%nВиберіть «Ні», якщо збираєтеся встановити VanishCam ще раз.

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked

[InstallDelete]
; Libraries of the previous version must not mix with the new ones.
Type: filesandordirs; Name: "{app}\_internal"
Type: filesandordirs; Name: "{app}\licences"

[Files]
Source: "..\dist\VanishCam\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
; The same id as in the app, so that a pinned icon and the window are one button on the taskbar.
Name: "{autoprograms}\VanishCam"; Filename: "{app}\VanishCam.exe"; AppUserModelID: "VanishCam"
Name: "{autodesktop}\VanishCam"; Filename: "{app}\VanishCam.exe"; AppUserModelID: "VanishCam"; Tasks: desktopicon

[Registry]
; The app itself writes this value when "Start with Windows" is on. Uninstalling takes it away.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "VanishCam"; Flags: uninsdeletevalue dontcreatekey

[Run]
Filename: "{app}\VanishCam.exe"; Description: "{cm:LaunchProgram,VanishCam}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Downloaded models, generated sounds and the log.
Type: filesandordirs; Name: "{localappdata}\VanishCam"

[Code]
procedure CurUninstallStepChanged(Step: TUninstallStep);
begin
  if (Step = usPostUninstall) and DirExists(ExpandConstant('{userappdata}\VanishCam')) and not UninstallSilent then
    if MsgBox(CustomMessage('DeleteSettings'), mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      DelTree(ExpandConstant('{userappdata}\VanishCam'), True, True, True);
end;
