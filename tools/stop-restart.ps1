$hits = Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" |
  Where-Object { $_.CommandLine -like '*restart-dsh.ps1*' }
foreach ($h in $hits) {
  try { Stop-Process -Id $h.ProcessId -Force -ErrorAction Stop; "killed $($h.ProcessId)" } catch { "fail $($h.ProcessId): $_" }
}
if (-not $hits) { "none" }
