# Install only the native desktop prerequisites. No Ollama/model downloads.
[CmdletBinding()]
param(
    [switch]$PlanOnly,
    [switch]$Install,
    [switch]$ExistingOnly,
    [string]$InstallRoot
)
$ErrorActionPreference = 'Stop'
if ([string]::IsNullOrWhiteSpace($InstallRoot)) {
    $InstallRoot = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
}
$root = [System.IO.Path]::GetFullPath($InstallRoot)
$python = Join-Path $root '.venv\Scripts\python.exe'
$launcher = Join-Path $root 'launcher\lofyn_launcher.py'
$requirements = Join-Path $root 'requirements.txt'
$expectedVersion = '6.2.1'

function Get-WebViewVersion {
    $guid = '{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}'
    foreach ($key in @(
        "HKLM:\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\$guid",
        "HKCU:\SOFTWARE\Microsoft\EdgeUpdate\Clients\$guid"
    )) {
        $value = Get-ItemProperty -LiteralPath $key -Name pv -ErrorAction SilentlyContinue
        if ($value -and $value.pv -match '^\d+(\.\d+){3}$' -and [version]$value.pv -gt [version]'0.0.0.0') {
            return $value.pv
        }
    }
    return $null
}

function Invoke-Checked {
    param([string]$Executable, [string[]]$Arguments)
    $old = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        & $Executable @Arguments
        $code = $LASTEXITCODE
    } finally { $ErrorActionPreference = $old }
    if ($code -ne 0) { throw "Command failed (exit code $code): $Executable" }
}

try {
    if ($Install -and $PlanOnly) { throw 'Choose -Install or -PlanOnly.' }
    if ($ExistingOnly -and -not $Install) { throw '-ExistingOnly requires -Install.' }
    foreach ($file in @($python,$launcher,$requirements)) {
        if (-not (Test-Path -LiteralPath $file -PathType Leaf)) {
            throw "Missing file: $file. Complete base setup first."
        }
    }
    $pyVersion = & $python -c "import importlib.metadata as m; print(next((d.version for d in m.distributions() if d.metadata.get('Name','').lower() == 'pywebview'), 'missing'))"
    if ($LASTEXITCODE -ne 0) { throw 'Unable to check Python packages.' }
    $runtimeVersion = Get-WebViewVersion
    $needPython = $pyVersion -ne $expectedVersion
    $needRuntime = -not $runtimeVersion
    Write-Host '========== LOFYN DESKTOP PLAN =========='
    Write-Host "pywebview currently installed: $pyVersion | required: $expectedVersion"
    if ($needRuntime) { Write-Host 'WebView2 Runtime: missing (install via WinGet)' }
    else { Write-Host "WebView2 Runtime: reuse $runtimeVersion" }
    Write-Host 'AI model downloads: NONE'
    if (-not $Install) { Write-Host 'PLAN ONLY: no packages or runtime changed.'; exit 0 }
    if ($ExistingOnly -and ($needPython -or $needRuntime)) {
        throw 'ExistingOnly blocked new downloads.'
    }

    if ($needRuntime) {
        $winget = Get-Command winget.exe -CommandType Application -ErrorAction SilentlyContinue
        if (-not $winget) { throw 'WinGet is not available. Install Microsoft WebView2 Evergreen Runtime and rerun.' }
        Invoke-Checked -Executable $winget.Source -Arguments @(
            'install','--id','Microsoft.EdgeWebView2Runtime','--exact','--source','winget',
            '--architecture','x64','--silent','--accept-package-agreements','--accept-source-agreements',
            '--disable-interactivity'
        )
        if (-not (Get-WebViewVersion)) { throw 'WebView2 Runtime registration was not found after installation.' }
    }
    if ($needPython) {
        # Constrain every pre-existing pinned package; do not upgrade unrelated dependencies.
        Invoke-Checked -Executable $python -Arguments @(
            '-m','pip','--disable-pip-version-check','install','--no-cache-dir','--prefer-binary',
            '-c',$requirements,"pywebview==$expectedVersion"
        )
    }
    Invoke-Checked -Executable $python -Arguments @('-m','pip','check')
    Invoke-Checked -Executable $python -Arguments @($launcher,'--check-desktop')
    Write-Host 'ALL DESKTOP CHECKS PASSED'
    exit 0
} catch {
    Write-Host ("DESKTOP SETUP FAILED: " + $_.Exception.Message) -ForegroundColor Red
    exit 1
}
