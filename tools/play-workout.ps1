Add-Type -AssemblyName PresentationCore

$dir = "C:\Users\Administrator\.dsh\tmp\workout"
$files = Get-ChildItem $dir -Filter "t*.mp3" | Sort-Object Name
if (-not $files) { "no files"; exit 1 }

"queue=$($files.Count)"
while ($true) {
    foreach ($f in $files) {
        $p = New-Object System.Windows.Media.MediaPlayer
        $p.Open([Uri]$f.FullName)
        $p.Play()
        "playing=$($f.Name) at $(Get-Date -Format HH:mm:ss)"
        $start = Get-Date
        while ($true) {
            Start-Sleep -Milliseconds 500
            if ($p.NaturalDuration.HasTimeSpan -and $p.Position -ge ($p.NaturalDuration.TimeSpan - [TimeSpan]::FromSeconds(1))) { break }
            if (((Get-Date) - $start).TotalSeconds -gt 420) { break }
        }
        "done=$($f.Name)"
        $p.Close()
        $p = $null
    }
}
