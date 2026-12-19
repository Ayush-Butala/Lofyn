# Create a per-user Windows desktop and Start Menu shortcut. No installation or downloads.
[CmdletBinding()]
param(
    [switch]$CheckOnly,
    [string]$InstallRoot
)
$ErrorActionPreference = 'Stop'
if ([string]::IsNullOrWhiteSpace($InstallRoot)) {
    $InstallRoot = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
}
$root = [System.IO.Path]::GetFullPath($InstallRoot)
$python = Join-Path $root '.venv\Scripts\python.exe'
$pythonw = Join-Path $root '.venv\Scripts\pythonw.exe'
$launcher = Join-Path $root 'launcher\lofyn_launcher.py'
$icon = Join-Path $root 'frontend\lofyn.ico'
foreach ($path in @($python, $pythonw, $launcher, $icon)) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        throw "Required launcher file missing: $path"
    }
}
& $python -c "import tkinter, uvicorn; t = tkinter.Tcl(); print('Tk:', t.eval('info patchlevel'), '| Uvicorn:', uvicorn.__version__)"
if ($LASTEXITCODE -ne 0) {
    throw 'Launcher runtime verification failed. Run dependency setup first.'
}
& $python $launcher '--check-desktop'
if ($LASTEXITCODE -ne 0) {
    throw 'Native desktop verification failed. Run installer/lofyn_desktop_setup.ps1 -Install.'
}
$desktop = [Environment]::GetFolderPath('DesktopDirectory')
$programs = [Environment]::GetFolderPath('Programs')
if (-not $desktop -or -not $programs) { throw 'Unable to locate user shortcut folders.' }
$paths = @(
    (Join-Path $desktop 'Lofyn.lnk'),
    (Join-Path $programs 'Lofyn.lnk')
)
$arguments = '"' + $launcher + '"'
$shell = New-Object -ComObject WScript.Shell
# Do not overwrite a similarly named shortcut that belongs to another installation.
foreach ($path in $paths) {
    if (Test-Path -LiteralPath $path) {
        $existing = $shell.CreateShortcut($path)
        if ($existing.TargetPath -ne $pythonw -or $existing.Arguments -ne $arguments) {
            throw "A different Lofyn shortcut already exists at $path. Review it before replacing it."
        }
    }
}
if ($CheckOnly) {
    Write-Host 'PASS: Launcher runtime and shortcuts are ready to create. No shortcuts changed.'
    exit 0
}
foreach ($path in $paths) {
    $shortcut = $shell.CreateShortcut($path)
    $shortcut.TargetPath = $pythonw
    $shortcut.Arguments = $arguments
    $shortcut.WorkingDirectory = $root
    $shortcut.IconLocation = "$icon,0"
    $shortcut.Description = 'Open Lofyn - Local AI workspace'
    $shortcut.Save()
    & $python (Join-Path $root 'launcher\windows_branding.py') $path
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to apply the Lofyn application ID to $path."
    }
    Write-Host "Created: $path"
}
Write-Host 'PASS: Lofyn desktop and Start Menu shortcuts created.'
