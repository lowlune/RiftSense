#Requires -Version 5.1
[CmdletBinding()]
param(
    [string]$Version,
    [switch]$SkipInstaller,
    [switch]$SkipWebView2Bootstrapper
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$repoRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $repoRoot
$distRoot = Join-Path $repoRoot 'dist'
$appDist = Join-Path $distRoot 'LeagueHelper'
$buildRoot = Join-Path $repoRoot 'build\desktop'
$venv = Join-Path $repoRoot '.venv-desktop'
$python = Join-Path $venv 'Scripts\python.exe'
$pyinstaller = Join-Path $venv 'Scripts\pyinstaller.exe'
$requirements = Join-Path $repoRoot 'packaging\requirements-desktop.txt'
$desktopEntry = Join-Path $repoRoot 'tools\desktop_app.py'
$iconGenerator = Join-Path $repoRoot 'tools\generate_icon.py'
$installerArtGenerator = Join-Path $repoRoot 'tools\generate_installer_art.py'
$iconPath = Join-Path $buildRoot 'LeagueHelper.ico'
$wizardImagePath = Join-Path $buildRoot 'LeagueHelper-Wizard.bmp'
$wizardSmallImagePath = Join-Path $buildRoot 'LeagueHelper-Wizard-Small.bmp'

if (-not $Version) { $Version = (Get-Content -LiteralPath (Join-Path $repoRoot 'VERSION') -Raw).Trim() }
if ($Version -notmatch '^\d+\.\d+\.\d+([-.][0-9A-Za-z.-]+)?$') {
    throw "Invalid version: $Version"
}
if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    throw 'Python 3 is required to build the Windows application. Install Python 3.11+ and retry.'
}

if (-not (Test-Path -LiteralPath $python)) {
    python -m venv $venv
}
& $python -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw 'Could not upgrade pip in the desktop build environment.' }
& $python -m pip install -r $requirements
if ($LASTEXITCODE -ne 0) { throw 'Could not install desktop build requirements.' }
if (-not (Test-Path -LiteralPath $pyinstaller)) { throw 'PyInstaller was not installed into the desktop build environment.' }

if (Test-Path -LiteralPath $distRoot) { Remove-Item -LiteralPath $distRoot -Recurse -Force }
if (Test-Path -LiteralPath $buildRoot) { Remove-Item -LiteralPath $buildRoot -Recurse -Force }
New-Item -ItemType Directory -Force -Path $distRoot, $buildRoot | Out-Null
& $python $iconGenerator --output $iconPath
if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $iconPath)) {
    throw 'Could not generate the LeagueHelper application icon.'
}
& $python $installerArtGenerator --wizard-image $wizardImagePath --wizard-small-image $wizardSmallImagePath
if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $wizardImagePath) -or -not (Test-Path -LiteralPath $wizardSmallImagePath)) {
    throw 'Could not generate the LeagueHelper installer wizard artwork.'
}

$arguments = @(
    '--noconfirm', '--clean', '--onedir', '--noconsole',
    '--name', 'LeagueHelper',
    '--icon', $iconPath,
    '--distpath', $distRoot,
    '--workpath', (Join-Path $buildRoot 'main'),
    '--specpath', (Join-Path $buildRoot 'spec'),
    '--hidden-import', 'ui.server',
    '--hidden-import', 'ui.packs',
    '--hidden-import', 'ui.purchase',
    '--hidden-import', 'ui.timeline',
    '--hidden-import', 'ui.review',
    '--hidden-import', 'ui.trends',
    '--hidden-import', 'ui.updater',
    '--hidden-import', 'ui.gemini',
    '--hidden-import', 'ui.debugmode',
    '--hidden-import', 'tools.single_instance',
    '--hidden-import', 'tools.installer_updater',
    '--hidden-import', 'clr',
    '--hidden-import', 'pythonnet',
    '--paths', $repoRoot,
    '--collect-all', 'webview',
    '--collect-all', 'pythonnet',
    '--collect-all', 'pystray',
    '--collect-all', 'PIL'
)
$addData = @(
    ($iconPath + ';assets/LeagueHelper.ico'),
    ((Join-Path $repoRoot 'ui') + ';ui'),
    ((Join-Path $repoRoot 'knowledge') + ';knowledge'),
    ((Join-Path $repoRoot 'agent') + ';agent'),
    ((Join-Path $repoRoot 'tools') + ';tools'),
    ((Join-Path $repoRoot 'AutoCoach.ps1') + ';.'),
    ((Join-Path $repoRoot 'Get-DraftData.ps1') + ';.'),
    ((Join-Path $repoRoot 'Get-LiveGame.ps1') + ';.'),
    ((Join-Path $repoRoot 'Get-MyProfile.ps1') + ';.'),
    ((Join-Path $repoRoot 'common.ps1') + ';.'),
    ((Join-Path $repoRoot 'VERSION') + ';.'),
    ((Join-Path $repoRoot 'build_intent.txt') + ';.'),
    ((Join-Path $repoRoot 'coach_modes.json') + ';.'),
    ((Join-Path $repoRoot 'coach_modes.txt') + ';.'),
    ((Join-Path $repoRoot 'coach_model.txt') + ';.'),
    ((Join-Path $repoRoot 'Start-Ui.cmd') + ';.'),
    ((Join-Path $repoRoot 'Start-AutoCoach.cmd') + ';.'),
    ((Join-Path $repoRoot 'Start-LeagueHelper.cmd') + ';.'),
    ((Join-Path $repoRoot 'README.md') + ';.'),
    ((Join-Path $repoRoot 'LICENSE') + ';.'),
    ((Join-Path $repoRoot 'LEAGUEHELPER-ADVANCED-QUICKSTART.md') + ';.')
)
foreach ($entry in $addData) { $arguments += @('--add-data', $entry) }
$arguments += $desktopEntry
& $pyinstaller @arguments
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed for LeagueHelper.exe (exit $LASTEXITCODE)." }

$workerRoot = Join-Path $distRoot 'workers'
New-Item -ItemType Directory -Force -Path $workerRoot | Out-Null
$workerBuilds = @(
    @{ Name = 'gemini_worker'; Entry = (Join-Path $repoRoot 'tools\gemini_worker.py') },
    @{ Name = 'leaguehelper_packs'; Entry = (Join-Path $repoRoot 'ui\packs.py') }
)
foreach ($worker in $workerBuilds) {
    $workerArgs = @(
        '--noconfirm', '--clean', '--onedir', '--console',
        '--name', $worker.Name,
        '--paths', $repoRoot,
        '--distpath', $workerRoot,
        '--workpath', (Join-Path $buildRoot $worker.Name),
        '--specpath', (Join-Path $buildRoot 'spec'),
        '--add-data', ((Join-Path $repoRoot 'ui') + ';ui'),
        '--add-data', ((Join-Path $repoRoot 'knowledge') + ';knowledge'),
        $worker.Entry
    )
    & $pyinstaller @workerArgs
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed for $($worker.Name) (exit $LASTEXITCODE)." }
}
# Keep developer command fallbacks beside the executable for start-menu links.
foreach ($cmdFile in @('Start-Ui.cmd', 'Start-AutoCoach.cmd', 'Start-LeagueHelper.cmd')) {
    Copy-Item -LiteralPath (Join-Path $repoRoot $cmdFile) -Destination $appDist -Force
}
$workersTarget = Join-Path $appDist 'workers'
New-Item -ItemType Directory -Force -Path $workersTarget | Out-Null
foreach ($worker in $workerBuilds) {
    Copy-Item -LiteralPath (Join-Path $workerRoot $worker.Name) -Destination $workersTarget -Recurse -Force
}
Remove-Item -LiteralPath $workerRoot -Recurse -Force
Set-Content -LiteralPath (Join-Path $appDist 'BUILD_VERSION.txt') -Value $Version -Encoding ASCII

if (-not $SkipWebView2Bootstrapper) {
    $bootstrapper = Join-Path $distRoot 'MicrosoftEdgeWebView2Setup.exe'
    Invoke-WebRequest -Uri 'https://go.microsoft.com/fwlink/p/?LinkId=2124703' -OutFile $bootstrapper -UseBasicParsing
    if (-not (Test-Path -LiteralPath $bootstrapper) -or (Get-Item $bootstrapper).Length -lt 100000) {
        throw 'Microsoft WebView2 Evergreen bootstrapper download was incomplete.'
    }
}

$exe = Join-Path $appDist 'LeagueHelper.exe'
if (-not (Test-Path -LiteralPath $exe)) { throw 'LeagueHelper.exe was not produced.' }
& $exe --self-test --console
if ($LASTEXITCODE -ne 0) { throw "Packaged executable self-test failed (exit $LASTEXITCODE)." }

if (-not $SkipInstaller) {
    $isccPath = $null
    $isccCommand = Get-Command ISCC.exe -ErrorAction SilentlyContinue
    if ($isccCommand) { $isccPath = $isccCommand.Source }
    if (-not $isccPath) {
        $pf86 = [Environment]::GetEnvironmentVariable('ProgramFiles(x86)')
        if ($pf86) {
            $candidate = Join-Path $pf86 'Inno Setup 6\ISCC.exe'
            if (Test-Path -LiteralPath $candidate) { $isccPath = $candidate }
        }
    }
    if ($isccPath) {
        & $isccPath "/DAppVersion=$Version" (Join-Path $repoRoot 'packaging\LeagueHelper.iss')
        if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed (exit $LASTEXITCODE)." }
    } else {
        Write-Warning 'Inno Setup 6 was not found; onedir EXE is ready, installer compilation was skipped.'
    }
}
Write-Host "LeagueHelper $Version build completed: $appDist"
