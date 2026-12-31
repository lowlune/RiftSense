param(
    [Parameter(Mandatory=$true)][int]$ParentProcessId,
    [Parameter(Mandatory=$true)][string]$InstallerPath,
    [Parameter(Mandatory=$true)][string]$AppPath
)
$ErrorActionPreference = 'Stop'
try {
    $deadline = (Get-Date).AddSeconds(90)
    while ((Get-Date) -lt $deadline) {
        $parent = Get-Process -Id $ParentProcessId -ErrorAction SilentlyContinue
        if (-not $parent) { break }
        Start-Sleep -Milliseconds 500
    }
    if (Get-Process -Id $ParentProcessId -ErrorAction SilentlyContinue) {
        throw 'LeagueHelper did not exit in time; update was not started.'
    }
    if (-not (Test-Path -LiteralPath $InstallerPath)) { throw 'Downloaded installer is missing.' }
    $updateLog = Join-Path $env:LOCALAPPDATA 'LeagueHelper\logs\update.log'
    $gameWaitLogged = $false
    while (Get-Process -Name 'League of Legends' -ErrorAction SilentlyContinue) {
        if (-not $gameWaitLogged) {
            Add-Content -LiteralPath $updateLog -Value ("{0} INFO Update handoff is waiting for League of Legends to close." -f (Get-Date -Format o))
            $gameWaitLogged = $true
        }
        Start-Sleep -Seconds 15
    }
    Add-Content -LiteralPath $updateLog -Value ("{0} INFO Game process is closed; applying verified installer." -f (Get-Date -Format o))
    $installer = Start-Process -FilePath $InstallerPath -ArgumentList @('/SILENT','/SUPPRESSMSGBOXES','/NORESTART','/CLOSEAPPLICATIONS') -Wait -PassThru
    if ($installer.ExitCode -ne 0) { throw "Installer exited with code $($installer.ExitCode)." }
    Add-Content -LiteralPath $updateLog -Value ("{0} INFO Installer completed successfully." -f (Get-Date -Format o))
    if (Test-Path -LiteralPath $AppPath) {
        Start-Process -FilePath $AppPath -WorkingDirectory (Split-Path -Parent $AppPath)
    }
} catch {
    Add-Content -LiteralPath (Join-Path $env:LOCALAPPDATA 'LeagueHelper\logs\update.log') -Value ("{0} ERROR {1}" -f (Get-Date -Format o), $_)
    exit 1
}
