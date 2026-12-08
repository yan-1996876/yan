Get-CimInstance Win32_Process -Filter "name='python.exe'" |
  Where-Object { $_.CommandLine -like '*f5_daemon*' } |
  Select-Object ProcessId, ParentProcessId, CreationDate, CommandLine |
  Format-List
