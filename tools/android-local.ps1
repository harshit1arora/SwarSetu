param([string]$Serial)
$ErrorActionPreference = "Stop"
$adbCommand = Get-Command adb -ErrorAction SilentlyContinue
$adb = if ($adbCommand) { $adbCommand.Source } else { Join-Path $env:LOCALAPPDATA "Android/Sdk/platform-tools/adb.exe" }
if (!(Test-Path -LiteralPath $adb)) { throw "Install Android SDK Platform Tools first." }
$devices = @(& $adb devices | Select-String '^([^\s]+)\s+device$' | ForEach-Object { $_.Matches[0].Groups[1].Value })
if (!$Serial -and $devices.Count -eq 1) { $Serial = $devices[0] }
if (!$Serial -or $Serial -notin $devices) { throw "Connect and authorize the Android phone. Select an authorized serial if multiple devices are connected." }
Invoke-WebRequest 'http://127.0.0.1:8805/account' -TimeoutSec 5 | Out-Null
& $adb -s $Serial reverse tcp:8805 tcp:8805
if ($LASTEXITCODE -ne 0) { throw "Could not forward the localhost port." }
& $adb -s $Serial shell am start -a android.intent.action.VIEW -d http://localhost:8805/desk
if ($LASTEXITCODE -ne 0) { throw "Could not open the desk on Android." }
