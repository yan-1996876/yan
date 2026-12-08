
param(
  [Parameter(Mandatory=$true)][string]$Proc,
  [Parameter(Mandatory=$true)][string]$Points,
  [int]$PauseMs = 800
)
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class PClick {
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left, Top, Right, Bottom; }
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint dx, uint dy, uint d, UIntPtr e);
}
"@
$p = Get-Process -Name $Proc -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
if (-not $p) { Write-Output "proc-window-not-found"; exit 1 }
$h = $p.MainWindowHandle
[void][PClick]::ShowWindow($h, 9)
[void][PClick]::SetForegroundWindow($h)
Start-Sleep -Milliseconds 500
$r = New-Object PClick+RECT
[void][PClick]::GetWindowRect($h, [ref]$r)
foreach ($pt in $Points.Split(";")) {
  if (-not $pt.Trim()) { continue }
  $xy = $pt.Split(",")
  $x = $r.Left + [int]$xy[0]; $y = $r.Top + [int]$xy[1]
  [void][PClick]::SetCursorPos($x, $y)
  Start-Sleep -Milliseconds 250
  [PClick]::mouse_event(0x0002,0,0,0,[UIntPtr]::Zero)
  Start-Sleep -Milliseconds 90
  [PClick]::mouse_event(0x0004,0,0,0,[UIntPtr]::Zero)
  Write-Output ("clicked " + $xy[0] + "," + $xy[1])
  Start-Sleep -Milliseconds $PauseMs
}
Write-Output ("rect " + $r.Left + "," + $r.Top)
