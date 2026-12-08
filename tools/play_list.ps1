
param([Parameter(Mandatory=$true)][string]$Files)

Add-Type -AssemblyName PresentationCore
Add-Type -AssemblyName WindowsBase

$list = $Files.Split(";") | Where-Object { $_.Trim() }
$i = 0
foreach ($f in $list) {
  $i++
  if (-not (Test-Path $f)) { Write-Output ("missing: " + $f); continue }
  $player = New-Object System.Windows.Media.MediaPlayer
  $player.Open([Uri]$f)
  Start-Sleep -Milliseconds 400
  $player.Play()
  $len = 0.0
  for ($k = 0; $k -lt 100; $k++) {
    Start-Sleep -Milliseconds 100
    if ($player.NaturalDuration.HasTimeSpan) { $len = $player.NaturalDuration.TimeSpan.TotalSeconds; break }
  }
  if ($len -le 0) {
    Write-Output ("nodur: " + $f)
    Start-Sleep -Seconds 6
  } else {
    Write-Output ("play " + $i + " " + [Math]::Round($len,1) + "s " + (Split-Path $f -Leaf))
    Start-Sleep -Milliseconds ([int]($len * 1000) + 1200)
  }
  $player.Close()
  $player = $null
}
Write-Output "done"
