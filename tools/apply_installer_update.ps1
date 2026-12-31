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
    $installer = Start-Process -FilePath $InstallerPath -ArgumentList @('/SILENT','/SUPPRESSMSGBOXES','/NORESTART','/CLOSEAPPLICATIONS') -Wait -PassThru
    if ($installer.ExitCode -ne 0) { throw "Installer exited with code $($installer.ExitCode)." }
    if (Test-Path -LiteralPath $AppPath) {
        Start-Process -FilePath $AppPath -WorkingDirectory (Split-Path -Parent $AppPath)
    }
} catch {
    Add-Content -LiteralPath (Join-Path $env:LOCALAPPDATA 'LeagueHelper\logs\update.log') -Value ("{0} ERROR {1}" -f (Get-Date -Format o), $_)
    exit 1
}
