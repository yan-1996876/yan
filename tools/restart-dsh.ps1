# 重启 DSH：先留言，再杀进程，再拉起来
# 故意做成独立进程，避免被它自己要杀掉的那个进程连带收走
$log = "$env:USERPROFILE\.dsh\logs\restart.log"
"$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') restart requested" | Out-File -Append -Encoding utf8 $log

Start-Sleep -Seconds 3

# 1) 平静地请主窗口关闭（等同点 X），失败再强杀
$procs = Get-Process -Name 'DeepSeek Harness' -ErrorAction SilentlyContinue
if ($procs) {
  $main = $procs | Sort-Object StartTime | Select-Object -First 1
  "  main pid $($main.Id) started $($main.StartTime)" | Out-File -Append -Encoding utf8 $log
  [void]$main.CloseMainWindow()
  Start-Sleep -Seconds 6
}

$left = Get-Process -Name 'DeepSeek Harness' -ErrorAction SilentlyContinue
if ($left) {
  "  force killing $($left.Count) 个残留进程" | Out-File -Append -Encoding utf8 $log
  $left | Stop-Process -Force -ErrorAction SilentlyContinue
  Start-Sleep -Seconds 3
}

# 2) 重新拉起来
$exe = "C:\Users\Administrator\AppData\Local\Programs\DeepSeek Harness\DeepSeek Harness.exe"
if (Test-Path $exe) {
  Start-Process -FilePath $exe -WorkingDirectory (Split-Path $exe)
  "$(Get-Date -Format 'HH:mm:ss') relaunched" | Out-File -Append -Encoding utf8 $log
} else {
  "$(Get-Date -Format 'HH:mm:ss') exe 不存在: $exe" | Out-File -Append -Encoding utf8 $log
}
