
param([Parameter(Mandatory=$true)][string]$Text)
Set-Clipboard -Value $Text
Start-Sleep -Milliseconds 200
$ws = New-Object -ComObject WScript.Shell
$ws.SendKeys("^v")
Start-Sleep -Milliseconds 400
Write-Output "typed"
