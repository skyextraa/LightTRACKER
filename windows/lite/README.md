# KawaiStats Lite 1.0
Install with KawaiStats-Lite-Setup.exe on Windows 10/11 x64. Setup is per user and adds a Start menu entry, desktop shortcut and Windows Settings uninstall entry. No automatic startup or service. The preview build is unsigned.

Search contacts the hosted KawaiStats profile endpoint on demand. Only consented profiles can return data once production access is configured. Leaderboard contacts the regional standings endpoint. Demo profiles are explicitly labeled and generated locally. Open full website uses your browser only when clicked.

Session log is manual. Enter total hits including head, body and leg. Undo removes the last match in this session. New session keeps earlier history. History shows the last 25 recorded games. Session totals cover all session matches, while the score and list cover up to 25. Under 20 games the score is provisional. Logs stay in %APPDATA%\KawaiStatsLite\matches.json after uninstall. Remove that file manually to clear them.

Build with Go 1.23+ and NSIS 3 in this directory. Run go test ./... then set GOOS=windows and GOARCH=amd64 for cross-compilation. Run go build -trimpath -ldflags="-s -w -H=windowsgui" -o KawaiStatsLite.exe . followed by makensis setup.nsi. Test installation and uninstall on Windows before general distribution.
