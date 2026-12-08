param(
    [string]$TaskName = 'YanBackup',
    [string]$At = '03:30',
    [switch]$RunNow
)

$cmd = 'C:\Users\Administrator\.dsh\tools\backup.cmd'

# 用 ScheduledTask cmdlet，不用 schtasks（bash 会把 /参数 当成路径转换掉）
$action = New-ScheduledTaskAction -Execute $cmd
$trigger = New-ScheduledTaskTrigger -Daily -At $At
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
$settings.ExecutionTimeLimit = 'PT30M'

Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null

if ($RunNow) {
    Start-ScheduledTask -TaskName $TaskName
    Start-Sleep -Seconds 10
}

$info = Get-ScheduledTask -TaskName $TaskName
$last = Get-ScheduledTaskInfo -TaskName $TaskName
Write-Output ("task=" + $info.TaskName + " state=" + $info.State)
Write-Output ("lastRun=" + $last.LastRunTime + " result=" + $last.LastTaskResult + " nextRun=" + $last.NextRunTime)
