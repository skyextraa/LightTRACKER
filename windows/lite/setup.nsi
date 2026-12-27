Unicode true
!include "MUI2.nsh"
!include "x64.nsh"
Name "KawaiStats Lite"
OutFile "KawaiStats-Lite-Setup.exe"
InstallDir "$LOCALAPPDATA\Programs\KawaiStatsLite"
RequestExecutionLevel user
SetCompressor /SOLID lzma
!define REGPATH "Software\Microsoft\Windows\CurrentVersion\Uninstall\KawaiStatsLite"
!define MUI_ICON "logo.ico"
!define MUI_UNICON "logo.ico"
!define MUI_WELCOMEPAGE_TITLE "Install KawaiStats Lite"
!define MUI_WELCOMEPAGE_TEXT "Online player search, regional standings and a local session log for Windows.$\r$\n$\r$\nOnline results require server access to Riot. The app only requests data when you choose to search or load ranks.$\r$\n$\r$\nSetup will create Start menu and desktop shortcuts for this Windows account. Close any running copy before installing."
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\KawaiStatsLite.exe"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"
Function .onInit
 ${IfNot} ${RunningX64}
  MessageBox MB_OK "This version requires 64-bit Windows."
  Abort
 ${EndIf}
FunctionEnd
Section
 SetShellVarContext current
 SetOutPath "$INSTDIR"
 File "KawaiStatsLite.exe"
 File "logo.ico"
 WriteUninstaller "$INSTDIR\Uninstall.exe"
 CreateShortcut "$SMPROGRAMS\KawaiStats Lite.lnk" "$INSTDIR\KawaiStatsLite.exe" "" "$INSTDIR\logo.ico" 0
 CreateShortcut "$DESKTOP\KawaiStats Lite.lnk" "$INSTDIR\KawaiStatsLite.exe" "" "$INSTDIR\logo.ico" 0
 WriteRegStr HKCU "${REGPATH}" "DisplayName" "KawaiStats Lite"
 WriteRegStr HKCU "${REGPATH}" "DisplayVersion" "1.0.0"
 WriteRegStr HKCU "${REGPATH}" "DisplayIcon" "$INSTDIR\logo.ico"
 WriteRegStr HKCU "${REGPATH}" "InstallLocation" "$INSTDIR"
 WriteRegStr HKCU "${REGPATH}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
 WriteRegDWORD HKCU "${REGPATH}" "NoModify" 1
 WriteRegDWORD HKCU "${REGPATH}" "NoRepair" 1
SectionEnd
Section "Uninstall"
 SetShellVarContext current
 Delete "$SMPROGRAMS\KawaiStats Lite.lnk"
 Delete "$DESKTOP\KawaiStats Lite.lnk"
 ClearErrors
 Delete "$INSTDIR\KawaiStatsLite.exe"
 IfErrors 0 +3
 MessageBox MB_OK "Close KawaiStats Lite and rerun the uninstaller."
 Abort
 Delete "$INSTDIR\logo.ico"
 Delete "$INSTDIR\Uninstall.exe"
 DeleteRegKey HKCU "${REGPATH}"
 RMDir "$INSTDIR"
SectionEnd
