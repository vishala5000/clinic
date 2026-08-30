#define MyAppName "Daily Expenses & Patient Manager"
#define MyAppVersion "5.0.0"
#define MyAppPublisher "Daily Expenses & Patient Manager"
#define MyAppExeName "DailyExpensesPatientManager.exe"

[Setup]
AppId={{B7D2A9F5-4F3C-4E3A-9D4A-7C8A4E8F1D21}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}

DefaultDirName={autopf}\Daily Expenses & Patient Manager
DefaultGroupName={#MyAppName}

OutputDir=installer
OutputBaseFilename=DailyExpensesPatientManager-Setup

Compression=lzma
SolidCompression=yes

ArchitecturesInstallIn64BitMode=x64compatible

DisableProgramGroupPage=yes
PrivilegesRequired=admin

WizardStyle=modern

UninstallDisplayName={#MyAppName}
UninstallDisplayIcon={app}\{#MyAppExeName}

[Files]
Source: "dist\DailyExpensesPatientManager.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\Daily Expenses & Patient Manager"; Filename: "{app}\DailyExpensesPatientManager.exe"
Name: "{autodesktop}\Daily Expenses & Patient Manager"; Filename: "{app}\DailyExpensesPatientManager.exe"

[Run]
Filename: "{app}\DailyExpensesPatientManager.exe"; Description: "Launch Daily Expenses & Patient Manager"; Flags: nowait postinstall skipifsilent
