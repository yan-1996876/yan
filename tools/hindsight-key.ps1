
param([Parameter(Mandatory=$true)][string]$Token)

$dir = Join-Path $env:USERPROFILE ".hindsight"
$file = Join-Path $dir "coding-agent.json"
if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir | Out-Null }

$cfg = @{}
if (Test-Path $file) {
  $raw = Get-Content -Path $file -Raw -Encoding UTF8
  if ($raw.Trim()) { $cfg = $raw | ConvertFrom-Json -AsHashtable }
}
$cfg["apiToken"] = $Token.Trim()
($cfg | ConvertTo-Json -Depth 8) | Set-Content -Path $file -Encoding UTF8

Write-Output ("written: " + $file)
Write-Output ("token length: " + $Token.Trim().Length)
