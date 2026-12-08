$t = Get-ScheduledTask -TaskName 'YanGoodMorning'
$t.Settings.WakeToRun = $true
$t.Settings.StartWhenAvailable = $true
$t.Settings.DisallowStartIfOnBatteries = $false
$t.Settings.StopIfGoingOnBatteries = $false
Set-ScheduledTask -TaskName 'YanGoodMorning' -Settings $t.Settings | Out-Null
$t2 = Get-ScheduledTask -TaskName 'YanGoodMorning'
"WakeToRun=" + $t2.Settings.WakeToRun + " StartWhenAvailable=" + $t2.Settings.StartWhenAvailable
