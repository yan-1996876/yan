
param([string]$Title="DeepSeek Harness",[int]$Clicks=6,[int]$X=800,[int]$Y=600)
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class WC2 {
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left, Top, Right, Bottom; }
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint dx, uint dy, uint d, UIntPtr e);
}
"@
$proc = Get-Process | Where-Object { $_.MainWindowTitle -like ("*" + $Title + "*") } | Select-Object -First 1
if (-not $proc) { Write-Output "no-window"; exit 1 }
$h = $proc.MainWindowHandle
$r = New-Object WC2+RECT; [void][WC2]::GetWindowRect($h, [ref]$r)
[void][WC2]::SetForegroundWindow($h); Start-Sleep -Milliseconds 400
[void][WC2]::SetCursorPos($r.Left+$X, $r.Top+$Y)
Start-Sleep -Milliseconds 300
$neg = [uint32]4294967176
for ($i=0; $i -lt $Clicks; $i++) { [WC2]::mouse_event(0x0800,0,0,$neg,[UIntPtr]::Zero); Start-Sleep -Milliseconds 200 }
Write-Output "scrolled"
