
$env:ELECTRON_RUN_AS_NODE = "1"
$exe = "C:\Users\Administrator\AppData\Local\Programs\DeepSeek Harness\DeepSeek Harness.exe"
$bin = "C:\Users\Administrator\AppData\Local\Programs\DeepSeek Harness\resources\app.asar\dsh\node_modules\@deepseek-ai\dsh\lib\bin.js"
$out = & $exe $bin --profile desktop headless "reply ok" 2>&1 | Out-String
$out
