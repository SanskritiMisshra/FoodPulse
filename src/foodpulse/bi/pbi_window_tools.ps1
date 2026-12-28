<#
.SYNOPSIS
    Helper utilities for inspecting the live Power BI Desktop window and capturing genuine screenshots.
.NOTES
    Captures strictly from the live running PBIDesktop.exe window using Win32 APIs and UI Automation.
#>
param(
    [ValidateSet("inspect", "screenshot", "switch_page")]
    [string]$Action = "inspect",
    [string]$OutPath = "",
    [string]$PageName = ""
)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes

Add-Type @"
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Text;
public class PbiWin32 {
    public delegate bool EnumWindowsProc(IntPtr hWnd, IntPtr lParam);
    [StructLayout(LayoutKind.Sequential)]
    public struct RECT { public int Left, Top, Right, Bottom; }
    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumWindowsProc lpEnumFunc, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint lpdwProcessId);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetWindowText(IntPtr hWnd, StringBuilder lpString, int nMaxCount);
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr hWnd, out RECT lpRect);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
    [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr hWnd, IntPtr hdcBlt, uint nFlags);
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();

    public static IntPtr FindLargestWindow(uint pid) {
        IntPtr best = IntPtr.Zero;
        long bestArea = 0;
        EnumWindows((h, l) => {
            uint p; GetWindowThreadProcessId(h, out p);
            if (p == pid && IsWindowVisible(h)) {
                RECT r;
                if (GetWindowRect(h, out r)) {
                    long area = (long)(r.Right - r.Left) * (long)(r.Bottom - r.Top);
                    if (area > bestArea) { bestArea = area; best = h; }
                }
            }
            return true;
        }, IntPtr.Zero);
        return best;
    }
}
"@

[void][PbiWin32]::SetProcessDPIAware()

function Get-PbiMainWindow {
    $procs = Get-Process PBIDesktop -ErrorAction SilentlyContinue
    if (-not $procs) { throw "No PBIDesktop process found." }
    foreach ($p in $procs) {
        $h = [PbiWin32]::FindLargestWindow([uint32]$p.Id)
        if ($h -ne [IntPtr]::Zero) {
            return [PSCustomObject]@{ Id = $p.Id; MainWindowHandle = $h; MainWindowTitle = $p.MainWindowTitle }
        }
    }
    throw "No visible PBIDesktop window with non-zero bounds found."
}

$proc = Get-PbiMainWindow
$hwnd = $proc.MainWindowHandle

if ($Action -eq "inspect") {
    Write-Output ("PID=" + $proc.Id + " | Title=" + $proc.MainWindowTitle)
    $root = [System.Windows.Automation.AutomationElement]::FromHandle($hwnd)
    $cond = [System.Windows.Automation.Condition]::TrueCondition
    $all = $root.FindAll([System.Windows.Automation.TreeScope]::Descendants, $cond)
    $tabs = @()
    $dialogs = @()
    foreach ($el in $all) {
        $ct = $el.Current.ControlType.ProgrammaticName
        $nm = $el.Current.Name
        if ($ct -eq "ControlType.TabItem" -and $nm) { $tabs += $nm }
        if ($ct -eq "ControlType.Window" -and $nm -and $nm -ne $proc.MainWindowTitle) { $dialogs += $nm }
    }
    Write-Output ("TabItems: " + ($tabs -join " | "))
    Write-Output ("ChildDialogs: " + ($dialogs -join " | "))
}
elseif ($Action -eq "switch_page") {
    if (-not $PageName) { throw "PageName required for switch_page." }
    if ([PbiWin32]::IsIconic($hwnd)) { [void][PbiWin32]::ShowWindow($hwnd, 9) }
    [void][PbiWin32]::ShowWindow($hwnd, 3) # Maximize
    [void][PbiWin32]::SetForegroundWindow($hwnd)
    Start-Sleep -Milliseconds 500

    $root = [System.Windows.Automation.AutomationElement]::FromHandle($hwnd)
    $tabCond = New-Object System.Windows.Automation.PropertyCondition(
        [System.Windows.Automation.AutomationElement]::ControlTypeProperty,
        [System.Windows.Automation.ControlType]::TabItem
    )
    $tabs = $root.FindAll([System.Windows.Automation.TreeScope]::Descendants, $tabCond)
    $found = $null
    foreach ($t in $tabs) {
        if ($t.Current.Name -eq $PageName -or $t.Current.Name -like "$PageName*") {
            $found = $t
            break
        }
    }
    if (-not $found) {
        $avail = ($tabs | ForEach-Object { $_.Current.Name }) -join ", "
        throw "Page tab '$PageName' not found. Available tabs: $avail"
    }
    $selPat = $null
    if ($found.TryGetCurrentPattern([System.Windows.Automation.SelectionItemPattern]::Pattern, [ref]$selPat)) {
        $selPat.Select()
    } else {
        $invPat = $null
        if ($found.TryGetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern, [ref]$invPat)) {
            $invPat.Invoke()
        } else {
            $pt = $found.GetClickablePoint()
            [System.Windows.Forms.Cursor]::Position = New-Object System.Drawing.Point([int]$pt.X, [int]$pt.Y)
            Add-Type -Name MouseClick -Namespace Win32 -MemberDefinition @"
[DllImport("user32.dll")] public static extern void mouse_event(int flags, int dx, int dy, int cButtons, int info);
"@
            [Win32.MouseClick]::mouse_event(0x0002, 0, 0, 0, 0)
            [Win32.MouseClick]::mouse_event(0x0004, 0, 0, 0, 0)
        }
    }
    Start-Sleep -Seconds 3
    Write-Output ("Switched to page: " + $found.Current.Name)
}
elseif ($Action -eq "screenshot") {
    if (-not $OutPath) { throw "OutPath required for screenshot." }
    $dir = Split-Path -Parent $OutPath
    if ($dir -and -not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }

    if ([PbiWin32]::IsIconic($hwnd)) { [void][PbiWin32]::ShowWindow($hwnd, 9) }
    Start-Sleep -Milliseconds 600

    $rect = New-Object PbiWin32+RECT
    [void][PbiWin32]::GetWindowRect($hwnd, [ref]$rect)
    $w = $rect.Right - $rect.Left
    $h = $rect.Bottom - $rect.Top
    if ($w -le 0 -or $h -le 0) { throw "Invalid window bounds: ${w}x${h}" }

    $bmp = New-Object System.Drawing.Bitmap($w, $h, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $gfx = [System.Drawing.Graphics]::FromImage($bmp)
    $hdc = $gfx.GetHdc()
    $ok = [PbiWin32]::PrintWindow($hwnd, $hdc, 2) # PW_RENDERFULLCONTENT captures Chromium/WebView2 cleanly even in background
    $gfx.ReleaseHdc($hdc)
    $gfx.Dispose()
    if (-not $ok) { throw "PrintWindow failed for PBIDesktop window." }
    $bmp.Save($OutPath, [System.Drawing.Imaging.ImageFormat]::Png)
    $bmp.Dispose()
    Write-Output ("Saved screenshot via PrintWindow: $OutPath (${w}x${h})")
}
