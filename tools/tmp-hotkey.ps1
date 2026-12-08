Add-Type -AssemblyName System.Windows.Forms
$sig = @'
using System;
using System.Runtime.InteropServices;
public class K {
  [DllImport("user32.dll")] public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, UIntPtr dwExtraInfo);
  public static void Tap(byte vk, bool up) { keybd_event(vk, 0, up ? 2u : 0u, UIntPtr.Zero); }
  public static void Combo() {
    Tap(0x11, false); // Ctrl down
    Tap(0x12, false); // Alt down
    Tap(0x50, false); // P down
    Tap(0x50, true);
    Tap(0x12, true);
    Tap(0x11, true);
  }
}
'@
Add-Type -TypeDefinition $sig
[K]::Combo()
Start-Sleep -Milliseconds 400
Write-Output "sent ctrl+alt+p"
