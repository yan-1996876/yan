
param([string]$Title="DeepSeek Harness",[string]$Keys="^+i")
$proc = Get-Process | Where-Object { $_.MainWindowTitle -like ("*" + $Title + "*") } | Select-Object -First 1
if (-not $proc) { Write-Output "no-window"; exit 1 }
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class FW { [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h); }
"@
[void][FW]::SetForegroundWindow($proc.MainWindowHandle)
Start-Sleep -Milliseconds 500
$ws = New-Object -ComObject WScript.Shell
$ws.SendKeys($Keys)
Start-Sleep -Milliseconds 2500
Write-Output "sent"
