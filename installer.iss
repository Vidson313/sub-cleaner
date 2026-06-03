; =============================================================================
; SubCleaner — Inno Setup Installer Script
; =============================================================================
; Creates a professional Windows installer with:
;   - Application executable + bundled resources
;   - Start Menu & Desktop shortcuts
;   - Proper uninstaller with cleanup
;   - License agreement page
; =============================================================================

#define MyAppName        "SubCleaner"
#define MyAppVersion     "1.0"
#define MyAppPublisher   "vidson313"
#define MyAppURL         "https://github.com/vidson313/sub-cleaner"
#define MyAppExeName     "SubCleaner.exe"
#define MyAppDescription "Smart V2Ray Subscription Refiner"

[Setup]
; ── App Identity ──────────────────────────────────────────────────────────
AppName                = {#MyAppName}
AppVersion             = {#MyAppVersion}
AppVerName             = {#MyAppName} {#MyAppVersion}
AppPublisher           = {#MyAppPublisher}
AppPublisherURL        = {#MyAppURL}
AppSupportURL          = {#MyAppURL}
AppUpdatesURL          = {#MyAppURL}

; ── Output Settings ──────────────────────────────────────────────────────
DefaultDirName         = {autopf}\{#MyAppName}
DefaultGroupName       = {#MyAppName}
OutputDir              = installer_output
OutputBaseFilename     = SubCleaner_Setup_{#MyAppVersion}
SetupIconFile          = 
Compression            = lzma2/ultra64
SolidCompression       = yes
LZMAUseSeparateProcess = yes

; ── Privileges & Architecture ─────────────────────────────────────────────
PrivilegesRequired     = lowest
PrivilegesRequiredOverridesAllowed = dialog commandline
MinVersion             = 10.0
ArchitecturesAllowed   = x64compatible
ArchitecturesInstallIn64BitMode = x64compatible

; ── Wizard Settings ──────────────────────────────────────────────────────
WizardStyle            = modern

; ── Uninstall Settings ────────────────────────────────────────────────────
UninstallDisplayName   = {#MyAppName} {#MyAppVersion}
UninstallDisplayIcon   = {app}\{#MyAppExeName}

; ── License ───────────────────────────────────────────────────────────────
LicenseFile            = LICENSE

; ── Misc ──────────────────────────────────────────────────────────────────
AllowNoIcons           = yes
DisableProgramGroupPage = auto
CloseApplications      = yes
RestartApplications    = no

[Languages]
Name: "english";  MessagesFile: "compiler:Default.isl"
; Persian (Farsi) is not bundled with Inno Setup 6 — only English is available.
; If you have a custom Farsi.isl, place it in the Inno Setup Languages folder
; and uncomment the line below:
; Name: "persian";  MessagesFile: "compiler:Languages\Farsi.isl"

[Tasks]
Name: "desktopicon";  Description: "{cm:CreateDesktopIcon}";  GroupDescription: "{cm:AdditionalIcons}"
Name: "startmenuicon"; Description: "Create Start Menu shortcut"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
; ── Main Executable (built by PyInstaller) ────────────────────────────────
Source: "dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion promptifolder

; ── Helper Scripts ─────────────────────────────────────────────────────────
Source: "xray_no_window.ps1";   DestDir: "{app}"; Flags: ignoreversion skipifabsent
Source: "xray_no_window.vbs";   DestDir: "{app}"; Flags: ignoreversion skipifabsent

; NOTE: xray.exe, geoip.dat, geosite.dat, and FONTS are already embedded
; inside the PyInstaller onefile EXE, so they do NOT need separate installation.

[Icons]
Name: "{group}\{#MyAppName}";            Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Uninstall {#MyAppName}";  Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}";      Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#MyAppName}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{localappdata}\SubCleaner"