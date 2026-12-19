# Lofyn Windows model selection and setup. The Python core is cross-platform.
[CmdletBinding()]
param(
    [switch]$PlanOnly,
    [switch]$Install,
    [switch]$ExistingOnly,
    [switch]$RequireSelection,
    [string]$InstallRoot,
    [string[]]$Models,
    [string]$DefaultModel
)
$ErrorActionPreference = 'Stop'
$script:ModelSetupDir = Split-Path -Parent $MyInvocation.MyCommand.Path
if ([string]::IsNullOrWhiteSpace($InstallRoot)) {
    $InstallRoot = Split-Path -Parent $script:ModelSetupDir
}
$script:ModelSetupRoot = [System.IO.Path]::GetFullPath($InstallRoot)
try {
    if ($PlanOnly -and $Install) { throw 'Choose either -PlanOnly or -Install.' }
    if ($ExistingOnly -and -not $Install) { throw '-ExistingOnly requires -Install.' }
    if ($RequireSelection -and -not $Install) { throw '-RequireSelection requires -Install.' }
    if ($script:ModelSetupRoot -ne [System.IO.Path]::GetFullPath((Split-Path -Parent $script:ModelSetupDir))) {
        throw 'Model setup must run from the installer directory inside its target Lofyn installation.'
    }
    $hardware = Join-Path $script:ModelSetupDir 'lofyn_hardware.ps1'
    $modelScript = Join-Path $script:ModelSetupDir 'lofyn_model_setup.py'
    $python = Join-Path $script:ModelSetupRoot '.venv\Scripts\python.exe'
    foreach ($file in @($hardware,$modelScript,$python)) {
        if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { throw "Required file is missing: $file. Run dependency setup first." }
    }

    # Reuse the verified selector and disk/RAM profile, without running its
    # standalone command-line entry point.
    . $hardware -InstallRoot $script:ModelSetupRoot
    $modelProfile = Get-LofynHardwareProfile -TargetRoot $script:ModelSetupRoot
    if (-not $modelProfile.OllamaReady) { throw 'Ollama is not ready. Run dependency setup first.' }
    if (-not $Models -or $Models.Count -eq 0) {
        $oldFlag = $env:LOFYN_INSTALLER_GUI
        try {
            if ($RequireSelection) { $env:LOFYN_INSTALLER_GUI = '1' }
            $selection = Show-LofynModelSelection -Profile $modelProfile
        } finally {
            $env:LOFYN_INSTALLER_GUI = $oldFlag
        }
        if ($null -eq $selection) {
            Write-Host 'Model selection cancelled. No downloads started.'
            if ($RequireSelection) { exit 2 }
            exit 0
        }
        $Models = @($selection.Models)
        $DefaultModel = $selection.DefaultModel
    }
    if (-not $DefaultModel) { $DefaultModel = $Models[0] }
    $modelDir = $modelProfile.ModelsDisk.Path
    if (-not $modelDir) { $modelDir = Get-LofynModelDirectory }
    $ram = $modelProfile.PhysicalRAMGiB.ToString([System.Globalization.CultureInfo]::InvariantCulture)
    $arguments = @('-I','-B',$modelScript,'--ram-gib',$ram,'--model-dir',$modelDir,'--default',$DefaultModel)
    foreach ($tag in $Models) { $arguments += @('--model',$tag) }
    if ($Install) { $arguments += '--install' }
    if ($ExistingOnly) { $arguments += '--existing-only' }

    # Check the native exit code explicitly. Windows PowerShell 5.1 can turn
    # a native warning written to stderr into a PowerShell error record.
    $priorPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        & $python @arguments
        $code = $LASTEXITCODE
    } finally { $ErrorActionPreference = $priorPreference }
    exit $code
} catch {
    Write-Host ("MODEL SETUP FAILED: " + $_.Exception.Message) -ForegroundColor Red
    exit 1
}
