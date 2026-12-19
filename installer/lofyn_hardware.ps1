# Lofyn Windows hardware and model recommendation helper.
# Compatible with Windows PowerShell 5.1 and PowerShell 7 on Windows.
# No installations or changes to the system are performed by this script.
[CmdletBinding()]
param(
    [switch]$SelfTest,
    [switch]$Json,
    [switch]$SelectModels,
    [string]$InstallRoot
)

$script:LofynInstallerDirectory = Split-Path -Parent $MyInvocation.MyCommand.Path

if ([string]::IsNullOrWhiteSpace($InstallRoot)) {
    $InstallRoot = Split-Path -Parent $script:LofynInstallerDirectory
}

# Shared model catalogue
$script:LofynCatalogPath = Join-Path $script:LofynInstallerDirectory 'model_catalog.json'

function Read-LofynCatalog {
    if (-not (Test-Path -LiteralPath $script:LofynCatalogPath -PathType Leaf)) {
        throw "Missing model_catalog.json beside lofyn_hardware.ps1. Download both files."
    }
    $catalogData = Get-Content -LiteralPath $script:LofynCatalogPath -Raw -Encoding UTF8 |
        ConvertFrom-Json -ErrorAction Stop
    if ($catalogData.SchemaVersion -ne 1 -or -not $catalogData.Embedding -or -not $catalogData.Models) {
        throw 'Unsupported or incomplete model catalogue.'
    }
    return $catalogData
}

function Get-LofynModelCatalog {
    $catalogData = Read-LofynCatalog
    $catalogData.Models
}

function Get-LofynEmbeddingModel {
    $catalogData = Read-LofynCatalog
    $catalogData.Embedding
}

function Get-LofynRecommendation {
    param([Parameter(Mandatory=$true)][double]$MemoryGiB)

    if ($MemoryGiB -le 0 -or [double]::IsNaN($MemoryGiB) -or [double]::IsInfinity($MemoryGiB)) {
        throw 'Detected RAM must be a positive, finite value.'
    }
    $catalog = @(Get-LofynModelCatalog)
    $eligible = @($catalog | Where-Object { $_.MinRamGiB -le $MemoryGiB })
    $general = $eligible | Where-Object { $_.Category -eq 'General' -and $_.Preferred } |
        Sort-Object MinRamGiB -Descending | Select-Object -First 1
    $coding = $eligible | Where-Object { $_.Category -eq 'Coding' -and $_.Preferred } |
        Sort-Object MinRamGiB -Descending | Select-Object -First 1

    $reasoning = $eligible | Where-Object { $_.Category -eq 'Reasoning' -and $_.Preferred } |
        Sort-Object MinRamGiB -Descending | Select-Object -First 1

    $warning = $null
    if ($null -eq $general) {
        $warning = 'Less than about 8 GB usable RAM. No automatic recommendation; Lofyn may be too slow or run out of memory.'
    } elseif ($MemoryGiB -lt 11) {
        $warning = 'Limited RAM: start with one 1.5B chat model. Close other memory-heavy applications.'
    } elseif ($MemoryGiB -ge 23) {
        $warning = 'Larger models can be very slow without a suitable GPU. For speed, try 3B or 7B first.'
    }
    [pscustomobject]@{
        MemoryGiB = $MemoryGiB
        RecommendedGeneral = $general
        RecommendedCoding = $coding
        RecommendedReasoning = $reasoning
        EligibleModels = @($eligible)
        Warning = $warning
    }
}

function Get-LofynModelDirectory {
    # The environment of an already-running Ollama instance may differ.
    $location = [Environment]::GetEnvironmentVariable('OLLAMA_MODELS', 'Process')
    if ([string]::IsNullOrWhiteSpace($location)) {
        $location = [Environment]::GetEnvironmentVariable('OLLAMA_MODELS', 'User')
    }
    if ([string]::IsNullOrWhiteSpace($location)) {
        $location = [Environment]::GetEnvironmentVariable('OLLAMA_MODELS', 'Machine')
    }
    if ([string]::IsNullOrWhiteSpace($location)) {
        $location = Join-Path $env:USERPROFILE '.ollama\models'
    }
    [Environment]::ExpandEnvironmentVariables($location)
}

function Get-LofynDiskInfo {
    param([Parameter(Mandatory=$true)][string]$Path)
    try {
        $fullPath = [System.IO.Path]::GetFullPath($Path)
        $driveRoot = [System.IO.Path]::GetPathRoot($fullPath)
        if ($driveRoot -notmatch '^[A-Za-z]:\\$') {
            throw 'Disk root is not a local Windows drive.'
        }
        $drive = [System.IO.DriveInfo]::new($driveRoot)
        if (-not $drive.IsReady) { throw 'Disk is not ready.' }
        [pscustomobject]@{ Path=$fullPath; Drive=$driveRoot; FreeGiB=[math]::Round($drive.AvailableFreeSpace / 1GB, 2); TotalGiB=[math]::Round($drive.TotalSize / 1GB, 2); Error=$null }
    } catch {
        [pscustomobject]@{ Path=$Path; Drive=$null; FreeGiB=$null; TotalGiB=$null; Error='Could not determine free disk space; verify the storage location manually.' }
    }
}

function Get-LofynHardwareProfile {
    param([Parameter(Mandatory=$true)][string]$TargetRoot)

    $computer = Get-CimInstance -ClassName Win32_ComputerSystem -ErrorAction Stop
    $os = Get-CimInstance -ClassName Win32_OperatingSystem -ErrorAction Stop
    $processors = @(Get-CimInstance -ClassName Win32_Processor -ErrorAction Stop)
    $gpus = @(Get-CimInstance -ClassName Win32_VideoController -ErrorAction SilentlyContinue)
    $ram = [math]::Round([double]$computer.TotalPhysicalMemory / 1GB, 2)
    $freeRam = [math]::Round(([double]$os.FreePhysicalMemory * 1KB) / 1GB, 2)

    $modelDir = Get-LofynModelDirectory
    $catalog = @(Get-LofynModelCatalog)
    $embedding = Get-LofynEmbeddingModel
    $recommendation = Get-LofynRecommendation -MemoryGiB $ram

    $ollamaReady = $false
    $installedModels = @()
    try {
        $tags = Invoke-RestMethod -Uri 'http://127.0.0.1:11434/api/tags' -Method Get -TimeoutSec 3 -ErrorAction Stop
        $installedModels = @($tags.models | Where-Object { $_ -and $_.name } | ForEach-Object { $_.name })
        $ollamaReady = $true
    } catch {
        # Not running or not installed yet. Setup will handle this later.
    }

    $modelRows = @(
        foreach ($item in $catalog) {
            [pscustomobject]@{
                Tag=$item.Tag
                Category=$item.Category
                SizeGB=$item.SizeGB
                MinRamGiB=$item.MinRamGiB
                FitsRamEstimate=($ram -ge $item.MinRamGiB)
                Installed=($installedModels -contains $item.Tag)
                Benchmarked=$item.Benchmarked
                BestFor=$item.BestFor
                OfficialUrl=$item.OfficialUrl
                Notes=$item.Notes
            }
        }
    )
    [pscustomobject]@{
        OS=$os.Caption
        OSVersion=$os.Version
        OS64Bit=[Environment]::Is64BitOperatingSystem
        CPU=($processors | ForEach-Object { $_.Name.Trim() }) -join '; '
        LogicalCPUs=$computer.NumberOfLogicalProcessors
        GPU=($gpus | ForEach-Object { $_.Name }) -join '; '
        PhysicalRAMGiB=$ram
        AvailableRAMGiB=$freeRam
        InstallDisk=(Get-LofynDiskInfo -Path $TargetRoot)
        ModelsDisk=(Get-LofynDiskInfo -Path $modelDir)
        WingetFound=[bool](Get-Command winget.exe -ErrorAction SilentlyContinue)
        PythonFound=[bool](Get-Command python.exe -ErrorAction SilentlyContinue)
        PythonLauncherFound=[bool](Get-Command py.exe -ErrorAction SilentlyContinue)
        OllamaCommandFound=[bool](Get-Command ollama.exe -ErrorAction SilentlyContinue)
        OllamaReady=$ollamaReady
        InstalledModels=@($installedModels)
        EmbeddingModel=$embedding
        EmbeddingInstalled=(($installedModels -contains $embedding.Tag) -or ($installedModels -contains ($embedding.Tag + ':latest')))
        Recommendation=$recommendation
        Catalog=$modelRows
    }
}

function Invoke-LofynHardwareSelfTest {
    $tests = @(
        @{ RAM=4.0; Expected=$null },
        @{ RAM=7.49; Expected=$null },
        @{ RAM=7.5; Expected='qwen2.5:1.5b' },
        @{ RAM=8.0; Expected='qwen2.5:1.5b' },
        @{ RAM=11.0; Expected='qwen2.5:3b' },
        @{ RAM=11.65; Expected='qwen2.5:3b' },
        @{ RAM=15.0; Expected='qwen2.5:7b' },
        @{ RAM=23.0; Expected='qwen2.5:14b' },
        @{ RAM=32.0; Expected='qwen2.5:14b' },
        @{ RAM=60.0; Expected='qwen2.5:32b' },
        @{ RAM=64.0; Expected='qwen2.5:32b' }
    )
    foreach ($test in $tests) {
        $actual = Get-LofynRecommendation -MemoryGiB $test.RAM
        $tag = if ($null -ne $actual.RecommendedGeneral) { $actual.RecommendedGeneral.Tag } else { $null }
        if ($tag -ne $test.Expected) { throw "RAM tier test failed: $($test.RAM) GiB." }
        $expectedCoding = if ($null -ne $test.Expected) { $test.Expected.Replace('qwen2.5:', 'qwen2.5-coder:') } else { $null }
        $codingTag = if ($null -ne $actual.RecommendedCoding) { $actual.RecommendedCoding.Tag } else { $null }
        if ($codingTag -ne $expectedCoding) { throw "Coding tier test failed: $($test.RAM) GiB." }
        Write-Host "PASS: $($test.RAM) GiB -> $tag"
    }
    $invalidRejected = $false
    try { Get-LofynRecommendation -MemoryGiB 0 | Out-Null } catch { $invalidRejected = $true }
    if (-not $invalidRejected) { throw 'Invalid RAM input was accepted.' }
    Write-Host 'PASS: Invalid RAM rejected.'
    $catalog = @(Get-LofynModelCatalog)
    if ($catalog.Count -lt 15 -or @($catalog.Tag | Sort-Object -Unique).Count -ne $catalog.Count) {
        throw 'Catalogue is incomplete or contains duplicate tags.'
    }
    foreach ($entry in $catalog) {
        if ($entry.Tag -notmatch '^[a-z0-9][a-z0-9._-]*:[a-z0-9][a-z0-9._-]*$' -or
            $entry.SizeGB -le 0 -or $entry.MinRamGiB -le 0 -or
            $entry.OfficialUrl -notlike 'https://ollama.com/library/*' -or
            [string]::IsNullOrWhiteSpace($entry.BestFor)) {
            throw "Invalid catalogue entry: $($entry.Tag)"
        }
    }
    Write-Host "PASS: All $($catalog.Count) catalogue entries validated."
    $r = Get-LofynRecommendation -MemoryGiB 11.65
    if ($r.RecommendedReasoning.Tag -ne 'phi4-mini:3.8b') { throw 'Reasoning recommendation mismatch.' }
    if (@($r.EligibleModels | Where-Object { $_.MinRamGiB -gt 11.65 }).Count -ne 0) { throw 'Ineligible model returned.' }
    Write-Host 'PASS: Reasoning recommendation and RAM filtering.'
    $embedding = Get-LofynEmbeddingModel
    if (-not $embedding.Required -or $embedding.Tag -ne 'nomic-embed-text' -or
        @($catalog | Where-Object { $_.Tag -like 'nomic-embed-text*' }).Count -ne 0) {
        throw 'Embedding model is not separated from chat models.'
    }
    Write-Host 'PASS: Required embedding model kept separate.'
    # Selection calculation can be tested with plain objects (no GUI).
    $mockState = [pscustomobject]@{
        List=[pscustomobject]@{ Items=@(
            [pscustomobject]@{ Checked=$true; Tag=[pscustomobject]@{ Tag='qwen2.5:3b'; SizeGB=1.9; Installed=$true } }
            [pscustomobject]@{ Checked=$true; Tag=[pscustomobject]@{ Tag='qwen2.5-coder:3b'; SizeGB=1.9; Installed=$false } }
            [pscustomobject]@{ Checked=$false; Tag=[pscustomobject]@{ Tag='gemma3:1b'; SizeGB=0.806; Installed=$false } }
        ) }
        Profile=[pscustomobject]@{ EmbeddingInstalled=$false; EmbeddingModel=$embedding }
        Default=[pscustomobject]@{ SelectedItem='qwen2.5:3b' }
    }
    $selection = Get-LofynSelectedModels -State $mockState
    if ($selection.Models.Count -ne 2 -or $selection.EstimatedDownloadGB -ne 2.174 -or
        $selection.DefaultModel -ne 'qwen2.5:3b' -or -not $selection.EmbeddingDownloadRequired) {
        throw 'Model selection or download calculation failed.'
    }
    Write-Host 'PASS: Multiple models selected, installed model skipped, embedding included.'
    $mockState.Profile.EmbeddingInstalled = $true
    $selection = Get-LofynSelectedModels -State $mockState
    if ($selection.EstimatedDownloadGB -ne 1.9 -or $selection.EmbeddingDownloadRequired) {
        throw 'Installed embedding was incorrectly counted as a new download.'
    }
    Write-Host 'PASS: Installed embedding skipped.'
    Write-Host 'ALL 17 HARDWARE AND CATALOGUE TESTS PASSED'
}

# The installer will reuse this read-only selection dialog.
function Get-LofynSelectedModels {
    param([Parameter(Mandatory=$true)]$State)

    $chosen = @(
        foreach ($listItem in $State.List.Items) {
            if ($listItem.Checked) { $listItem.Tag }
        }
    )
    $extraGB = 0.0
    foreach ($model in $chosen) {
        if (-not $model.Installed) { $extraGB += [double]$model.SizeGB }
    }
    if (-not $State.Profile.EmbeddingInstalled) {
        $extraGB += [double]$State.Profile.EmbeddingModel.SizeGB
    }

    [pscustomobject]@{
        Models=@($chosen | ForEach-Object { $_.Tag })
        DefaultModel=$(if ($State.Default.SelectedItem) { [string]$State.Default.SelectedItem } else { $null })
        EstimatedDownloadGB=[math]::Round($extraGB,3)
        EmbeddingModel=$State.Profile.EmbeddingModel.Tag
        EmbeddingDownloadRequired=(-not $State.Profile.EmbeddingInstalled)
    }
}

function Update-LofynModelDialog {
    param([Parameter(Mandatory=$true)]$State)

    $previousDefault = $State.Default.SelectedItem
    $selection = Get-LofynSelectedModels -State $State
    $State.Default.Items.Clear()
    foreach ($tagName in $selection.Models) {
        [void]$State.Default.Items.Add($tagName)
    }
    if ($previousDefault -and $State.Default.Items.Contains($previousDefault)) {
        $State.Default.SelectedItem = $previousDefault
    } elseif ($State.Recommended -and $State.Default.Items.Contains($State.Recommended)) {
        $State.Default.SelectedItem = $State.Recommended
    } elseif ($State.Default.Items.Count -gt 0) {
        $State.Default.SelectedIndex = 0
    }

    $State.Confirm.Enabled = ($selection.Models.Count -gt 0)
    $embeddingText = if ($State.Profile.EmbeddingInstalled) { 'already installed' } else { 'required download: 0.274 GB' }
    $disk = $State.Profile.ModelsDisk.FreeGiB
    $diskText = if ($null -ne $disk) { "$disk GiB available on model disk (estimated)" } else { 'Model disk space unknown' }
    $State.Status.Text = ("{0} chat model(s) selected | Approx. {1:N3} GB new model downloads | {2}" -f
        $selection.Models.Count, $selection.EstimatedDownloadGB, $diskText) +
        "`r`nnomic-embed-text: $embeddingText. Downloads happen only after selection is confirmed in install mode."
}

function Show-LofynModelSelection {
    param([Parameter(Mandatory=$true)]$Profile)

    Add-Type -AssemblyName System.Windows.Forms
    Add-Type -AssemblyName System.Drawing
    [System.Windows.Forms.Application]::EnableVisualStyles()

    $form = New-Object System.Windows.Forms.Form
    $form.Text = 'Lofyn - Choose AI models'
    $form.StartPosition = 'CenterScreen'
    if ($env:LOFYN_INSTALLER_GUI -eq '1') { $form.TopMost = $true }
    $form.Size = [System.Drawing.Size]::new(1050, 650)
    $form.MinimumSize = [System.Drawing.Size]::new(780, 490)
    $form.AutoScaleMode = 'Dpi'
    $form.Font = [System.Drawing.Font]::new('Segoe UI', 9)

    try {
        $layout = New-Object System.Windows.Forms.TableLayoutPanel
        $layout.Dock = 'Fill'
        $layout.Padding = [System.Windows.Forms.Padding]::new(14)
        $layout.ColumnCount = 1
        $layout.RowCount = 4
        [void]$layout.ColumnStyles.Add(([System.Windows.Forms.ColumnStyle]::new([System.Windows.Forms.SizeType]::Percent, 100)))
        [void]$layout.RowStyles.Add(([System.Windows.Forms.RowStyle]::new([System.Windows.Forms.SizeType]::Absolute, 82)))
        [void]$layout.RowStyles.Add(([System.Windows.Forms.RowStyle]::new([System.Windows.Forms.SizeType]::Percent, 100)))
        [void]$layout.RowStyles.Add(([System.Windows.Forms.RowStyle]::new([System.Windows.Forms.SizeType]::Absolute, 65)))
        [void]$layout.RowStyles.Add(([System.Windows.Forms.RowStyle]::new([System.Windows.Forms.SizeType]::Absolute, 50)))
        $form.Controls.Add($layout)

        $intro = New-Object System.Windows.Forms.Label
        $intro.Dock = 'Fill'
        $intro.Text = ("Your PC: {0} GiB RAM | {1}`r`nChoose one or more AI models. Only models estimated to fit your RAM, or already installed catalogue models, appear here.`r`nRAM guidance is approximate. Only Qwen 2.5 3B is benchmarked in Lofyn; others are suggested options." -f $Profile.PhysicalRAMGiB, $Profile.CPU)
        $layout.Controls.Add($intro, 0, 0)

        $list = New-Object System.Windows.Forms.ListView
        $list.Dock = 'Fill'
        $list.View = 'Details'
        $list.CheckBoxes = $true
        $list.FullRowSelect = $true
        $list.MultiSelect = $false
        $list.HideSelection = $false
        $list.ShowItemToolTips = $true
        [void]$list.Columns.Add('Model', 205)
        [void]$list.Columns.Add('Purpose', 320)
        [void]$list.Columns.Add('Download', 90)
        [void]$list.Columns.Add('RAM (GiB)', 90)
        [void]$list.Columns.Add('Status', 180)
        $layout.Controls.Add($list, 0, 1)

        $recommended = $null
        if ($Profile.Recommendation.RecommendedGeneral) {
            $recommended = $Profile.Recommendation.RecommendedGeneral.Tag
        }
        $priorityTags = @(
            foreach ($pick in @($Profile.Recommendation.RecommendedGeneral, $Profile.Recommendation.RecommendedCoding, $Profile.Recommendation.RecommendedReasoning)) {
                if ($pick) { $pick.Tag }
            }
        )
        $list.BeginUpdate()
        try {
            $visibleRows = @($Profile.Catalog | Where-Object { $_.FitsRamEstimate -or $_.Installed } |
                Sort-Object @{ Expression={ if ($priorityTags -contains $_.Tag) { 0 } else { 1 } } }, Category, SizeGB)
            foreach ($row in $visibleRows) {
                $item = [System.Windows.Forms.ListViewItem]::new([string]$row.Tag)
                $item.Tag = $row
                $item.ToolTipText = $row.Notes
                [void]$item.SubItems.Add([string]$row.BestFor)
                [void]$item.SubItems.Add(('{0:N3} GB' -f $row.SizeGB))
                [void]$item.SubItems.Add([string]$row.MinRamGiB)
                $labels = @()
                if ($row.Installed) { $labels += 'Installed' }
                if ($priorityTags -contains $row.Tag) { $labels += 'Recommended' }
                if (-not $row.FitsRamEstimate) { $labels += 'Low RAM' }
                if ($row.Benchmarked) { $labels += 'Benchmarked' }
                if ($labels.Count -eq 0) { $labels += 'Suggested' }
                [void]$item.SubItems.Add(($labels -join ' / '))
                [void]$list.Items.Add($item)
                if ($row.Tag -eq $recommended) { $item.Checked = $true }
            }
        } finally {
            $list.EndUpdate()
        }

        $status = New-Object System.Windows.Forms.Label
        $status.Dock = 'Fill'
        $status.Padding = [System.Windows.Forms.Padding]::new(0, 8, 0, 0)
        $layout.Controls.Add($status, 0, 2)

        $buttons = New-Object System.Windows.Forms.FlowLayoutPanel
        $buttons.Dock = 'Fill'
        $buttons.WrapContents = $true
        $buttons.FlowDirection = 'LeftToRight'
        $layout.Controls.Add($buttons, 0, 3)

        $defaultLabel = New-Object System.Windows.Forms.Label
        $defaultLabel.Text = 'Default model:'
        $defaultLabel.AutoSize = $true
        $defaultLabel.Margin = [System.Windows.Forms.Padding]::new(0, 7, 4, 0)
        $buttons.Controls.Add($defaultLabel)
        $default = New-Object System.Windows.Forms.ComboBox
        $default.Width = 195
        $default.DropDownStyle = 'DropDownList'
        $buttons.Controls.Add($default)

        $details = New-Object System.Windows.Forms.Button
        $details.Text = 'Official model page'
        $details.AutoSize = $true
        $details.Enabled = $false
        $buttons.Controls.Add($details)

        $confirm = New-Object System.Windows.Forms.Button
        $confirm.Text = 'Confirm selection'
        $confirm.AutoSize = $true
        $confirm.DialogResult = 'OK'
        $buttons.Controls.Add($confirm)

        $cancel = New-Object System.Windows.Forms.Button
        $cancel.Text = 'Cancel'
        $cancel.AutoSize = $true
        $cancel.DialogResult = 'Cancel'
        $buttons.Controls.Add($cancel)
        $form.AcceptButton = $confirm
        $form.CancelButton = $cancel

        # UI controls share one explicit state object rather than relying on
        # dynamically scoped event-handler variables.
        $form.Tag = [pscustomobject]@{
            Profile=$Profile; List=$list; Default=$default; Details=$details;
            Status=$status; Confirm=$confirm; Recommended=$recommended
        }
        $list.Add_ItemChecked({
            param($sender, $eventArgs)
            $owner = $sender.FindForm()
            if ($owner -and $owner.Tag) {
                Update-LofynModelDialog -State $owner.Tag
            }
        })
        $list.Add_SelectedIndexChanged({
            param($sender, $eventArgs)
            $owner = $sender.FindForm()
            if ($owner -and $owner.Tag) {
                $owner.Tag.Details.Enabled = ($sender.SelectedItems.Count -eq 1)
            }
        })
        $details.Add_Click({
            param($sender, $eventArgs)
            $state = $sender.FindForm().Tag
            if ($state.List.SelectedItems.Count -eq 1) {
                $url = [string]$state.List.SelectedItems[0].Tag.OfficialUrl
                if ($url -match '^https://ollama\.com/library/[a-z0-9._-]+$') {
                    try { Start-Process -FilePath $url -ErrorAction Stop }
                    catch { [void][System.Windows.Forms.MessageBox]::Show('Unable to open the model page in your browser.', 'Lofyn') }
                }
            }
        })
        Update-LofynModelDialog -State $form.Tag
        if ($list.Items.Count -eq 0) {
            $intro.Text = 'No catalogue models are recommended for your detected RAM. Check system memory or install Lofyn on a more capable computer.'
        }

        if ($form.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) {
            $result = Get-LofynSelectedModels -State $form.Tag
            if ($result.Models.Count -gt 0 -and $result.Models -contains $result.DefaultModel) {
                return $result
            }
        }
        return $null
    } finally {
        $form.Dispose()
    }
}

# Dot-sourcing this file makes its functions available to the future installer.
# Running it normally prints a read-only profile or executes the self-test.
if ($MyInvocation.InvocationName -ne '.') {
    $ErrorActionPreference = 'Stop'
    if ($SelfTest) {
        Invoke-LofynHardwareSelfTest
    } else {
        $profileResult = Get-LofynHardwareProfile -TargetRoot $InstallRoot
        if ($SelectModels) {
            $selection = Show-LofynModelSelection -Profile $profileResult
            if ($null -eq $selection) { Write-Host 'Model selection cancelled.' }
            else { $selection | ConvertTo-Json -Depth 5 }
        } elseif ($Json) {
            $profileResult | ConvertTo-Json -Depth 8
        } else {
            Write-Host '========== LOFYN HARDWARE CHECK =========='
            Write-Host "Windows: $($profileResult.OS) ($($profileResult.OSVersion))"
            Write-Host "64-bit: $($profileResult.OS64Bit)"
            Write-Host "CPU: $($profileResult.CPU)"
            Write-Host "Logical CPUs: $($profileResult.LogicalCPUs)"
            Write-Host "GPU: $($profileResult.GPU)"
            Write-Host "Physical RAM: $($profileResult.PhysicalRAMGiB) GiB"
            Write-Host "Available RAM now: $($profileResult.AvailableRAMGiB) GiB"
            Write-Host "App disk: $($profileResult.InstallDisk.Path)"
            Write-Host "App disk free: $($profileResult.InstallDisk.FreeGiB) GiB"
            Write-Host "Model disk (estimated): $($profileResult.ModelsDisk.Path)"
            Write-Host "Model disk free: $($profileResult.ModelsDisk.FreeGiB) GiB"
            if ($profileResult.InstallDisk.Error) { Write-Warning $profileResult.InstallDisk.Error }
            if ($profileResult.ModelsDisk.Error) { Write-Warning $profileResult.ModelsDisk.Error }
            Write-Host "WinGet found: $($profileResult.WingetFound)"
            Write-Host "Python command found (version not checked): $($profileResult.PythonFound)"
            Write-Host "Python launcher found: $($profileResult.PythonLauncherFound)"
            Write-Host "Ollama command found: $($profileResult.OllamaCommandFound)"
            Write-Host "Ollama server ready: $($profileResult.OllamaReady)"
            Write-Host "Installed models: $($profileResult.InstalledModels -join ', ')"
            Write-Host "Required embedding model installed: $($profileResult.EmbeddingInstalled)"
            Write-Host ''
            Write-Host '========== MODEL RECOMMENDATIONS =========='
            if ($null -ne $profileResult.Recommendation.RecommendedGeneral) {
                Write-Host "General chat: $($profileResult.Recommendation.RecommendedGeneral.Tag)"
                Write-Host "Optional coding: $($profileResult.Recommendation.RecommendedCoding.Tag)"
                Write-Host "Optional reasoning: $($profileResult.Recommendation.RecommendedReasoning.Tag)"
            } else {
                Write-Host 'No automatic chat model recommendation.'
            }
            Write-Host "Required for RAG: $($profileResult.EmbeddingModel.Tag) (~$($profileResult.EmbeddingModel.SizeGB) GB)"
            if ($profileResult.Recommendation.Warning) { Write-Warning $profileResult.Recommendation.Warning }
            $profileResult.Catalog | Format-Table Tag, Category, SizeGB, MinRamGiB, FitsRamEstimate, Installed -AutoSize
            Write-Host 'Sizes are approximate downloads. RAM estimates allow for OS/app overhead, not GPU-specific guarantees.'
            Write-Host 'Installed models do not need to be downloaded again.'
            Write-Host 'Only qwen2.5:3b has our recorded release benchmarks. Other recommendations are estimates.'
        }
    }
}
