#ifndef BundleDir
  #define BundleDir "..\dist\Lumen"
#endif
#ifndef LumenVersion
  #define LumenVersion GetVersionNumbersString(BundleDir + "\Lumen.exe")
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
VersionInfoVersion={#LumenVersion}
VersionInfoProductVersion={#LumenVersion}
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
#ifdef SignRelease
SignTool=LumenSign
SignedUninstaller=yes
#endif

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"

[CustomMessages]
english.MediaFile=Lumen media file
turkish.MediaFile=Lumen medya dosyası
english.Player=Lumen media player
turkish.Player=Lumen medya oynatıcı
english.ChooseDefaults=Open Windows settings to choose which files open with Lumen
turkish.ChooseDefaults=Lumen ile açılacak dosya türlerini seçmek için Windows ayarlarını aç

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"

[InstallDelete]
Type: files; Name: "{app}\_internal\icuuc.dll"
Type: files; Name: "{app}\_internal\icudt78.dll"

[Files]
Source: "..\assets\lumen.ico"; DestDir: "{app}\assets"; Flags: ignoreversion
#ifdef SignRelease
Source: "{#BundleDir}\Lumen.exe"; DestDir: "{app}"; Flags: ignoreversion sign
#else
Source: "{#BundleDir}\Lumen.exe"; DestDir: "{app}"; Flags: ignoreversion
#endif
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

function DefaultAppsPage(Param: String): String;
var
  Windows: TWindowsVersion;
begin
  GetWindowsVersionEx(Windows);
  Result := 'ms-settings:defaultapps';
  if Windows.Build >= 22000 then
    Result := Result + '?registeredAppUser=Lumen';
end;

[UninstallDelete]
Type: files; Name: "{app}\installed.ini"

[Icons]
Name: "{group}\Lumen"; Filename: "{app}\Lumen.exe"; IconFilename: "{app}\assets\lumen.ico"
Name: "{autodesktop}\Lumen"; Filename: "{app}\Lumen.exe"; IconFilename: "{app}\assets\lumen.ico"; Tasks: desktopicon

; "Birlikte aç" ve Ayarlar > Varsayılan uygulamalar kaydı. Kullanıcının mevcut varsayılanları değiştirilmez.
; Uzantılar app\media.py ile aynı tutulmalı.
[Registry]
Root: HKA; Subkey: "Software\Classes\Lumen.Media"; ValueType: string; ValueData: "{cm:MediaFile}"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\Lumen.Media\DefaultIcon"; ValueType: string; ValueData: "{app}\assets\lumen.ico"
Root: HKA; Subkey: "Software\Classes\Lumen.Media\shell\open\command"; ValueType: string; ValueData: """{app}\Lumen.exe"" ""%1"""
Root: HKA; Subkey: "Software\Classes\Applications\Lumen.exe"; ValueType: string; ValueName: "FriendlyAppName"; ValueData: "Lumen"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\Applications\Lumen.exe\DefaultIcon"; ValueType: string; ValueData: "{app}\assets\lumen.ico"
Root: HKA; Subkey: "Software\Classes\Applications\Lumen.exe\shell\open\command"; ValueType: string; ValueData: """{app}\Lumen.exe"" ""%1"""
Root: HKA; Subkey: "Software\Lumen\Capabilities"; ValueType: string; ValueName: "ApplicationName"; ValueData: "Lumen"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Lumen\Capabilities"; ValueType: string; ValueName: "ApplicationDescription"; ValueData: "{cm:Player}"
Root: HKA; Subkey: "Software\Lumen\Capabilities"; ValueType: string; ValueName: "ApplicationIcon"; ValueData: "{app}\Lumen.exe,0"
Root: HKA; Subkey: "Software\RegisteredApplications"; ValueType: string; ValueName: "Lumen"; ValueData: "Software\Lumen\Capabilities"; Flags: uninsdeletevalue

#define Ext
#sub Assoc
Root: HKA; Subkey: "Software\Classes\.{#Ext}\OpenWithProgids"; ValueType: string; ValueName: "Lumen.Media"; ValueData: ""; Flags: uninsdeletevalue
Root: HKA; Subkey: "Software\Classes\Applications\Lumen.exe\SupportedTypes"; ValueType: string; ValueName: ".{#Ext}"; ValueData: ""
Root: HKA; Subkey: "Software\Lumen\Capabilities\FileAssociations"; ValueType: string; ValueName: ".{#Ext}"; ValueData: "Lumen.Media"
#endsub
; video
#expr Ext = "mp4", Assoc
#expr Ext = "mkv", Assoc
#expr Ext = "webm", Assoc
#expr Ext = "avi", Assoc
#expr Ext = "mov", Assoc
#expr Ext = "m4v", Assoc
#expr Ext = "ts", Assoc
#expr Ext = "flv", Assoc
#expr Ext = "wmv", Assoc
#expr Ext = "mpg", Assoc
#expr Ext = "mpeg", Assoc
#expr Ext = "3gp", Assoc
#expr Ext = "ogv", Assoc
; ses
#expr Ext = "mp3", Assoc
#expr Ext = "flac", Assoc
#expr Ext = "ogg", Assoc
#expr Ext = "opus", Assoc
#expr Ext = "wav", Assoc
#expr Ext = "m4a", Assoc
#expr Ext = "aac", Assoc
#expr Ext = "wma", Assoc
; görsel
#expr Ext = "jpg", Assoc
#expr Ext = "jpeg", Assoc
#expr Ext = "png", Assoc
#expr Ext = "webp", Assoc
#expr Ext = "bmp", Assoc
#expr Ext = "gif", Assoc

[Run]
Filename: "{app}\Lumen.exe"; Description: "{cm:LaunchProgram,Lumen}"; Flags: nowait postinstall skipifsilent
Filename: "{code:DefaultAppsPage}"; Description: "{cm:ChooseDefaults}"; Flags: shellexec nowait postinstall unchecked skipifsilent
