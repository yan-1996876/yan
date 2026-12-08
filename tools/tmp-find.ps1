Add-Type @'
using System;
using System.Text;
using System.Runtime.InteropServices;
public class E {
  public delegate bool Cb(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] public static extern bool EnumWindows(Cb cb, IntPtr l);
  [DllImport("user32.dll")] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll")] public static extern int GetWindowThreadProcessId(IntPtr h, out int pid);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int n);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
}
'@
$found = @()
$cb = [E+Cb]{ param($h,$l)
  $sb = New-Object System.Text.StringBuilder 512
  [E]::GetWindowText($h, $sb, 512) | Out-Null
  $t = $sb.ToString()
  if ($t) {
    $pid = 0
    [E]::GetWindowThreadProcessId($h, [ref]$pid) | Out-Null
    $pname = (Get-Process -Id $pid -ErrorAction SilentlyContinue).ProcessName
    if ($pname -like 'cloudmusic*' -or $t -like '*网易云*') {
      $vis = [E]::IsWindowVisible($h)
      $r = New-Object E+RECT
      [E]::GetWindowRect($h, [ref]$r) | Out-Null
      $script:found += [pscustomobject]@{H=$h;T=$t;P=$pname;Vis=$vis;Rect=($r.L.ToString()+','+$r.T.ToString()+','+$r.R.ToString()+','+$r.B.ToString())}
    }
  }
  return $true
}
[E]::EnumWindows($cb, [IntPtr]::Zero) | Out-Null
$found | Format-Table -AutoSize
$w = $found | Where-Object { $_.Vis } | Select-Object -First 1
if ($w) {
  [E]::ShowWindow($w.H, 9) | Out-Null
  [E]::SetForegroundWindow($w.H) | Out-Null
  Start-Sleep -Milliseconds 600
  Write-Output ("FOCUSED " + $w.T + " " + $w.Rect)
}
