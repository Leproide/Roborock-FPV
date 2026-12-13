param(
    [ValidateSet('video','inspect','drive','suction-test','map','logout','collision-debug','vacuum-only','audio-settings','sound-volume')][string]$Mode = 'inspect',
    [switch]$LiveMap,
    [switch]$NoAudio,
    [ValidateSet('rebase','short','legacy')][string]$MotionMode = 'rebase',
    [switch]$CollisionDebug,
    [switch]$ExperimentalSuction,
    [switch]$DisableSuction,
    [switch]$Reauth,
    [switch]$SelectDevice,
    [switch]$VacuumOnly,
    [switch]$DetachMops,
    [switch]$ResetCameraPin
)
Set-Location $PSScriptRoot
$Python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) {
    Write-Error 'Missing virtual environment. Run .\Install.ps1 first.'
    exit 1
}
$Options = @('--motion-mode', $MotionMode)
if ($NoAudio) { $Options += '--no-audio' }
if ($LiveMap) { $Options += '--live-map' }
if ($CollisionDebug) { $Options += '--collision-debug' }
if ($ExperimentalSuction) { $Options += '--experimental-suction' }
if ($DisableSuction) { $Options += '--no-experimental-suction' }
if ($Reauth) { $Options += '--reauth' }
if ($SelectDevice) { $Options += '--select-device' }
if ($VacuumOnly) { $Options += '--vacuum-only' }
if ($DetachMops) { $Options += '--detach-mops' }
if ($ResetCameraPin) { $Options += '--reset-camera-pin' }
& $Python -u .\supervisor.py $Mode @Options
exit $LASTEXITCODE
