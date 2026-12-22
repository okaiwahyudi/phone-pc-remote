; Installer OKAI Remote. Buat dengan: ISCC.exe okai-remote.iss
#define AppName "OKAI Remote"
#define AppVer "1.1"
#define AppExe "OKAI Remote.exe"

[Setup]
AppId={{6C1F5E0A-8B7D-4A42-9F3B-0E1D7C2A5B91}
AppName={#AppName}
AppVersion={#AppVer}
AppVerName={#AppName} {#AppVer}
AppPublisher=Okai Wahyudi
VersionInfoCompany=Okai Wahyudi
VersionInfoDescription=Setup {#AppName}
DefaultDirName={autopf}\{#AppName}
DisableProgramGroupPage=yes
DisableDirPage=yes
DisableWelcomePage=no
DisableReadyPage=yes
PrivilegesRequired=lowest
OutputDir=output
OutputBaseFilename=OKAI-Remote-Setup-{#AppVer}
ShowLanguageDialog=no
LanguageDetectionMethod=uilanguage
SetupIconFile=setup.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
WizardStyle=modern windows11
WizardImageFile=wizard-1x.bmp,wizard-2x.bmp
WizardSmallImageFile=wizard-small-1x.bmp,wizard-small-2x.bmp
WizardImageStretch=yes
Compression=lzma2/max
SolidCompression=yes
CloseApplications=no

[Languages]
; Bahasa mengikuti Windows; selain Indonesia memakai Inggris (yang pertama).
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "id"; MessagesFile: "compiler:Default.isl"

[LangOptions]
id.LanguageName=Bahasa Indonesia
id.LanguageID=$0421

[Messages]
BeveledLabel=apps by Okai Wahyudi
en.WelcomeLabel2=This will install [name/ver] on your computer.%n%n[name] turns your iPhone or Android phone into a touchpad, keyboard and remote for this PC over WiFi.%n%nClose other apps before continuing. Click Next to start.
en.FinishedLabel=[name] is installed on your computer.%n%nThe first time it runs, Windows may ask whether [name] can use the network. Choose Allow so your phone can connect.
id.SetupAppTitle=Setup
id.SetupWindowTitle=Setup - %1
id.ButtonBack=< &Kembali
id.ButtonNext=&Lanjut >
id.ButtonInstall=&Pasang
id.ButtonCancel=Batal
id.ClickNext=
id.ButtonFinish=&Selesai
id.ButtonYes=&Ya
id.ButtonNo=&Tidak
id.ExitSetupTitle=Batalkan Setup
id.ExitSetupMessage=Pemasangan belum selesai. Kalau dibatalkan sekarang, aplikasi tidak akan terpasang.%n%nBatalkan Setup?
id.WelcomeLabel1=Selamat datang di Setup [name]
id.WelcomeLabel2=Setup ini akan memasang [name/ver] di komputer Anda.%n%nDengan [name], HP iPhone atau Android bisa dipakai sebagai touchpad, keyboard, dan remote untuk PC ini lewat WiFi.%n%nTutup aplikasi lain sebelum melanjutkan. Klik Lanjut untuk mulai.
id.WizardSelectTasks=Pilihan tambahan
id.SelectTasksDesc=Pilih yang ingin dipasang bersama [name].
id.SelectTasksLabel2=Centang yang Anda inginkan, lalu klik Pasang.
id.WizardPreparing=Menyiapkan pemasangan
id.PreparingDesc=Setup sedang menyiapkan pemasangan [name].
id.WizardInstalling=Memasang
id.InstallingLabel=Mohon tunggu, [name] sedang dipasang.
id.StatusExtractFiles=Menyalin file...
id.StatusCreateIcons=Membuat shortcut...
id.StatusCreateRegistryEntries=Menyimpan pengaturan...
id.StatusRunProgram=Menyelesaikan pemasangan...
id.StatusRollback=Membatalkan perubahan...
id.FinishedHeadingLabel=Pemasangan selesai
id.FinishedLabelNoIcons=[name] sudah terpasang di komputer Anda.
id.FinishedLabel=[name] sudah terpasang di komputer Anda.%n%nPada pemakaian pertama, Windows mungkin bertanya apakah [name] boleh memakai jaringan. Pilih Izinkan supaya HP bisa tersambung.
id.SetupAlreadyRunning=Setup sudah berjalan.
id.UninstallAppTitle=Hapus
id.UninstallAppFullTitle=Hapus %1
id.ConfirmUninstall=Hapus %1 dari komputer ini?
id.UninstallStatusLabel=Mohon tunggu, %1 sedang dihapus.
id.UninstalledAll=%1 sudah dihapus dari komputer ini.

[CustomMessages]
en.TaskDesktop=Create a Desktop shortcut (opens the QR code and PIN)
id.TaskDesktop=Buat shortcut di Desktop (membuka QR code dan PIN)
en.TaskAutostart=Start automatically when I sign in to Windows (your phone can connect right away)
id.TaskAutostart=Jalankan otomatis saat masuk ke Windows (HP bisa langsung tersambung)
en.RunNow=Open OKAI Remote now (shows the QR code and PIN)
id.RunNow=Buka OKAI Remote sekarang (menampilkan QR code dan PIN)
en.InstallPath=Install location:
id.InstallPath=Lokasi pemasangan:

[Tasks]
Name: "desktopicon"; Description: "{cm:TaskDesktop}"
Name: "autostart"; Description: "{cm:TaskAutostart}"

[Files]
Source: "dist\OKAI Remote\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "{#AppName}"; ValueData: """{app}\{#AppExe}"" --background"; Tasks: autostart; Flags: uninsdeletevalue

[Run]
Filename: "{app}\{#AppExe}"; Parameters: "--background"; Flags: nowait runhidden; Tasks: autostart
Filename: "{app}\{#AppExe}"; Description: "{cm:RunNow}"; Flags: postinstall nowait skipifsilent

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/F /IM ""{#AppExe}"""; Flags: runhidden; RunOnceId: "StopApp"

[Code]
procedure InitializeWizard;
var
  L: TNewStaticText;
begin
  L := TNewStaticText.Create(WizardForm);
  L.Parent := WizardForm.SelectTasksPage;
  L.AutoSize := False;
  L.WordWrap := True;
  L.Left := 0;
  L.Width := WizardForm.SelectTasksPage.ClientWidth;
  L.Height := ScaleY(36);
  L.Top := WizardForm.SelectTasksPage.ClientHeight - L.Height;
  L.Caption := CustomMessage('InstallPath') + #13#10 + WizardDirValue;
  WizardForm.TasksList.Height := L.Top - WizardForm.TasksList.Top - ScaleY(8);
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if CurPageID = wpSelectTasks then
    WizardForm.NextButton.Caption := SetupMessage(msgButtonInstall);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
begin
  { hentikan versi lama yang sedang berjalan supaya file-nya bisa diganti }
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM "{#AppExe}"', '', SW_HIDE, ewWaitUntilTerminated, Code);
  Result := '';
end;
