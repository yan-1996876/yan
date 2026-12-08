# win-shot.ps1 — 抓某个窗口的画面（不抢焦点，可抓后台窗口）
# 用法：powershell -File win-shot.ps1 -Match "League" -Out C:\temp\shot.png
param(
    [string] $Match = "League",
    [string] $Out = "$env:TEMP\winshot.png"
)

Add-Type -AssemblyName System.Drawing

Add-Type -TypeDefinition @"
using System;
using System.Text;
using System.Runtime.InteropServices;
public class WinCap {
    [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left, Top, Right, Bottom; }
    public delegate bool EnumProc(IntPtr hWnd, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc cb, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern int GetWindowText(IntPtr hWnd, StringBuilder s, int n);
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr hWnd, out RECT r);
    [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr hWnd, IntPtr hdc, uint flags);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint pid);
}
"@

$found = New-Object System.Collections.ArrayList
$cb = [WinCap+EnumProc]{
    param($h, $l)
    if ([WinCap]::IsWindowVisible($h)) {
        $sb = New-Object System.Text.StringBuilder 512
        [void][WinCap]::GetWindowText($h, $sb, 512)
        $t = $sb.ToString()
        if ($t) {
            $r = New-Object WinCap+RECT
            [void][WinCap]::GetWindowRect($h, [ref]$r)
            $w = $r.Right - $r.Left; $hgt = $r.Bottom - $r.Top
            if ($w -gt 300 -and $hgt -gt 200) {
                $procId = 0
                [void][WinCap]::GetWindowThreadProcessId($h, [ref]$procId)
                $pname = (Get-Process -Id $procId -ErrorAction SilentlyContinue).ProcessName
                [void]$found.Add([pscustomobject]@{ Handle = $h; Title = $t; Proc = $pname; W = $w; H = $hgt })
            }
        }
    }
    return $true
}
[void][WinCap]::EnumWindows($cb, [IntPtr]::Zero)

$target = $found | Where-Object { $_.Title -match $Match -or $_.Proc -match $Match } |
    Sort-Object { $_.W * $_.H } -Descending | Select-Object -First 1

if (-not $target) {
    "no-window-matching: $Match"
    $found | Select-Object Proc, Title, W, H | Format-Table -AutoSize -Wrap
    exit 1
}

$r = New-Object WinCap+RECT
[void][WinCap]::GetWindowRect($target.Handle, [ref]$r)
$w = $r.Right - $r.Left
$h = $r.Bottom - $r.Top

$bmp = New-Object System.Drawing.Bitmap $w, $h
$g = [System.Drawing.Graphics]::FromImage($bmp)
$hdc = $g.GetHdc()
[void][WinCap]::PrintWindow($target.Handle, $hdc, 2)   # 2 = PW_RENDERFULLCONTENT
$g.ReleaseHdc($hdc)
$g.Dispose()
$bmp.Save($Out, [System.Drawing.Imaging.ImageFormat]::Png)
$bmp.Dispose()

"captured: $($target.Proc) | $($target.Title) | ${w}x${h} -> $Out"
