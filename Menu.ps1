$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$italian = (Get-UICulture).TwoLetterISOLanguageName -eq 'it'
$shell = Join-Path $PSHOME 'powershell.exe'
function Say([string]$En, [string]$It) { if ($script:italian) { Write-Host $It } else { Write-Host $En } }
function Ready {
    if (-not (Test-Path -LiteralPath '.venv\Scripts\python.exe' -PathType Leaf)) { return $false }
    if (-not (Test-Path -LiteralPath 'go2rtc.exe' -PathType Leaf) -or -not (Test-Path -LiteralPath 'go2rtc.sha256' -PathType Leaf)) { return $false }
    try {
        & '.\.venv\Scripts\python.exe' -c 'import sounddevice' 2>$null | Out-Null
        if ($LASTEXITCODE -ne 0) { return $false }
        $expected = (Get-Content -LiteralPath 'go2rtc.sha256' -Raw).Trim()
        return ($expected -match '^[A-Fa-f0-9]{64}$' -and (Get-FileHash -LiteralPath 'go2rtc.exe' -Algorithm SHA256).Hash -eq $expected)
    } catch { return $false }
}
function Setup([bool]$Repair = $false) {
    $flags = @()
    if ($Repair) { $flags += '-Repair' }
    & $shell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'Install.ps1') @flags | Out-Host
    return ($LASTEXITCODE -eq 0)
}
$entries = [ordered]@{
    '1'  = @{En='FPV driving + live map (recommended)'; It='Guida FPV + mappa live (consigliata)'; Args=@('drive','-LiveMap','-DisableSuction')}
    '2'  = @{En='Camera only'; It='Solo telecamera'; Args=@('video')}
    '3'  = @{En='Live map only'; It='Solo mappa live'; Args=@('map')}
    '4'  = @{En='Robot information / status'; It='Informazioni e stato robot'; Args=@('inspect')}
    '5'  = @{En='FPV vacuum-only (fan adjustment disabled)'; It='FPV sola aspirazione (regolazione turbina disattivata)'; Args=@('drive','-LiveMap','-VacuumOnly','-DisableSuction')}
    '6'  = @{En='Configure vacuum-only, no movement'; It='Configura sola aspirazione, senza movimento'; Args=@('vacuum-only')}
    '7'  = @{En='Detach mops at dock (supervised)'; It='Sgancia mop dalla base (supervisionato)'; Args=@('vacuum-only','-DetachMops')}
    '8'  = @{En='FPV with experimental suction adjustment'; It='FPV con regolazione aspirazione sperimentale'; Args=@('drive','-LiveMap','-VacuumOnly','-ExperimentalSuction')}
    '9'  = @{En='FPV with diagnostic logging (no fan adjustment)'; It='FPV con log diagnostici (senza regolazione turbina)'; Args=@('drive','-LiveMap','-CollisionDebug','-DisableSuction')}
    '10' = @{En='Stationary collision test'; It='Test collisioni a robot fermo'; Args=@('collision-debug')}
    '11' = @{En='Experimental suction test'; It='Test aspirazione sperimentale'; Args=@('suction-test')}
    '12' = @{En='Select another robot'; It='Seleziona un altro robot'; Args=@('inspect','-SelectDevice')}
    '13' = @{En='Sign in again'; It='Nuova autenticazione'; Args=@('inspect','-Reauth')}
    '14' = @{En='Reset camera PIN'; It='Reimposta PIN telecamera'; Args=@('video','-ResetCameraPin')}
    '18' = @{En='Audio devices and playback / conversation volume'; It='Dispositivi audio e volumi ascolto / conversazione'; Args=@('audio-settings')}
    '19' = @{En='Robot general voice volume'; It='Volume generale voce robot'; Args=@('sound-volume')}
    '20' = @{En='FPV video-only fallback (no audio)'; It='FPV senza audio (compatibilita)'; Args=@('drive','-LiveMap','-DisableSuction','-NoAudio')}
    '21' = @{En='Camera only without audio (fallback)'; It='Solo telecamera senza audio (compatibilita)'; Args=@('video','-NoAudio')}
    '15' = @{En='Remove saved local session and PIN'; It='Cancella sessione e PIN locali'; Args=@('logout')}
}
while ($true) {
    Clear-Host
    Write-Host '===============================================' -ForegroundColor Cyan
    Write-Host '           ROBOROCK FPV CONTROLLER' -ForegroundColor Cyan
    Write-Host '===============================================' -ForegroundColor Cyan
    foreach ($section in @(@('1','2','3','4'),@('5','6','7'),@('8','9','10','11'),@('12','13','14','15'),@('18','19','20','21'))) {
        Write-Host ''
        switch ($section[0]) {
            '1' { Say 'MAIN MODES' 'MODALITA PRINCIPALI' }
            '5' { Say 'VACUUM / MOPS' 'ASPIRAZIONE / MOP' }
            '8' { Say 'EXPERIMENTAL / DIAGNOSTICS' 'SPERIMENTALI / DIAGNOSTICA' }
            '12' { Say 'ACCOUNT / DEVICE' 'ACCOUNT / ROBOT' }
            '18' { Say 'AUDIO / COMPATIBILITY' 'AUDIO / COMPATIBILITA' }
        }
        foreach ($key in $section) {
            $entry = $entries[$key]
            $label = if ($italian) { $entry.It } else { $entry.En }
            Write-Host ('  {0,2}. {1}' -f $key,$label)
        }
    }
    Write-Host ''
    Say 'SETUP' 'INSTALLAZIONE'
    Say '  16. Install / repair dependencies' '  16. Installa / ripara dipendenze'
    Say '  17. Language: Italiano' '  17. Language: English'
    Say '   0. Exit' '   0. Esci'
    Write-Host ''
    $choice = (Read-Host $(if ($italian) {'Scegli una voce'} else {'Select an option'})).Trim()
    if ($choice -eq '0') { break }
    if ($choice -eq '17') { $italian = -not $italian; continue }
    if ($choice -eq '16') {
        $ok = Setup $true
        if (-not $ok) { Say 'Setup failed. See the error above.' 'Installazione fallita. Leggi l errore sopra.' }
    } elseif ($entries.Contains($choice)) {
        if ($choice -eq '15') {
            $confirm = Read-Host $(if ($italian) {'Digita YES per cancellare sessione e PIN locali'} else {'Type YES to remove the saved local session and PIN'})
            if ($confirm -cne 'YES') { continue }
        }
        if (-not (Ready)) {
            Say 'First-time setup or repair required...' 'Prima installazione o riparazione necessaria...'
            if (-not (Setup)) { Say 'Setup failed. See the error above.' 'Installazione fallita. Leggi l errore sopra.'; [void](Read-Host 'Enter'); continue }
        }
        $arguments = $entries[$choice].Args
        & $shell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'Run.ps1') @arguments
        $rc = $LASTEXITCODE
        if ($rc -ne 0) { Say "Application exit code $rc. Check logs." "Codice uscita $rc. Controlla i log." }
    } else {
        Say 'Invalid option.' 'Opzione non valida.'
    }
    Write-Host ''
    [void](Read-Host $(if ($italian) {'Premi INVIO per tornare al menu'} else {'Press ENTER to return to the menu'}))
}
