$t = Get-ScheduledTask -TaskName YanBackup
Write-Output ("Execute=" + $t.Actions[0].Execute)
Write-Output ("Args=" + $t.Actions[0].Arguments)
Write-Output ("WorkDir=" + $t.Actions[0].WorkingDirectory)

Write-Output "--- direct run of cmd file"
& 'C:\Users\Administrator\.dsh\tools\backup.cmd'
Write-Output ("directExit=" + $LASTEXITCODE)

Write-Output "--- start task"
Start-ScheduledTask -TaskName YanBackup
Start-Sleep -Seconds 12
$last = Get-ScheduledTaskInfo -TaskName YanBackup
Write-Output ("lastRun=" + $last.LastRunTime + " result=" + $last.LastTaskResult)
