$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Runtime.WindowsRuntime | Out-Null

$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
})[0]

function Await($op, $type) {
    $t = $asTaskGeneric.MakeGenericMethod($type).Invoke($null, @($op))
    $t.Wait(8000) | Out-Null
    $t.Result
}

$mgrType = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager, Windows.Media.Control, ContentType=WindowsRuntime]
$mgr = Await ($mgrType::RequestAsync()) $mgrType

$sessions = Await ($mgr.GetSessions()) ([System.Collections.Generic.IReadOnlyList[Windows.Media.Control.GlobalSystemMediaTransportControlsSession]])

"session_count=$($sessions.Count)"
$i = 0
foreach ($s in $sessions) {
    $props = Await ($s.TryGetMediaPropertiesAsync()) ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionMediaProperties])
    "  [$i] app=$($s.SourceAppUserModelId) status=$($s.GetPlaybackInfo().PlaybackStatus) title=$($props.Title) artist=$($props.Artist)"
    $i++
}

# 找网易云那个会话，不是播放状态就 play
$target = $sessions | Where-Object { $_.SourceAppUserModelId -match 'cloudmusic|netease' } | Select-Object -First 1
if (-not $target) { "no_netease_session"; exit 2 }

$info = $target.GetPlaybackInfo()
"target_status=$($info.PlaybackStatus)"
if ($info.PlaybackStatus -ne 'Playing') {
    $ok = Await ($target.TryPlayAsync()) ([bool])
    Start-Sleep -Milliseconds 1200
    $after = $target.GetPlaybackInfo().PlaybackStatus
    "try_play=$ok status_after=$after"
} else {
    "already_playing"
}
