$ErrorActionPreference = "Continue"
Enable-ScheduledTask -TaskName YanEars | Out-Null
Start-ScheduledTask -TaskName YanEars
Start-Sleep -Seconds 6
Write-Output ("task: " + (Get-ScheduledTask -TaskName YanEars).State)
$p = Get-Process pythonw -ErrorAction SilentlyContinue
if ($p) { $p | Select-Object Id, StartTime | Format-Table -AutoSize | Out-String } else { Write-Output "no pythonw" }
