#ifndef BundleDir
  #define BundleDir "..\dist\Lumen"
#endif
#ifndef LumenVersion
  #define LumenVersion "1.0.0"
#endif
#ifndef SetupOutput
  #define SetupOutput "..\release"
#endif

[Setup]
AppId=LumenPlayer
AppName=Lumen
AppVerName=Lumen
UninstallDisplayName=Lumen
AppVersion={#LumenVersion}
AppPublisher=Lumen
DefaultDirName={%LOCALAPPDATA}\Programs\Lumen
DefaultGroupName=Lumen
DisableDirPage=no
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern
SetupIconFile=..\assets\lumen.ico
OutputDir={#SetupOutput}
OutputBaseFilename=Lumen-Setup
Compression=lzma2/fast
SolidCompression=yes
UninstallDisplayIcon={app}\assets\lumen.ico
ChangesAssociations=yes
CloseApplications=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"

[InstallDelete]
Type: files; Name: "{app}\_internal\icuuc.dll"
Type: files; Name: "{app}\_internal\icudt78.dll"

[Files]
Source: "..\assets\lumen.ico"; DestDir: "{app}\assets"; Flags: ignoreversion
Source: "{#BundleDir}\Lumen.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#BundleDir}\_internal\*"; DestDir: "{app}\_internal"; Flags: ignoreversion recursesubdirs
Source: "{#BundleDir}\tools\*"; DestDir: "{app}\tools"; Flags: ignoreversion recursesubdirs
Source: "{#BundleDir}\cuda\*"; DestDir: "{app}\cuda"; Flags: ignoreversion recursesubdirs skipifsourcedoesntexist

[INI]
Filename: "{app}\installed.ini"; Section: "Lumen"; Key: "Installed"; String: "1"
; secilen kurulum dili uygulamaya aktarilir (sessiz guncellemede kullanicinin secimi ezilmez)
Filename: "{app}\installed.ini"; Section: "Lumen"; Key: "Language"; String: "{language}"; Check: not WizardSilent
Filename: "{app}\installed.ini"; Section: "Lumen"; Key: "LanguageStamp"; String: "{code:LanguageStamp}"; Check: not WizardSilent

[Code]
function LanguageStamp(Param: String): String;
begin
  Result := GetDateTimeString('yyyymmddhhnnss', #0, #0);
end;

[UninstallDelete]
Type: files; Name: "{app}\installed.ini"

[Icons]
Name: "{group}\Lumen"; Filename: "{app}\Lumen.exe"; IconFilename: "{app}\assets\lumen.ico"
Name: "{autodesktop}\Lumen"; Filename: "{app}\Lumen.exe"; IconFilename: "{app}\assets\lumen.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\Lumen.exe"; Description: "{cm:LaunchProgram,Lumen}"; Flags: nowait postinstall skipifsilent
