# Developer-only command. End users run the generated LofynSetup.exe.
[CmdletBinding()]
param(
    [string]$Version = '0.1.0',
    [string]$CompilerPath
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
if ($Version -notmatch '^\d+\.\d+\.\d+$') { throw 'Version must be major.minor.patch, e.g. 0.1.0.' }

function Find-Compiler {
    if ($CompilerPath) {
        if (-not (Test-Path -LiteralPath $CompilerPath -PathType Leaf)) { throw "Compiler not found: $CompilerPath" }
        return [System.IO.Path]::GetFullPath($CompilerPath)
    }
    $command = Get-Command ISCC.exe -CommandType Application -ErrorAction SilentlyContinue
    if ($command) { return $command.Source }
    foreach ($major in @(7,6)) {
        foreach ($base in @($env:LOCALAPPDATA, $env:ProgramFiles, ${env:ProgramFiles(x86)})) {
            if (-not $base) { continue }
            foreach ($child in @("Programs\Inno Setup $major\ISCC.exe","Inno Setup $major\ISCC.exe")) {
                $candidate = Join-Path $base $child
                if (Test-Path -LiteralPath $candidate -PathType Leaf) { return $candidate }
            }
        }
        foreach ($hive in @('HKCU:\SOFTWARE','HKLM:\SOFTWARE','HKLM:\SOFTWARE\WOW6432Node')) {
            $key = "$hive\Microsoft\Windows\CurrentVersion\Uninstall\Inno Setup ${major}_is1"
            $entry = Get-ItemProperty -LiteralPath $key -ErrorAction SilentlyContinue
            if ($entry -and $entry.InstallLocation) {
                $candidate = Join-Path $entry.InstallLocation 'ISCC.exe'
                if (Test-Path -LiteralPath $candidate -PathType Leaf) { return $candidate }
            }
        }
    }
    throw 'Inno Setup compiler not found. Install the developer tool JRSoftware.InnoSetup (Inno Setup 6.5 or newer), then rerun.'
}

try {
    $required = @(
        'backend\api.py','backend\database.py','backend\rag.py',
        'backend\model_registry.py','backend\runtime_identity.py',
        'frontend\index.html','frontend\app.js','frontend\style.css','frontend\markdown.js',
        'frontend\lofyn.ico','frontend\lofyn.png','requirements.txt','README.md',
        'launcher\lofyn_launcher.py','launcher\desktop_window.py','launcher\windows_branding.py',
        'installer\lofyn.iss','installer\lofyn_install_info.txt','installer\lofyn_setup.ps1',
        'installer\lofyn_check_environment.py','installer\lofyn_setup_progress.ps1','installer\lofyn_desktop_setup.ps1',
        'installer\lofyn_models.ps1','installer\lofyn_model_setup.py','installer\lofyn_hardware.ps1',
        'installer\model_catalog.json','installer\lofyn_release_shortcuts.ps1'
    )
    foreach ($item in $required) {
        if (-not (Test-Path -LiteralPath (Join-Path $root $item) -PathType Leaf)) {
            throw "Missing release input: $item"
        }
    }
    $compiler = Find-Compiler
    Write-Host "Compiler: $compiler"
    Write-Host "Lofyn version: $Version"
    Write-Host 'Building the source-only installer; no virtual environment, local data or models are bundled.'
    $dist = Join-Path $root 'dist'
    [void](New-Item -Path $dist -ItemType Directory -Force)
    $stage = Join-Path $dist ('build-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff'))
    [void](New-Item -Path $stage -ItemType Directory)
    $source = Join-Path $root 'installer\lofyn.iss'
    & $compiler "/DAppVersion=$Version" "/O$stage" $source
    if ($LASTEXITCODE -ne 0) { throw "Inno Setup compilation failed (exit $LASTEXITCODE). Review the compiler output." }
    $artifact = Join-Path $stage 'LofynSetup.exe'
    if (-not (Test-Path -LiteralPath $artifact -PathType Leaf)) { throw 'Compiler did not create LofynSetup.exe.' }
    $destination = Join-Path $dist 'LofynSetup.exe'
    Move-Item -LiteralPath $artifact -Destination $destination -Force
    $hash = (Get-FileHash -LiteralPath $destination -Algorithm SHA256).Hash.ToLowerInvariant()
    "$hash  LofynSetup.exe" | Set-Content -LiteralPath (Join-Path $dist 'LofynSetup.exe.sha256') -Encoding ascii
    if (-not @(Get-ChildItem -LiteralPath $stage -Force).Count) { Remove-Item -LiteralPath $stage }
    Write-Host ''
    Write-Host 'LOFYN INSTALLER BUILD COMPLETE'
    Write-Host "Installer: $destination"
    Write-Host ("Size: {0:N2} MiB" -f ((Get-Item -LiteralPath $destination).Length / 1MB))
    Write-Host "SHA256: $hash"
    Write-Host 'This is an unsigned development build. Test installation before public release.'
    exit 0
} catch {
    Write-Host ("BUILD FAILED: " + $_.Exception.Message) -ForegroundColor Red
    exit 1
}
