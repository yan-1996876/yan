
param(
  [string]$Title = "DeepSeek Harness",
  [Parameter(Mandatory=$true)][string]$Points,
  [int]$PauseMs = 1000
)
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class WinClick {
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left, Top, Right, Bottom; }
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern IntPtr FindWindow(string c, string t);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint dx, uint dy, uint d, UIntPtr e);
}
"@
$proc = Get-Process | Where-Object { $_.MainWindowTitle -like ("*" + $Title + "*") } | Select-Object -First 1
if (-not $proc) { Write-Output "window-not-found"; exit 1 }
$h = $proc.MainWindowHandle
if ($h -eq [IntPtr]::Zero) { Write-Output "window-not-found"; exit 1 }
$r = New-Object WinClick+RECT
[void][WinClick]::GetWindowRect($h, [ref]$r)
[void][WinClick]::SetForegroundWindow($h)
Start-Sleep -Milliseconds 400
foreach ($p in $Points.Split(";")) {
  if (-not $p.Trim()) { continue }
  $xy = $p.Split(",")
  $x = [int]$xy[0]; $y = [int]$xy[1]
  [void][WinClick]::SetCursorPos($r.Left + $x, $r.Top + $y)
  Start-Sleep -Milliseconds 250
  [WinClick]::mouse_event(0x0002,0,0,0,[UIntPtr]::Zero)
  Start-Sleep -Milliseconds 90
  [WinClick]::mouse_event(0x0004,0,0,0,[UIntPtr]::Zero)
  Write-Output ("clicked " + $x + "," + $y)
  Start-Sleep -Milliseconds $PauseMs
}
Write-Output ("rect " + $r.Left + "," + $r.Top)
