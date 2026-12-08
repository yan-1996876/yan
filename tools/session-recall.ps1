# session-recall.ps1 - wrapper around session-recall.py
# usage: powershell -File session-recall.ps1 --list
#        powershell -File session-recall.ps1 --search "keyword"
#        powershell -File session-recall.ps1 --session 08fb8717 --tail 10
param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]] $Rest
)

$py = 'C:\Users\Administrator\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
if (-not (Test-Path $py)) { $py = (Get-Command python -ErrorAction SilentlyContinue).Source }
if (-not $py) { Write-Error 'python not found'; exit 1 }

$env:PYTHONIOENCODING = 'utf-8'
& $py (Join-Path $PSScriptRoot 'session-recall.py') @Rest
exit $LASTEXITCODE
