param([string]$Path)
$s = (New-Object -ComObject WScript.Shell).CreateShortcut($Path)
Write-Output ("target=" + $s.TargetPath)
Write-Output ("args=" + $s.Arguments)
