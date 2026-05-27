#define MyAppName "线缆点位测试表转换软件"
#define MyAppNameEn "dianlan"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "卫星数字化技术重点实验室"
#define MyAppURL ""
#define MyAppExeName "dianlan.exe"
#define MySourceDir "dist\dianlan"

[Setup]
AppId={{B4E3C8D1-7A2F-4D15-9E8B-3C6A0F7D5E2A}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppNameEn}
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
OutputDir=dist
OutputBaseFilename=线缆点位测试表转换软件_Setup_v{#MyAppVersion}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayName={#MyAppName}
SetupIconFile=frontend\src\assets\gesilogo.ico
LicenseFile=README.md
DisableWelcomePage=no
WizardSizePercent=120

[Languages]
Name: "chinesesimplified"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加快捷方式:"
Name: "desktopicon\common"; Description: "为所有用户创建"; GroupDescription: "附加快捷方式:"; Flags: exclusive unchecked
Name: "desktopicon\user"; Description: "仅为当前用户创建"; GroupDescription: "附加快捷方式:"; Flags: exclusive

[Files]
Source: "{#MySourceDir}\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#MySourceDir}\_internal\*"; DestDir: "{app}\_internal"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\卸载 {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "立即启动 {#MyAppName}"; Flags: nowait postinstall skipifsilent

[Code]
function IsWebView2Available: Boolean;
var
  key: String;
begin
  Result := False;
  if RegKeyExists(HKEY_LOCAL_MACHINE, 'SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}') then
    Result := True
  else if RegKeyExists(HKEY_LOCAL_MACHINE, 'SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}') then
    Result := True
  else if RegKeyExists(HKEY_CURRENT_USER, 'SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}') then
    Result := True;
end;

function InitializeSetup: Boolean;
begin
  Result := True;
end;

procedure InitializeWizard;
begin
  if not IsWebView2Available then
  begin
    MsgBox('检测到您的系统可能未安装 Microsoft Edge WebView2 运行时。' + #13#10#13#10 +
           '本软件需要 WebView2 才能正常启动。如果启动后窗口显示空白，' + #13#10 +
           '请从 Microsoft 官网下载安装 WebView2 运行环境。' + #13#10#13#10 +
           '下载地址：https://go.microsoft.com/fwlink/p/?LinkId=2124703', mbInformation, MB_OK);
  end;
end;
