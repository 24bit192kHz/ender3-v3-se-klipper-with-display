# One-line installer and updater for Windows 10/11: WSL2 (Debian) with the printer's USB port forwarded
# by usbipd-win, then the same scripts/e3v3se/e3v3se as on Linux inside it. PowerShell as administrator:
#
#   irm 24bit192khz.github.io/e3v3se/w|iex
#
# Run it again after the reboot that enabling WSL may require, and later to update. Fluidd: http://localhost/
# Continue, not Stop: Windows PowerShell 5.1 turns any stderr line of a native program (wsl.exe,
# usbipd, winget) into a fatal error. Native exit codes are checked explicitly; cmdlets use -ErrorAction Stop.
$ErrorActionPreference = 'Continue'
$ProgressPreference = 'SilentlyContinue'      # Windows PowerShell downloads far faster without the progress bar
$Raw = 'https://raw.githubusercontent.com/24bit192kHz/ender3-v3-se-klipper-with-display/master'
$Distro = 'Debian'

function Say($m) { Write-Host "`n== $m" -ForegroundColor Cyan }

$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $admin) { throw 'Open PowerShell as administrator and run the command again.' }

Say 'WSL2 and Debian'
# WSL from Microsoft's release needs Windows 10 21H2/22H2 with the November 2022 update (build 1904x.2311) or Windows 11
$cv = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion' -ErrorAction Stop
$build, $ubr = [int]$cv.CurrentBuildNumber, [int]$cv.UBR
if ($build -lt 19044 -or ($build -lt 22000 -and $ubr -lt 2311)) {
    throw "Windows $build.$ubr is too old for WSL2. Install the latest updates with Windows Update (Windows 10 21H2/22H2 build 19044.2311 or newer, or Windows 11), then run this command again."
}
# Windows features first (works on every build, unlike old inbox wsl.exe options)
$restart = $false
foreach ($f in 'Microsoft-Windows-Subsystem-Linux', 'VirtualMachinePlatform') {
    $state = (Get-WindowsOptionalFeature -Online -FeatureName $f -ErrorAction Stop).State
    if ($state -ne 'Enabled') {
        $r = Enable-WindowsOptionalFeature -Online -FeatureName $f -All -NoRestart -ErrorAction Stop
        if ($r.RestartNeeded) { $restart = $true }
    }
}
if ($restart) { Write-Host 'Windows features enabled. Restart Windows, then run the same command again.'; return }
# current WSL (Microsoft's GitHub release) when the inbox wsl.exe is too old (no --version).
# It installs to Program Files; older Windows 10 builds keep the inbox wsl.exe first on PATH.
$Wsl = Join-Path $env:ProgramFiles 'WSL\wsl.exe'
if (-not (Test-Path $Wsl)) { $Wsl = 'wsl.exe' }
cmd /c "`"$Wsl`" --version >nul 2>&1"   # through cmd: an old wsl.exe's message stays hidden
if ($LASTEXITCODE -ne 0) {
    $rel = Invoke-RestMethod https://api.github.com/repos/microsoft/WSL/releases/latest -ErrorAction Stop
    $msi = ($rel.assets | Where-Object { $_.name -like '*x64.msi' } | Select-Object -First 1).browser_download_url
    $tmp = Join-Path $env:TEMP 'wsl.x64.msi'
    Invoke-WebRequest -UseBasicParsing $msi -OutFile $tmp -ErrorAction Stop
    Start-Process msiexec.exe -ArgumentList "/i `"$tmp`" /qn /norestart" -Wait
    Remove-Item $tmp -ErrorAction SilentlyContinue
    $Wsl = Join-Path $env:ProgramFiles 'WSL\wsl.exe'
    if (-not (Test-Path $Wsl)) { throw 'WSL could not be installed.' }
}
& $Wsl --set-default-version 2 | Out-Null
$distros = (& $Wsl --list --quiet 2>$null) -replace "`0", '' | Where-Object { $_ }
if (-not ($distros -contains $Distro)) {
    & $Wsl --install --distribution $Distro --web-download --no-launch
    if ($LASTEXITCODE -ne 0) { throw 'Debian could not be installed in WSL: see the message above. WSL2 also needs virtualization (VT-x/AMD-V) enabled in the BIOS.' }
}

Say 'User and systemd inside Debian'
$setup = @'
set -e
id klipper >/dev/null 2>&1 || useradd -m -s /bin/bash -G dialout klipper
apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq sudo curl >/dev/null
echo 'klipper ALL=(ALL) NOPASSWD:ALL' > /etc/sudoers.d/klipper && chmod 0440 /etc/sudoers.d/klipper
printf '[boot]\nsystemd=true\n[user]\ndefault=klipper\n' > /etc/wsl.conf
'@
$setup -replace "`r", '' | & $Wsl -d $Distro -u root -- bash -s
& $Wsl --terminate $Distro | Out-Null

Say 'USB forwarding (usbipd-win)'
# from the official GitHub release (winget is missing on LTSC, Enterprise and tiny11 images)
$Usbipd = Join-Path $env:ProgramFiles 'usbipd-win\usbipd.exe'
if (-not (Test-Path $Usbipd)) {
    $rel = Invoke-RestMethod https://api.github.com/repos/dorssel/usbipd-win/releases/latest -ErrorAction Stop
    $msi = ($rel.assets | Where-Object { $_.name -like '*_x64.msi' } | Select-Object -First 1).browser_download_url
    $tmp = Join-Path $env:TEMP 'usbipd-win.msi'
    Invoke-WebRequest -UseBasicParsing $msi -OutFile $tmp -ErrorAction Stop
    Start-Process msiexec.exe -ArgumentList "/i `"$tmp`" /qn /norestart" -Wait
    Remove-Item $tmp -ErrorAction SilentlyContinue
    if (-not (Test-Path $Usbipd)) { throw 'usbipd-win could not be installed.' }
}
$line = & $Usbipd list | Select-String '1a86:7523' | Select-Object -First 1
if ($line) {
    $busid = ($line.ToString().Trim() -split '\s+')[0]
    & $Usbipd bind --busid $busid --force | Out-Null
    # keep the printer attached to WSL across unplugs and reboots
    $act = New-ScheduledTaskAction -Execute $Usbipd -Argument "attach --wsl --busid $busid --auto-attach"
    $trg = New-ScheduledTaskTrigger -AtLogOn
    Register-ScheduledTask -TaskName 'Klipper printer USB' -Action $act -Trigger $trg -RunLevel Highest -Force -ErrorAction Stop | Out-Null
    Start-ScheduledTask -TaskName 'Klipper printer USB'
    Write-Host "Printer (bus $busid) forwarded to WSL."
} else {
    Write-Host 'Printer not found on USB (CH340 1a86:7523).' -ForegroundColor Yellow
    Write-Host '- Switch the printer on and connect the USB-C port on its left side with a data cable (not a charge-only cable).'
    Write-Host '- Then run this command again. Installing without the printer for now.'
    $env:E3V3SE_NO_PRINTER = '1'
}

Say 'Keep WSL running in the background'
$act = New-ScheduledTaskAction -Execute $Wsl -Argument "-d $Distro --exec sleep infinity"
$trg = New-ScheduledTaskTrigger -AtLogOn
$set = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -AllowStartIfOnBatteries
Register-ScheduledTask -TaskName 'Klipper WSL' -Action $act -Trigger $trg -Settings $set -Force -ErrorAction Stop | Out-Null
Start-ScheduledTask -TaskName 'Klipper WSL'
Start-Sleep -Seconds 5

Say 'Klipper, Moonraker, Fluidd'
$pass = "E3V3SE_LANG='$env:E3V3SE_LANG' E3V3SE_SCREEN='$env:E3V3SE_SCREEN' E3V3SE_FIRMWARE='$env:E3V3SE_FIRMWARE' E3V3SE_NO_PRINTER='$env:E3V3SE_NO_PRINTER' E3V3SE_PRERELEASE='$env:E3V3SE_PRERELEASE'"
& $Wsl -d $Distro -u klipper -- bash -lc "curl -fsSL $Raw/scripts/e3v3se/e3v3se -o ~/.e3v3se-run && $pass bash ~/.e3v3se-run install"
if ($LASTEXITCODE -ne 0) { throw 'Install inside WSL failed (see the output above).' }

Write-Host "`nDone. Fluidd: http://localhost/   Update: run the same command again" -ForegroundColor Green
Write-Host 'Other devices on your network: set networkingMode=mirrored in %UserProfile%\.wslconfig.'
