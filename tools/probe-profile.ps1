
$env:ELECTRON_RUN_AS_NODE = "1"
& "C:\Users\Administrator\AppData\Local\Programs\DeepSeek Harness\DeepSeek Harness.exe" "C:\Users\Administrator\.dsh\tools\probe-profile.mjs" *> "C:\Users\Administrator\AppData\Local\Temp\probe.log"
Get-Content "C:\Users\Administrator\AppData\Local\Temp\probe.log" | Select-Object -First 40
