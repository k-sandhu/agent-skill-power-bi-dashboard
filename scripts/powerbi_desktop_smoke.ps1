param(
    [Parameter(Mandatory = $true)]
    [string]$ReportPath,

    [string]$OutputDir,

    [int]$TimeoutSeconds = 120,

    [switch]$Refresh,

    [switch]$CloseWhenDone
)

$ErrorActionPreference = "Stop"

function Resolve-PowerBIDesktop {
    $commands = @("PBIDesktop.exe", "PBIDesktop")
    foreach ($command in $commands) {
        $found = Get-Command $command -ErrorAction SilentlyContinue
        if ($found -and $found.Source) {
            return $found.Source
        }
    }

    $appx = Get-AppxPackage -Name "Microsoft.MicrosoftPowerBIDesktop" -ErrorAction SilentlyContinue |
        Sort-Object Version -Descending |
        Select-Object -First 1
    if ($appx) {
        $candidate = Join-Path $appx.InstallLocation "bin\PBIDesktop.exe"
        if (Test-Path $candidate) {
            return $candidate
        }
    }

    $commonPaths = @(
        "$env:ProgramFiles\Microsoft Power BI Desktop\bin\PBIDesktop.exe",
        "${env:ProgramFiles(x86)}\Microsoft Power BI Desktop\bin\PBIDesktop.exe"
    )
    foreach ($candidate in $commonPaths) {
        if ($candidate -and (Test-Path $candidate)) {
            return $candidate
        }
    }

    throw "Power BI Desktop was not found."
}

function Get-PowerBILogRoots {
    $roots = New-Object System.Collections.Generic.List[string]
    $candidates = @(
        "$env:LOCALAPPDATA\Microsoft\Power BI Desktop\Traces",
        "$env:LOCALAPPDATA\Microsoft\Power BI Desktop\FrownSnapShot",
        "$env:LOCALAPPDATA\Microsoft\Power BI Desktop\AnalysisServicesWorkspaces",
        "$env:LOCALAPPDATA\Microsoft\Power BI Desktop Store App\Traces",
        "$env:LOCALAPPDATA\Microsoft\Power BI Desktop Store App\FrownSnapShot",
        "$env:LOCALAPPDATA\Microsoft\Power BI Desktop Store App\AnalysisServicesWorkspaces",
        "$env:LOCALAPPDATA\Packages\Microsoft.MicrosoftPowerBIDesktop_8wekyb3d8bbwe\LocalCache\Local\Microsoft\Power BI Desktop Store App\Traces",
        "$env:LOCALAPPDATA\Packages\Microsoft.MicrosoftPowerBIDesktop_8wekyb3d8bbwe\LocalCache\Local\Microsoft\Power BI Desktop Store App\FrownSnapShot",
        "$env:LOCALAPPDATA\Packages\Microsoft.MicrosoftPowerBIDesktop_8wekyb3d8bbwe\LocalCache\Local\Microsoft\Power BI Desktop Store App\AnalysisServicesWorkspaces"
    )

    foreach ($candidate in $candidates) {
        if ($candidate -and (Test-Path $candidate)) {
            $roots.Add((Resolve-Path $candidate).Path) | Out-Null
        }
    }
    return $roots
}

function Get-RecentPowerBILogFindings {
    param(
        [DateTime]$Since,
        [string[]]$Roots
    )

    $patterns = @(
        "error",
        "exception",
        "failed",
        "unsupported property",
        "cannot read properties",
        "couldn't load",
        "could not load",
        "unable to open",
        "frown",
        "mashup"
    )
    $regex = [regex]::new(($patterns | ForEach-Object { [regex]::Escape($_) }) -join "|", [System.Text.RegularExpressions.RegexOptions]::IgnoreCase)
    $findings = New-Object System.Collections.Generic.List[object]

    foreach ($root in $Roots) {
        if (-not (Test-Path $root)) {
            continue
        }
        $files = Get-ChildItem -Path $root -Recurse -File -ErrorAction SilentlyContinue |
            Where-Object { $_.LastWriteTime -ge $Since -and $_.Length -lt 20000000 } |
            Sort-Object LastWriteTime -Descending |
            Select-Object -First 80
        foreach ($file in $files) {
            $lineNumber = 0
            try {
                Get-Content -LiteralPath $file.FullName -ErrorAction Stop | ForEach-Object {
                    $lineNumber += 1
                    if ($regex.IsMatch($_)) {
                        $findings.Add([pscustomobject]@{
                            file = $file.FullName
                            line = $lineNumber
                            text = $_.Trim()
                        }) | Out-Null
                    }
                }
            } catch {
                $findings.Add([pscustomobject]@{
                    file = $file.FullName
                    line = $null
                    text = "Could not read log file: $($_.Exception.Message)"
                }) | Out-Null
            }
        }
    }

    return $findings | Select-Object -First 200
}

function Get-WindowText {
    param([System.Diagnostics.Process]$Process)

    if (-not $Process.MainWindowHandle -or $Process.MainWindowHandle -eq [IntPtr]::Zero) {
        return @()
    }

    Add-Type -AssemblyName UIAutomationClient
    Add-Type -AssemblyName UIAutomationTypes
    $root = [System.Windows.Automation.AutomationElement]::FromHandle($Process.MainWindowHandle)
    if (-not $root) {
        return @()
    }

    $texts = New-Object System.Collections.Generic.List[string]
    $condition = [System.Windows.Automation.Condition]::TrueCondition
    $elements = $root.FindAll([System.Windows.Automation.TreeScope]::Subtree, $condition)
    foreach ($element in $elements) {
        $name = $element.Current.Name
        if ($name -and $name.Trim()) {
            $texts.Add($name.Trim()) | Out-Null
        }
    }
    return $texts | Select-Object -Unique
}

function Set-ProcessForeground {
    param([System.Diagnostics.Process]$Process)

    if (-not $Process.MainWindowHandle -or $Process.MainWindowHandle -eq [IntPtr]::Zero) {
        return
    }

    if (-not ("WindowFocus" -as [type])) {
        Add-Type @"
using System;
using System.Runtime.InteropServices;
public static class WindowFocus {
    [DllImport("user32.dll")]
    public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")]
    public static extern bool ShowWindowAsync(IntPtr hWnd, int nCmdShow);
}
"@
    }
    [WindowFocus]::ShowWindowAsync($Process.MainWindowHandle, 9) | Out-Null
    [WindowFocus]::SetForegroundWindow($Process.MainWindowHandle) | Out-Null
    Start-Sleep -Milliseconds 300
}

function Invoke-PowerBIRefreshShortcut {
    param([System.Diagnostics.Process]$Process)

    Set-ProcessForeground -Process $Process
    Add-Type -AssemblyName System.Windows.Forms
    [System.Windows.Forms.SendKeys]::SendWait("%h")
    Start-Sleep -Milliseconds 500
    [System.Windows.Forms.SendKeys]::SendWait("r")
}

function Save-Screenshot {
    param([string]$Path)

    Add-Type -AssemblyName System.Windows.Forms
    Add-Type -AssemblyName System.Drawing
    $bounds = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
    $bitmap = New-Object System.Drawing.Bitmap $bounds.Width, $bounds.Height
    $graphics = [System.Drawing.Graphics]::FromImage($bitmap)
    try {
        $graphics.CopyFromScreen($bounds.Location, [System.Drawing.Point]::Empty, $bounds.Size)
        $bitmap.Save($Path, [System.Drawing.Imaging.ImageFormat]::Png)
    } finally {
        $graphics.Dispose()
        $bitmap.Dispose()
    }
}

function Save-WindowScreenshot {
    param(
        [System.Diagnostics.Process]$Process,
        [string]$Path
    )

    if (-not $Process.MainWindowHandle -or $Process.MainWindowHandle -eq [IntPtr]::Zero) {
        Save-Screenshot -Path $Path
        return "screen_fallback_no_window"
    }

    Add-Type -AssemblyName System.Drawing
    if (-not ("WindowCapture" -as [type])) {
        Add-Type @"
using System;
using System.Runtime.InteropServices;

public static class WindowCapture {
    [StructLayout(LayoutKind.Sequential)]
    public struct RECT {
        public int Left;
        public int Top;
        public int Right;
        public int Bottom;
    }

    [DllImport("user32.dll")]
    public static extern bool GetWindowRect(IntPtr hWnd, out RECT lpRect);

    [DllImport("user32.dll")]
    public static extern bool PrintWindow(IntPtr hwnd, IntPtr hdcBlt, uint nFlags);
}
"@
    }

    $rect = New-Object WindowCapture+RECT
    if (-not [WindowCapture]::GetWindowRect($Process.MainWindowHandle, [ref]$rect)) {
        Save-Screenshot -Path $Path
        return "screen_fallback_get_window_rect_failed"
    }

    $width = $rect.Right - $rect.Left
    $height = $rect.Bottom - $rect.Top
    if ($width -le 0 -or $height -le 0) {
        Save-Screenshot -Path $Path
        return "screen_fallback_empty_window"
    }

    $bitmap = New-Object System.Drawing.Bitmap $width, $height
    $graphics = [System.Drawing.Graphics]::FromImage($bitmap)
    $hdc = $graphics.GetHdc()
    $printed = $false
    try {
        $printed = [WindowCapture]::PrintWindow($Process.MainWindowHandle, $hdc, 2)
    } finally {
        $graphics.ReleaseHdc($hdc)
        $graphics.Dispose()
    }

    try {
        if ($printed) {
            $bitmap.Save($Path, [System.Drawing.Imaging.ImageFormat]::Png)
            return "window_print"
        }
    } finally {
        $bitmap.Dispose()
    }

    Save-Screenshot -Path $Path
    return "screen_fallback_print_window_failed"
}

$resolvedReport = Resolve-Path -LiteralPath $ReportPath
$reportItem = Get-Item -LiteralPath $resolvedReport.Path
if ($reportItem.PSIsContainer) {
    throw "ReportPath must point to a .pbip, .pbir, or .pbix file, not a directory."
}
if ($reportItem.Extension -notin @(".pbip", ".pbir", ".pbix")) {
    throw "Unsupported report file type '$($reportItem.Extension)'. Expected .pbip, .pbir, or .pbix."
}

if (-not $OutputDir) {
    $OutputDir = Join-Path $reportItem.DirectoryName "validation"
}
New-Item -ItemType Directory -Path $OutputDir -Force | Out-Null

$startedAt = Get-Date
$desktopPath = Resolve-PowerBIDesktop
$logRoots = @(Get-PowerBILogRoots)
$process = $null
$windowText = @()
$uiFindings = @()
$screenshotMethod = "not_attempted"
$status = "UNKNOWN"
$blockingPatterns = @(
    "unable to open",
    "unsupported property",
    "cannot read properties",
    "couldn't load",
    "could not load",
    "something went wrong",
    "error loading",
    "refresh failed",
    "query contains errors",
    "OLE DB or ODBC error"
)
$blockingRegex = [regex]::new(($blockingPatterns | ForEach-Object { [regex]::Escape($_) }) -join "|", [System.Text.RegularExpressions.RegexOptions]::IgnoreCase)

try {
    $process = Start-Process -FilePath $desktopPath -ArgumentList "`"$($resolvedReport.Path)`"" -PassThru
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    $sawWindow = $false
    $projectTitleSeen = $false
    $projectBaseName = [System.IO.Path]::GetFileNameWithoutExtension($reportItem.Name)

    # A fresh Power BI Desktop window titles itself "Untitled" and already exposes
    # "Report view"/"Data view" UI elements while the project is still hydrating, so
    # neither proves the report loaded. Only the window title binding to the project
    # name does. Wait for that title (or an error) until the deadline.
    while ((Get-Date) -lt $deadline) {
        Start-Sleep -Seconds 2
        $process.Refresh()
        if ($process.HasExited) {
            break
        }
        if ($process.MainWindowHandle -and $process.MainWindowHandle -ne [IntPtr]::Zero) {
            $sawWindow = $true
            $windowTitle = $process.MainWindowTitle
            $windowText = @(Get-WindowText -Process $process)
            $matched = $windowText | Where-Object { $blockingRegex.IsMatch($_) }
            if ($matched) {
                $uiFindings = @($matched)
                break
            }
            if ($windowTitle -match [regex]::Escape($projectBaseName)) {
                $projectTitleSeen = $true
                # Give the canvas a moment to paint, then rescan once for errors
                # that only surface after the report hydrates.
                Start-Sleep -Seconds 5
                $windowText = @(Get-WindowText -Process $process)
                $matched = $windowText | Where-Object { $blockingRegex.IsMatch($_) }
                if ($matched) {
                    $uiFindings = @($matched)
                }
                break
            }
        }
    }

    if ($Refresh -and $process -and -not $process.HasExited -and $sawWindow -and -not $uiFindings) {
        Invoke-PowerBIRefreshShortcut -Process $process
        $refreshDeadline = (Get-Date).AddSeconds($TimeoutSeconds)
        while ((Get-Date) -lt $refreshDeadline) {
            Start-Sleep -Seconds 3
            $process.Refresh()
            if ($process.HasExited) {
                break
            }
            $windowText = @(Get-WindowText -Process $process)
            $matched = $windowText | Where-Object { $blockingRegex.IsMatch($_) }
            if ($matched) {
                $uiFindings = @($matched)
                break
            }
            $refreshIndicators = $windowText | Where-Object { $_ -match "refresh|working on it|evaluating|loading" }
            if (-not $refreshIndicators) {
                break
            }
        }
    }

    $screenshotPath = Join-Path $OutputDir "powerbi_desktop_smoke.png"
    if ($process -and -not $process.HasExited) {
        Set-ProcessForeground -Process $process
        $screenshotMethod = Save-WindowScreenshot -Process $process -Path $screenshotPath
    } else {
        Save-Screenshot -Path $screenshotPath
        $screenshotMethod = "screen_no_process"
    }

    $logFindings = @(Get-RecentPowerBILogFindings -Since $startedAt -Roots $logRoots)
    $blockingLogFindings = @($logFindings | Where-Object { $blockingRegex.IsMatch($_.text) })

    if ($process -and $process.HasExited) {
        $status = "FAIL"
    } elseif ($uiFindings.Count -gt 0 -or $blockingLogFindings.Count -gt 0) {
        $status = "FAIL"
    } elseif ($projectTitleSeen) {
        $status = "PASS"
    } elseif ($sawWindow) {
        # Desktop opened but the window never bound to the project before the
        # timeout. The report load was not proven; do not treat this as Desktop
        # validation evidence.
        $status = "INCONCLUSIVE"
    } else {
        $status = "UNKNOWN"
    }

    $result = [pscustomobject]@{
        status = $status
        reportPath = $resolvedReport.Path
        desktopPath = $desktopPath
        startedAt = $startedAt.ToString("o")
        finishedAt = (Get-Date).ToString("o")
        refreshAttempted = [bool]$Refresh
        processId = if ($process) { $process.Id } else { $null }
        processExited = if ($process) { $process.HasExited } else { $null }
        projectTitleSeen = $projectTitleSeen
        mainWindowTitle = if ($process -and -not $process.HasExited) { $process.MainWindowTitle } else { $null }
        mainWindowHandle = if ($process -and -not $process.HasExited) { $process.MainWindowHandle.ToString() } else { $null }
        screenshotPath = $screenshotPath
        screenshotMethod = $screenshotMethod
        logRoots = $logRoots
        uiFindings = $uiFindings
        logFindings = $logFindings
    }
} catch {
    $result = [pscustomobject]@{
        status = "FAIL"
        reportPath = $resolvedReport.Path
        desktopPath = $desktopPath
        startedAt = $startedAt.ToString("o")
        finishedAt = (Get-Date).ToString("o")
        refreshAttempted = [bool]$Refresh
        error = $_.Exception.Message
        logRoots = $logRoots
    }
} finally {
    if ($CloseWhenDone -and $process -and -not $process.HasExited) {
        $process.CloseMainWindow() | Out-Null
        Start-Sleep -Seconds 5
        if (-not $process.HasExited) {
            $process.Kill()
        }
    }
}

$jsonPath = Join-Path $OutputDir "powerbi_desktop_smoke.json"
$result | ConvertTo-Json -Depth 8 | Set-Content -Path $jsonPath -Encoding UTF8
$result | ConvertTo-Json -Depth 8
