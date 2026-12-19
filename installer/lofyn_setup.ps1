# Lofyn Windows x64 dependency setup.
# Default: read-only plan. -Install explicitly permits dependency installation.
# -Install -ExistingOnly refuses all new downloads and is useful for developer testing.
[CmdletBinding()]
param(
    [switch]$PlanOnly,
    [switch]$Install,
    [switch]$ExistingOnly,
    [string]$InstallRoot
)

$ErrorActionPreference = 'Stop'
$script:SetupDir = Split-Path -Parent $MyInvocation.MyCommand.Path
if ([string]::IsNullOrWhiteSpace($InstallRoot)) {
    $InstallRoot = Split-Path -Parent $script:SetupDir
}
$script:Root = [System.IO.Path]::GetFullPath($InstallRoot)
$script:Checker = Join-Path $script:SetupDir 'lofyn_check_environment.py'
$script:Requirements = Join-Path $script:Root 'requirements.txt'
$script:Venv = Join-Path $script:Root '.venv'
$script:VenvPython = Join-Path $script:Venv 'Scripts\python.exe'
$script:LogDir = Join-Path $script:Root 'data\setup_logs'

function Get-ApplicationPath {
    param([string]$Name)
    $commands = @(Get-Command $Name -CommandType Application -All -ErrorAction SilentlyContinue)
    foreach ($command in $commands) {
        if ($command.Source -and (Test-Path -LiteralPath $command.Source -PathType Leaf)) {
            return [string]$command.Source
        }
    }
    return $null
}

function Get-PythonProbe {
    param([string]$Path)
    if ([string]::IsNullOrWhiteSpace($Path) -or -not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        return $null
    }
    # Avoid the Microsoft Store's Python execution alias, which is not an interpreter.
    if ($Path -like '*\Microsoft\WindowsApps\*') { return $null }
    try {
        $previousPreference = $ErrorActionPreference
        try {
            $ErrorActionPreference = 'Continue'
            $output = & $Path -I -B $script:Checker 2>$null
            $code = $LASTEXITCODE
        } finally { $ErrorActionPreference = $previousPreference }
        if ($code -ne 0) { return $null }
        $info = ($output -join "`n") | ConvertFrom-Json
        if ($info.major -eq 3 -and $info.minor -in @(10, 11, 12) -and
            $info.bits -eq 64 -and $info.machine -in @('AMD64','x86_64')) {
            return $info
        }
    } catch {
        # Missing/broken/unsupported Python candidate; keep searching.
    }
    return $null
}

function Get-BasePython {
    # Prefer Python 3.12 for new environments. Reuse supported existing versions.
    $paths = New-Object 'System.Collections.Generic.List[string]'
    foreach ($minor in @(12,11,10)) {
        foreach ($hive in @('HKCU:', 'HKLM:')) {
            $keyPath = "$hive\Software\Python\PythonCore\3.$minor\InstallPath"
            if (Test-Path -LiteralPath $keyPath) {
                try {
                    $key = Get-Item -LiteralPath $keyPath
                    $exe = $key.GetValue('ExecutablePath')
                    if ($exe) { $paths.Add([string]$exe) }
                    else {
                        $installPath = $key.GetValue('')
                        if ($installPath) { $paths.Add((Join-Path -Path $installPath -ChildPath 'python.exe')) }
                    }
                } catch { }
            }
        }
        foreach ($base in @($env:LOCALAPPDATA, $env:ProgramFiles)) {
            if (-not $base) { continue }
            $paths.Add((Join-Path $base "Programs\Python\Python3$minor\python.exe"))
            $paths.Add((Join-Path $base "Python3$minor\python.exe"))
        }
    }
    foreach ($command in @(Get-Command python.exe -CommandType Application -All -ErrorAction SilentlyContinue)) {
        if ($command.Source) { $paths.Add([string]$command.Source) }
    }
    $probes = @(
        foreach ($candidate in @($paths | Select-Object -Unique)) {
            $probe = Get-PythonProbe -Path $candidate
            if ($probe -and -not $probe.is_venv) { $probe }
        }
    )
    return ($probes | Sort-Object minor -Descending | Select-Object -First 1)
}

function Get-OllamaPath {
    $paths = @(
        (Get-ApplicationPath -Name 'ollama.exe'),
        (Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama.exe'),
        (Join-Path $env:ProgramFiles 'Ollama\ollama.exe')
    )
    foreach ($candidate in $paths) {
        if ($candidate -and (Test-Path -LiteralPath $candidate -PathType Leaf)) {
            return [string]$candidate
        }
    }
    return $null
}

function Get-OllamaStatus {
    $exe = Get-OllamaPath
    $ready = $false
    $version = $null
    $models = @()
    try {
        $versionResult = Invoke-RestMethod -Uri 'http://127.0.0.1:11434/api/version' -TimeoutSec 3
        $tagsResult = Invoke-RestMethod -Uri 'http://127.0.0.1:11434/api/tags' -TimeoutSec 3
        if (-not $versionResult.version -or -not $tagsResult.PSObject.Properties['models']) {
            throw 'Local server did not return an Ollama version and model manifest.'
        }
        $version = [string]$versionResult.version
        $models = @($tagsResult.models | Where-Object { $_ -and $_.name } | ForEach-Object { $_.name })
        $ready = $true
    } catch { }
    [pscustomobject]@{ Executable=$exe; Ready=$ready; Version=$version; Models=$models }
}

function Get-EnvironmentReport {
    param([Parameter(Mandatory=$true)][string]$Python, [switch]$Smoke)
    $arguments = @('-I','-B',$script:Checker,'--requirements',$script:Requirements)
    if ($Smoke) { $arguments += '--smoke' }
    # Python helper emits JSON to stdout. Capture possible import warnings separately.
    $previousPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        $output = & $Python @arguments 2>$null
        $exit = $LASTEXITCODE
    } finally { $ErrorActionPreference = $previousPreference }
    $report = ($output -join "`n") | ConvertFrom-Json
    if ($exit -ne 0 -or $report.error) {
        throw "Environment verification failed: $($report.error)"
    }
    return $report
}

function Get-SetupPlan {
    $venvProbe = Get-PythonProbe -Path $script:VenvPython
    $venvPresent = Test-Path -LiteralPath $script:Venv
    if ($venvPresent -and (-not $venvProbe -or -not $venvProbe.is_venv)) {
        throw "Existing .venv is broken or unsupported. No changes made. Keep it as a backup and ask for help before rebuilding."
    }
    if ($venvProbe -and
        ([System.IO.Path]::GetFullPath($venvProbe.prefix) -ne [System.IO.Path]::GetFullPath($script:Venv))) {
        throw 'Existing virtual environment does not belong to this Lofyn installation. No changes made.'
    }
    $base = $null
    $deps = $null
    if ($venvProbe) {
        $deps = (Get-EnvironmentReport -Python $script:VenvPython).dependencies
    } else {
        $base = Get-BasePython
    }
    $ollama = Get-OllamaStatus
    [pscustomobject]@{
        Venv=$venvProbe
        BasePython=$base
        Dependencies=$deps
        Ollama=$ollama
        NeedPython=(-not $venvProbe -and -not $base)
        NeedVenv=(-not $venvProbe)
        NeedPackages=(-not $venvProbe -or -not $deps.matches)
        NeedOllama=(-not $ollama.Ready -and -not $ollama.Executable)
    }
}

function Show-SetupPlan {
    param($Plan)
    Write-Host ''
    Write-Host '========== LOFYN DEPENDENCY PLAN =========='
    Write-Host "App root: $script:Root"
    if ($Plan.Venv) {
        Write-Host "Python: reuse Lofyn .venv ($($Plan.Venv.version), 64-bit)"
    } elseif ($Plan.BasePython) {
        Write-Host "Python: reuse $($Plan.BasePython.version) at $($Plan.BasePython.executable)"
        Write-Host 'Virtual environment: create isolated .venv'
    } else {
        Write-Host 'Python: install Python 3.12 x64 via WinGet, then create .venv'
    }
    if ($Plan.Dependencies) {
        Write-Host "Pinned dependencies: $($Plan.Dependencies.required_count)"
        Write-Host "Missing packages: $($Plan.Dependencies.missing.Count)"
        Write-Host "Version mismatches: $($Plan.Dependencies.mismatches.Count)"
        foreach ($item in $Plan.Dependencies.missing) {
            Write-Host "  Missing: $($item.name)==$($item.required)"
        }
        foreach ($item in $Plan.Dependencies.mismatches) {
            Write-Host "  Mismatch: $($item.name) installed $($item.installed), required $($item.required)"
        }
    }
    if ($Plan.NeedPackages) { Write-Host 'Dependencies: install pinned requirements inside .venv' }
    else { Write-Host 'Dependencies: reuse existing packages (no download)' }
    if ($Plan.Ollama.Ready) {
        Write-Host "Ollama: reuse running local server ($($Plan.Ollama.Version))"
    } elseif ($Plan.Ollama.Executable) {
        Write-Host 'Ollama: reuse installed executable and start its local server'
    } else {
        Write-Host 'Ollama: install via WinGet and verify local server'
    }
    Write-Host "Installed Ollama models: $($Plan.Ollama.Models -join ', ')"
    Write-Host 'Model downloads: NONE in this step'
    Write-Host '==========================================='
}

function Assert-SetupDiskSpace {
    param($Plan)
    # Conservative estimated reserves: app Python packages, Python runtime,
    # Ollama runtime, and installer temporary space. Sum when sharing a drive.
    $budgets = @{}
    $needs = @()
    if ($Plan.NeedVenv -or $Plan.NeedPackages) {
        $needs += [pscustomobject]@{ Path=$script:Root; GiB=3.0 }
    }
    if ($Plan.NeedPython) { $needs += [pscustomobject]@{ Path=$env:LOCALAPPDATA; GiB=1.0 } }
    if ($Plan.NeedOllama) { $needs += [pscustomobject]@{ Path=$env:LOCALAPPDATA; GiB=5.0 } }
    if ($Plan.NeedPackages -or $Plan.NeedPython -or $Plan.NeedOllama) {
        $needs += [pscustomobject]@{ Path=[System.IO.Path]::GetTempPath(); GiB=2.0 }
    }
    foreach ($entry in $needs) {
        $drive = [System.IO.Path]::GetPathRoot([System.IO.Path]::GetFullPath($entry.Path))
        if (-not $budgets.ContainsKey($drive)) { $budgets[$drive] = 0.0 }
        $budgets[$drive] += $entry.GiB
    }
    foreach ($drive in $budgets.Keys) {
        if ($drive -notmatch '^[A-Za-z]:\\$') { throw "Cannot check free space on $drive." }
        $disk = [System.IO.DriveInfo]::new($drive)
        $free = $disk.AvailableFreeSpace / 1GB
        if ($free -lt $budgets[$drive]) {
            throw ("Insufficient free space on {0}: {1:N2} GiB available; setup estimates at least {2:N2} GiB needed. No dependency downloads started." -f $drive,$free,$budgets[$drive])
        }
    }
}

function Invoke-CheckedCommand {
    param([string]$Executable, [string[]]$Arguments, [string]$Description)
    Write-Host "`n$Description"
    $previousPreference = $ErrorActionPreference
    try {
        # Native tools sometimes write informational or warning lines to stderr.
        $ErrorActionPreference = 'Continue'
        & $Executable @Arguments
        $code = $LASTEXITCODE
    } finally { $ErrorActionPreference = $previousPreference }
    if ($code -ne 0) {
        throw "$Description failed (exit code $code). See setup log. Existing data and models were not deleted."
    }
}

function Update-ProcessPath {
    # Add paths from the current user's and machine's registry; preserve
    # the calling process's existing entries and do not change registry PATH.
    $entries = @(
        ($env:Path -split ';')
        ([Environment]::GetEnvironmentVariable('Path','User') -split ';')
        ([Environment]::GetEnvironmentVariable('Path','Machine') -split ';')
    ) | Where-Object { $_ }
    $env:Path = (@($entries | Select-Object -Unique) -join ';')
}

function Install-WingetPackage {
    param([ValidateSet('Python.Python.3.12','Ollama.Ollama')][string]$Id)
    $winget = Get-ApplicationPath -Name 'winget.exe'
    if (-not $winget) {
        throw 'WinGet is required to install missing prerequisites. Install/update Microsoft App Installer and rerun.'
    }
    Invoke-CheckedCommand -Executable $winget -Arguments @(
        'install','--id',$Id,'--exact','--source','winget','--architecture','x64','--scope','user',
        '--silent','--accept-package-agreements','--accept-source-agreements','--disable-interactivity'
    ) -Description "Installing $Id"
    Update-ProcessPath
}

function Wait-OllamaServer {
    param([int]$Seconds)
    $deadline = [DateTime]::UtcNow.AddSeconds($Seconds)
    do {
        $status = Get-OllamaStatus
        if ($status.Ready) { return $status }
        Start-Sleep -Milliseconds 750
    } while ([DateTime]::UtcNow -lt $deadline)
    return $null
}

function Start-OllamaIfNeeded {
    $status = Get-OllamaStatus
    if ($status.Ready) { return $status }
    # The official installer can start its own server; allow it time first.
    $status = Wait-OllamaServer -Seconds 8
    if ($status) { return $status }
    $exe = Get-OllamaPath
    if (-not $exe) { throw 'Ollama executable could not be located. Restart PowerShell and retry setup.' }

    Write-Host 'Starting a local Ollama server...'
    $stamp = Get-Date -Format 'yyyyMMdd-HHmmss-fff'
    $oldHost = [Environment]::GetEnvironmentVariable('OLLAMA_HOST','Process')
    try {
        $env:OLLAMA_HOST = '127.0.0.1:11434'
        $process = Start-Process -FilePath $exe -ArgumentList 'serve' -WindowStyle Hidden -PassThru `
            -RedirectStandardOutput (Join-Path $script:LogDir "ollama-$stamp.out.log") `
            -RedirectStandardError (Join-Path $script:LogDir "ollama-$stamp.err.log")
    } finally {
        [Environment]::SetEnvironmentVariable('OLLAMA_HOST',$oldHost,'Process')
    }
    $status = Wait-OllamaServer -Seconds 60
    if (-not $status) {
        if ($process -and -not $process.HasExited) {
            # Stop only our failed launch, never an unrelated pre-existing server.
            Stop-Process -Id $process.Id -ErrorAction SilentlyContinue
        }
        throw 'Ollama did not become ready on 127.0.0.1:11434. See Ollama logs in data/setup_logs.'
    }
    return $status
}

function Invoke-DependencySetup {
    param($Plan)

    if ($ExistingOnly -and ($Plan.NeedPython -or $Plan.NeedVenv -or $Plan.NeedPackages -or $Plan.NeedOllama)) {
        throw 'ExistingOnly blocked an installation or package change. No downloads started. Review the dependency plan.'
    }
    Assert-SetupDiskSpace -Plan $Plan

    # Never attempt a partial bootstrap if WinGet is needed but unavailable.
    if (($Plan.NeedPython -or $Plan.NeedOllama) -and -not (Get-ApplicationPath -Name 'winget.exe')) {
        throw 'WinGet not found. Install/update Microsoft App Installer, then rerun.'
    }

    [void](New-Item -ItemType Directory -Path $script:LogDir -Force)
    $logPath = Join-Path $script:LogDir ('setup-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff') + '.log')
    Start-Transcript -Path $logPath | Out-Null
    try {
        if ($Plan.NeedPython) { Install-WingetPackage -Id 'Python.Python.3.12' }
        if ($Plan.NeedVenv) {
            $base = Get-BasePython
            if (-not $base) { throw 'Compatible x64 Python not found. Restart PowerShell and rerun setup.' }
            Invoke-CheckedCommand -Executable $base.executable -Arguments @('-m','venv',$script:Venv) -Description 'Creating Lofyn virtual environment'
        }
        $venvProbe = Get-PythonProbe -Path $script:VenvPython
        if (-not $venvProbe -or -not $venvProbe.is_venv) { throw 'Lofyn virtual environment failed validation.' }

        $depsBefore = (Get-EnvironmentReport -Python $script:VenvPython).dependencies
        if (-not $depsBefore.matches) {
            if ($ExistingOnly) { throw 'ExistingOnly blocked a package download.' }
            Invoke-CheckedCommand -Executable $script:VenvPython -Arguments @(
                '-m','pip','--disable-pip-version-check','install','--no-cache-dir','--prefer-binary','-r',$script:Requirements
            ) -Description 'Installing pinned Lofyn Python dependencies'
        } else { Write-Host 'All pinned Python dependencies already match; no pip installation needed.' }
        Invoke-CheckedCommand -Executable $script:VenvPython -Arguments @(
            '-m','pip','--disable-pip-version-check','check'
        ) -Description 'Checking Python dependency consistency'

        Write-Host 'Checking runtime imports...'
        $report = Get-EnvironmentReport -Python $script:VenvPython -Smoke
        if (-not $report.dependencies.matches) { throw 'Installed package versions do not match requirements.txt.' }
        if (-not $report.smoke.passed) {
            foreach ($failure in $report.smoke.failures) { Write-Host "  $($failure.module): $($failure.error)" }
            throw 'One or more runtime imports failed. See the setup log.'
        }
        Write-Host "PASS: $($report.dependencies.required_count) pinned packages and $($report.smoke.import_count) runtime imports."

        if ($Plan.NeedOllama) { Install-WingetPackage -Id 'Ollama.Ollama' }
        $server = Start-OllamaIfNeeded
        Write-Host "PASS: Ollama $($server.Version) local API is ready."
        Write-Host "Installed models: $($server.Models -join ', ')"
        Write-Host ''
        Write-Host 'ALL DEPENDENCY CHECKS PASSED'
        Write-Host 'No AI models were downloaded or removed in this step.'
        Write-Host "Setup log: $logPath"
    } finally {
        Stop-Transcript | Out-Null
    }
}

try {
    if ($PlanOnly -and $Install) { throw 'Choose either -PlanOnly or -Install.' }
    if ($ExistingOnly -and -not $Install) { throw '-ExistingOnly must be used with -Install.' }
    $architecture = if ($env:PROCESSOR_ARCHITEW6432) { $env:PROCESSOR_ARCHITEW6432 } else { $env:PROCESSOR_ARCHITECTURE }
    if (-not [Environment]::Is64BitOperatingSystem -or $architecture -ne 'AMD64') {
        throw 'This initial installer supports Windows x64 only.'
    }
    foreach ($file in @($script:Checker,$script:Requirements,(Join-Path $script:Root 'backend\api.py'),(Join-Path $script:Root 'frontend\index.html'))) {
        if (-not (Test-Path -LiteralPath $file -PathType Leaf)) {
            throw "Required file not found: $file"
        }
    }

    $plan = Get-SetupPlan
    Show-SetupPlan -Plan $plan
    if ($Install) {
        Invoke-DependencySetup -Plan $plan
    } else {
        Write-Host 'PLAN ONLY: no packages, models or app data changed.'
    }
    exit 0
} catch {
    Write-Host ("SETUP FAILED: " + $_.Exception.Message) -ForegroundColor Red
    exit 1
}
