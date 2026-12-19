# Interactive prerequisite runner. The Inno wizard is hidden while this window
# owns the setup progress. Each stage is a separate, monitored process.
[CmdletBinding()]
param([switch]$Desktop, [switch]$SelfTest)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[System.Windows.Forms.Application]::EnableVisualStyles()

$script:Root = Split-Path -Parent $PSScriptRoot
$script:PowerShell = Join-Path $PSHOME 'powershell.exe'
$script:RunLog = if ($SelfTest) {
    Join-Path ([IO.Path]::GetTempPath()) ('lofyn-progress-test-' + [guid]::NewGuid().ToString('N'))
} else {
    Join-Path $script:Root ('data\setup_logs\installer-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff') + '-' + $PID)
}
[void](New-Item -ItemType Directory -Path $script:RunLog -Force)
$script:Steps = @()
function New-ScriptStage {
    param([string]$Name, [string]$Script, [string]$Extra = '')
    $path = Join-Path $PSScriptRoot $Script
    [pscustomobject]@{
        Name = $Name
        Executable = $script:PowerShell
        Arguments = ('-NoLogo -NoProfile -STA -ExecutionPolicy Bypass -File "' + $path + '" ' + $Extra)
    }
}
if ($SelfTest) {
    # No dependency, model, shortcut or app-data changes; two dummy stages.
    $script:Steps = @(
        [pscustomobject]@{Name='Testing progress and window controls'; Executable=$script:PowerShell; Arguments='-NoProfile -Command "1..12 | ForEach-Object { Write-Output (''Simulated download chunk '' + $_); Start-Sleep -Seconds 1 }"'},
        [pscustomobject]@{Name='Testing completion'; Executable=$script:PowerShell; Arguments='-NoProfile -Command "Write-Output ''Simulation complete''; Start-Sleep -Seconds 2"'}
    )
} else {
    $shortcutExtra = if ($Desktop) { '-Desktop' } else { '' }
    $python = Join-Path $script:Root '.venv\Scripts\python.exe'
    $check = Join-Path $PSScriptRoot 'lofyn_check_environment.py'
    $script:Steps = @(
        (New-ScriptStage 'Installing or checking Python and Ollama' 'lofyn_setup.ps1' '-Install'),
        (New-ScriptStage 'Checking the desktop runtime' 'lofyn_desktop_setup.ps1' '-Install'),
        (New-ScriptStage 'Choose and prepare your AI models' 'lofyn_models.ps1' '-Install -RequireSelection'),
        [pscustomobject]@{Name='Verifying the installed backend'; Executable=$python; Arguments=('-I -B "' + $check + '" --backend')},
        (New-ScriptStage 'Creating Lofyn shortcuts' 'lofyn_release_shortcuts.ps1' $shortcutExtra)
    )
}

$script:Index = -1
$script:Child = $null
$script:ExitCode = 1
$script:Finished = $false
$script:CancelRequested = $false
$script:StdoutPath = ''
$script:StderrPath = ''
$script:StartedAt = Get-Date
$script:StageStartedAt = $script:StartedAt

$form = New-Object System.Windows.Forms.Form
$form.Text = if ($SelfTest) { 'Lofyn setup - simulation' } else { 'Lofyn setup' }
$form.StartPosition = 'CenterScreen'
$form.Size = [System.Drawing.Size]::new(740, 480)
$form.MinimumSize = [System.Drawing.Size]::new(600, 420)
$form.Font = [System.Drawing.Font]::new('Segoe UI', 10)
$form.ShowIcon = $true
$iconPath = Join-Path $script:Root 'frontend\lofyn.ico'
if (Test-Path -LiteralPath $iconPath) {
    try { $form.Icon = [System.Drawing.Icon]::new($iconPath) } catch { }
}

$heading = New-Object System.Windows.Forms.Label
$heading.Text = 'Setting up Lofyn'
$heading.Font = [System.Drawing.Font]::new('Segoe UI', 17, [System.Drawing.FontStyle]::Bold)
$heading.SetBounds(20, 15, 660, 36)
$heading.Anchor = 'Top, Left, Right'
$form.Controls.Add($heading)

$status = New-Object System.Windows.Forms.Label
$status.SetBounds(22, 60, 670, 48)
$status.Anchor = 'Top, Left, Right'
$status.Text = 'Preparing setup...'
$form.Controls.Add($status)

$bar = New-Object System.Windows.Forms.ProgressBar
$bar.SetBounds(24, 110, 674, 24)
$bar.Anchor = 'Top, Left, Right'
$bar.Style = 'Marquee'
$bar.MarqueeAnimationSpeed = 35
$form.Controls.Add($bar)

$elapsed = New-Object System.Windows.Forms.Label
$elapsed.SetBounds(24, 142, 674, 24)
$elapsed.Anchor = 'Top, Left, Right'
$form.Controls.Add($elapsed)

$details = New-Object System.Windows.Forms.TextBox
$details.SetBounds(24, 170, 674, 180)
$details.Anchor = 'Top, Bottom, Left, Right'
$details.Multiline = $true
$details.ReadOnly = $true
$details.ScrollBars = 'Vertical'
$details.WordWrap = $true
$details.Font = [System.Drawing.Font]::new('Consolas', 9)
$form.Controls.Add($details)

$logButton = New-Object System.Windows.Forms.Button
$logButton.Text = 'Open logs'
$logButton.SetBounds(24, 365, 110, 36)
$logButton.Anchor = 'Bottom, Left'
$form.Controls.Add($logButton)
$logButton.Add_Click({ Start-Process -FilePath 'explorer.exe' -ArgumentList ('"' + $script:RunLog + '"') })

$cancel = New-Object System.Windows.Forms.Button
$cancel.Text = 'Cancel after step'
$cancel.SetBounds(538, 365, 160, 36)
$cancel.Anchor = 'Bottom, Right'
$form.Controls.Add($cancel)

$timer = New-Object System.Windows.Forms.Timer
$timer.Interval = 500

function Get-LogTail {
    param([string]$Path)
    if (-not $Path -or -not (Test-Path -LiteralPath $Path)) { return '' }
    $stream = $null
    $reader = $null
    try {
        $stream = [IO.File]::Open($Path, [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]::ReadWrite)
        if ($stream.Length -gt 16384) { [void]$stream.Seek(-16384, [IO.SeekOrigin]::End) }
        $reader = [System.IO.StreamReader]::new($stream, [Console]::OutputEncoding, $true)
        return $reader.ReadToEnd().Trim()
    } catch { return '' } finally {
        if ($reader) { $reader.Dispose() }
        elseif ($stream) { $stream.Dispose() }
    }
}

function Update-Details {
    $out = Get-LogTail $script:StdoutPath
    $err = Get-LogTail $script:StderrPath
    $display = $out
    if ($err) { $display += "`r`n--- Additional output ---`r`n$err" }
    if (-not $display.Trim()) { $display = 'Waiting for output from this step. Some downloads take several minutes.' }
    if ($details.Text -ne $display) {
        $details.Text = $display
        $details.SelectionStart = $details.Text.Length
        $details.ScrollToCaret()
    }
    $seconds = [int]((Get-Date) - $script:StartedAt).TotalSeconds
    $stageSeconds = [int]((Get-Date) - $script:StageStartedAt).TotalSeconds
    $elapsed.Text = "Elapsed: ${seconds}s   |   Current step: ${stageSeconds}s"
}

function Finish-Setup {
    param([int]$Code, [string]$Message)
    $timer.Stop()
    $script:ExitCode = $Code
    $script:Finished = $true
    $bar.MarqueeAnimationSpeed = 0
    $bar.Style = 'Continuous'
    $bar.Maximum = $script:Steps.Count
    $bar.Value = if ($Code -eq 0) { $script:Steps.Count } else { [Math]::Max(0, $script:Index) }
    $status.Text = $Message
    $cancel.Enabled = $true
    $cancel.Text = 'Return to Setup'
    $form.ControlBox = $true
    if ($Code -eq 0) { $form.Close() }
}

function Request-Cancellation {
    if ($script:Finished) { $form.Close(); return }
    if (-not $script:CancelRequested) {
        $script:CancelRequested = $true
        $cancel.Enabled = $false
        $status.Text = 'Cancellation requested. Waiting for the current step to finish safely.'
    }
}

function Start-NextStage {
    if ($script:CancelRequested) {
        Finish-Setup 2 'Setup cancelled. Completed work is retained; rerun Setup to continue.'
        return
    }
    $script:Index++
    if ($script:Index -ge $script:Steps.Count) {
        Finish-Setup 0 'All required setup steps completed.'
        return
    }
    $step = $script:Steps[$script:Index]
    $number = $script:Index + 1
    $script:StageStartedAt = Get-Date
    $status.Text = "Step $number of $($script:Steps.Count): $($step.Name)"
    $details.Text = 'Starting...'
    $script:StdoutPath = Join-Path $script:RunLog ("step-$number-output.log")
    $script:StderrPath = Join-Path $script:RunLog ("step-$number-errors.log")
    if (-not (Test-Path -LiteralPath $step.Executable -PathType Leaf)) {
        Finish-Setup 1 "Required executable not found: $($step.Executable)"
        return
    }
    try {
        $script:Child = Start-Process -FilePath $step.Executable -ArgumentList $step.Arguments `
            -WorkingDirectory $script:Root -WindowStyle Hidden -PassThru `
            -RedirectStandardOutput $script:StdoutPath -RedirectStandardError $script:StderrPath
        $null = $script:Child.Handle
    } catch {
        $details.Text = $_.Exception.Message
        Finish-Setup 1 "Could not start step $number. Open logs for details."
    }
}

$cancel.Add_Click({ Request-Cancellation })
$form.Add_FormClosing({
    param($sender, $eventArgs)
    if (-not $script:Finished) {
        $eventArgs.Cancel = $true
        Request-Cancellation
    }
})
$form.Add_Shown({
    Start-NextStage
    if (-not $script:Finished) { $timer.Start() }
})
$timer.Add_Tick({
    if ($script:Finished -or -not $script:Child) { return }
    Update-Details
    if (-not $script:Child.HasExited) { return }
    $script:Child.WaitForExit()
    $code = $script:Child.ExitCode
    Add-Content -Path (Join-Path $script:RunLog 'stage-results.log') -Value ("Step " + ($script:Index + 1) + " exit code: [" + $code + "]")
    $script:Child.Dispose()
    $script:Child = $null
    Update-Details
    if ($code -ne 0) {
        $number = $script:Index + 1
        if (($code -eq 2) -and ($script:Steps[$script:Index].Name -eq 'Choose and prepare your AI models')) {
            Finish-Setup 2 'Model selection cancelled. Completed work is retained.'
        } else {
            Finish-Setup 1 "Step $number failed (exit $code). Open logs for details."
        }
        return
    }
    Start-NextStage
})

try {
    [void]$form.ShowDialog()
} finally {
    $timer.Stop()
    $timer.Dispose()
    $form.Dispose()
}
exit $script:ExitCode
