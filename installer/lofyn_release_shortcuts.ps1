# Installer-owned shortcuts; never remove or replace another installation's link.
[CmdletBinding()]
param(
    [switch]$Desktop,
    [switch]$Remove,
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
$branding = Join-Path $root 'launcher\windows_branding.py'
$icon = Join-Path $root 'frontend\lofyn.ico'
$arguments = '"' + $launcher + '"'
$desktopDir = [Environment]::GetFolderPath('DesktopDirectory')
$programs = [Environment]::GetFolderPath('Programs')
if (-not $programs -or -not $desktopDir) { throw 'Windows shortcut folders not available.' }
$startFolder = Join-Path $programs 'Lofyn'
$startLink = Join-Path $startFolder 'Lofyn.lnk'
$desktopLink = Join-Path $desktopDir 'Lofyn.lnk'
$shell = New-Object -ComObject WScript.Shell

function Test-OwnedLink {
    param([string]$Path)
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { return $false }
    $link = $shell.CreateShortcut($Path)
    return ($link.TargetPath -eq $pythonw -and $link.Arguments -eq $arguments)
}

try {
    if ($Remove) {
        foreach ($path in @($startLink, $desktopLink)) {
            if (Test-OwnedLink -Path $path) {
                Remove-Item -LiteralPath $path
                Write-Host "Removed own shortcut: $path"
            }
        }
        if ((Test-Path -LiteralPath $startFolder -PathType Container) -and
            -not @(Get-ChildItem -LiteralPath $startFolder -Force).Count) {
            Remove-Item -LiteralPath $startFolder
        }
        exit 0
    }

    foreach ($file in @($python,$pythonw,$launcher,$branding,$icon)) {
        if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { throw "Missing launcher file: $file" }
    }
    & $python $launcher '--check-desktop'
    if ($LASTEXITCODE -ne 0) { throw 'Desktop runtime verification failed.' }

    # A different development or previous install may have a shortcut on
    # the desktop. Leave it alone. The distinct Start Menu link is required.
    if ((Test-Path -LiteralPath $startLink) -and -not (Test-OwnedLink -Path $startLink)) {
        throw "A different Lofyn shortcut is already present: $startLink. Review it before retrying."
    }
    $links = @($startLink)
    if ($Desktop) {
        if ((Test-Path -LiteralPath $desktopLink) -and -not (Test-OwnedLink -Path $desktopLink)) {
            Write-Host 'Existing desktop shortcut belongs to another installation. Kept unchanged. Open installed Lofyn from its Start Menu folder.'
        } else {
            $links += $desktopLink
        }
    }
    [void](New-Item -Path $startFolder -ItemType Directory -Force)
    foreach ($path in $links) {
        $link = $shell.CreateShortcut($path)
        $link.TargetPath = $pythonw
        $link.Arguments = $arguments
        $link.WorkingDirectory = $root
        $link.Description = 'Open Lofyn - Local AI workspace'
        $link.IconLocation = "$icon,0"
        $link.Save()
        & $python $branding $path
        if ($LASTEXITCODE -ne 0) { throw "Unable to set the application identity on $path." }
        Write-Host "Created: $path"
    }
    Write-Host 'ALL RELEASE SHORTCUT CHECKS PASSED'
    exit 0
} catch {
    Write-Host ("SHORTCUT SETUP FAILED: " + $_.Exception.Message) -ForegroundColor Red
    exit 1
}
