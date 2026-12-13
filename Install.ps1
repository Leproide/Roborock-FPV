param([switch]$Repair)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$Python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$Go = Join-Path $PSScriptRoot 'go2rtc.exe'
$GoVersion = '1.10.0'
function Test-Python([string]$Path) {
    if (-not $Path -or -not (Test-Path -LiteralPath $Path -PathType Leaf)) { return $false }
    try {
        $answer = & $Path -c "import sys,platform; print('OK' if sys.version_info[:2] in ((3,12),(3,13)) and platform.machine().lower() in ('amd64','x86_64') and 'windowsapps' not in sys.base_prefix.lower() else 'NO')" 2>$null
        return ($LASTEXITCODE -eq 0 -and $answer -eq 'OK')
    } catch { return $false }
}
function Find-Python {
    foreach ($v in @('3.12','3.13')) {
        foreach ($root in @('HKCU:\Software\Python\PythonCore','HKLM:\Software\Python\PythonCore')) {
            $key = "$root\$v\InstallPath"
            if (Test-Path $key) {
                $item = Get-Item $key
                $candidate = $item.GetValue('ExecutablePath')
                if (-not $candidate) { $candidate = Join-Path ($item.GetValue('')) 'python.exe' }
                if (Test-Python $candidate) { return $candidate }
            }
        }
        if (Get-Command py.exe -ErrorAction SilentlyContinue) {
            try {
                $candidate = & py.exe "-$v" -c 'import sys; print(sys.executable)' 2>$null
                if ($LASTEXITCODE -eq 0 -and (Test-Python $candidate)) { return $candidate }
            } catch {}
        }
        $candidate = Join-Path $env:LOCALAPPDATA ('Programs\Python\Python'+$v.Replace('.','')+'\python.exe')
        if (Test-Python $candidate) { return $candidate }
    }
    return $null
}
try {
    if (-not [Environment]::Is64BitOperatingSystem -or $env:PROCESSOR_ARCHITECTURE -notin @('AMD64','x86') -or ($env:PROCESSOR_ARCHITECTURE -eq 'x86' -and $env:PROCESSOR_ARCHITEW6432 -ne 'AMD64')) { throw 'Windows x64 is required.' }
    Write-Host '[1/4] Checking Python 3.12 / 3.13 (non-Store, x64)...'
    if (-not (Test-Python $Python)) {
        $base = Find-Python
        if (-not $base) {
            if (-not (Get-Command winget.exe -ErrorAction SilentlyContinue)) { throw 'WinGet not found. Install Python x64 from https://www.python.org/downloads/windows/ and run Start.bat and select option 16.' }
            Write-Host 'Installing official Python 3.12 through WinGet...'
            & winget.exe install --id Python.Python.3.12 -e --source winget --architecture x64 --scope user --accept-package-agreements --accept-source-agreements --silent
            $installCode = $LASTEXITCODE
            $base = Find-Python
            if (-not $base) { throw "Python installation/detection failed ($installCode). Install Python 3.12/3.13 x64 from python.org, reopen Start.bat and select option 16." }
        }
        if (Test-Path -LiteralPath '.venv') {
            $backup = '.venv-backup-' + (Get-Date -Format 'yyyyMMddHHmmssfff')
            Rename-Item -LiteralPath '.venv' -NewName $backup
            Write-Host "Previous environment saved: $backup"
        }
        & $base -m venv .venv
        if ($LASTEXITCODE -ne 0 -or -not (Test-Python $Python)) { throw 'Virtual environment creation failed.' }
    }
    Write-Host '[2/4] Installing Python dependencies...'
    & $Python -m pip install --upgrade pip
    if ($LASTEXITCODE -ne 0) { throw 'pip upgrade failed.' }
    & $Python -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
    & $Python -m pip check
    if ($LASTEXITCODE -ne 0) { throw 'Dependency conflicts detected.' }
    Write-Host '[3/4] Checking go2rtc v1.10.0...'
    # The camera release logic depends on the client ID in this version.
    # A local executable is trusted only if it matches our receipt from a verified archive.
    $receipt = Join-Path $PSScriptRoot 'go2rtc.sha256'
    $valid = $false
    if (-not $Repair -and (Test-Path -LiteralPath $Go) -and (Test-Path -LiteralPath $receipt)) {
        $expected = (Get-Content -LiteralPath $receipt -Raw).Trim()
        $valid = ($expected -match '^[A-Fa-f0-9]{64}$' -and (Get-FileHash -LiteralPath $Go -Algorithm SHA256).Hash -eq $expected)
    }
    if (-not $valid) {
        $temp = Join-Path ([IO.Path]::GetTempPath()) ('RoborockFPV-' + [guid]::NewGuid().ToString('N'))
        New-Item -ItemType Directory -Path $temp | Out-Null
        try {
            $release = Invoke-RestMethod -Uri "https://api.github.com/repos/AlexxIT/go2rtc/releases/tags/v$GoVersion" -Headers @{'User-Agent'='Roborock-FPV-Installer'}
            $assets = @($release.assets | Where-Object { $_.name -eq 'go2rtc_win64.zip' })
            if ($assets.Count -ne 1 -or $release.tag_name -ne "v$GoVersion") { throw 'Expected go2rtc release asset not found.' }
            $asset = $assets[0]
            if ($asset.digest -notmatch '^sha256:([a-fA-F0-9]{64})$') { throw 'GitHub did not provide the expected SHA-256 digest; download aborted.' }
            $sha = $Matches[1]
            $url = "https://github.com/AlexxIT/go2rtc/releases/download/v$GoVersion/go2rtc_win64.zip"
            if ($asset.browser_download_url -ne $url) { throw 'Unexpected go2rtc download URL.' }
            $archive = Join-Path $temp 'go2rtc.zip'
            Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $archive
            if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $sha) { throw 'go2rtc archive SHA-256 mismatch.' }
            Expand-Archive -LiteralPath $archive -DestinationPath (Join-Path $temp 'extract')
            $exe = @(Get-ChildItem -LiteralPath (Join-Path $temp 'extract') -Recurse -File -Filter 'go2rtc*.exe')
            if ($exe.Count -ne 1) { throw 'Expected go2rtc.exe missing from archive.' }
            Copy-Item -LiteralPath $exe[0].FullName -Destination $Go -Force
            (Get-FileHash -LiteralPath $Go -Algorithm SHA256).Hash | Set-Content -LiteralPath $receipt -Encoding ASCII
        } finally { Remove-Item -LiteralPath $temp -Recurse -Force -ErrorAction SilentlyContinue }
    }
    Write-Host '[4/4] Verifying installed modules...'
    & $Python -c 'import pygame, aiortc, aiohttp, numpy, roborock, sounddevice; from fpv import Robot; print("Imports OK")'
    if ($LASTEXITCODE -ne 0) { throw 'Python import check failed.' }
    Write-Host 'Installation complete. Return to Start.bat and select a mode.' -ForegroundColor Green
    exit 0
} catch {
    Write-Host "Installation failed: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host 'Close FPV and go2rtc, check your Internet connection, then run Start.bat and select option 16.'
    exit 1
}

