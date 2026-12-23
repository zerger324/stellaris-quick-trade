param([string]$op='shot',[string]$arg1='', [string]$arg2='')
$ErrorActionPreference='Stop'
$shots = Join-Path (Split-Path $PSScriptRoot) 'RecycleBin\screenshots'
New-Item -ItemType Directory -Path $shots -Force | Out-Null
Add-Type -AssemblyName System.Windows.Forms,System.Drawing
Add-Type @'
using System;using System.Runtime.InteropServices;
public class Win {
[DllImport("user32.dll")]public static extern bool SetProcessDPIAware();
[DllImport("user32.dll")]public static extern IntPtr GetForegroundWindow();
[DllImport("user32.dll")]public static extern bool SetForegroundWindow(IntPtr h);
[DllImport("user32.dll")]public static extern bool IsIconic(IntPtr h);
[DllImport("user32.dll")]public static extern bool ShowWindowAsync(IntPtr h,int n);
[DllImport("user32.dll")]public static extern bool GetWindowRect(IntPtr h,out System.Drawing.Rectangle r);
[DllImport("user32.dll")]public static extern uint GetWindowThreadProcessId(IntPtr h,out int p);
[DllImport("user32.dll")]public static extern bool SetCursorPos(int x,int y);
[DllImport("user32.dll")]public static extern void mouse_event(int flags,int x,int y,int d,int extra);
[DllImport("user32.dll")]public static extern void keybd_event(byte vk,byte sc,int flags,int extra);
}
'@ -ReferencedAssemblies System.Drawing
[void][Win]::SetProcessDPIAware();$hw=[Win]::GetForegroundWindow();$id2=0;[void][Win]::GetWindowThreadProcessId($hw,[ref]$id2);$proc=Get-Process -Id $id2
if($proc.ProcessName -notin 'stellaris','Paradox Launcher') { $candidate=Get-Process -Name 'stellaris','Paradox Launcher' -ErrorAction SilentlyContinue | Where-Object {$_.MainWindowHandle -ne 0} | Select-Object -First 1;if(!$candidate){throw 'No game or launcher'};[void][Win]::SetForegroundWindow($candidate.MainWindowHandle);Start-Sleep -Milliseconds 300;$hw=$candidate.MainWindowHandle;$proc=$candidate }
if([Win]::IsIconic($hw)){[void][Win]::ShowWindowAsync($hw,9);Start-Sleep -Milliseconds 650;[void][Win]::SetForegroundWindow($hw)}
if([Win]::GetForegroundWindow() -ne $hw -or [Win]::IsIconic($hw)){throw 'Not foreground'}
$r=New-Object Drawing.Rectangle;[void][Win]::GetWindowRect($hw,[ref]$r);$s=[Windows.Forms.Screen]::FromHandle($hw).Bounds;$x=[Math]::Max(0,$r.X);$y=[Math]::Max(0,$r.Y);$w=[Math]::Min($s.Width,$r.Width)-$x;$h=[Math]::Min($s.Height,$r.Height)-$y
Write-Host $proc.ProcessName $x $y $w $h
if($op -in 'click','hover','down','up') { $a=[int]$arg1;$b=[int]$arg2;if($a -lt 0 -or $b -lt 0 -or $a -ge $w -or $b -ge $h){throw 'Outside window'};[void][Win]::SetCursorPos($x+$a,$y+$b);Start-Sleep -Milliseconds 140;if($op -eq 'click'){[Win]::mouse_event(2,0,0,0,0);Start-Sleep -Milliseconds 80;[Win]::mouse_event(4,0,0,0,0)};if($op -in 'down','up'){[Win]::mouse_event(2048,0,0,$(if($op -eq 'down'){-360}else{360}),0)}}
if($op -eq 'key'){[Windows.Forms.SendKeys]::SendWait($arg1)}
if($op -eq 'console' -and $proc.ProcessName -eq 'stellaris'){[Win]::keybd_event(192,41,0,0);Start-Sleep -Milliseconds 100;[Win]::keybd_event(192,41,2,0)}
if($op -eq 'vk'){[Win]::keybd_event([byte]$arg1,0,0,0);Start-Sleep -Milliseconds 100;[Win]::keybd_event([byte]$arg1,0,2,0)}
Start-Sleep -Milliseconds 550;if([Win]::GetForegroundWindow() -ne $hw){Write-Host 'Window changed';exit 0};$im=New-Object Drawing.Bitmap($w,$h);$g=[Drawing.Graphics]::FromImage($im);$g.CopyFromScreen($x,$y,0,0,$im.Size);$im.Save("$shots\latest.png",[Drawing.Imaging.ImageFormat]::Png);$g.Dispose();$im.Dispose()
if($w -eq 2560){foreach($box in @('menu,0,270,850,1060','panel,710,410,1140,780','left,0,0,1050,1520','mid,600,240,1360,1130','top,0,0,2560,100')){$v=$box.Split(',');$rec=New-Object Drawing.Rectangle([int]$v[1],[int]$v[2],[int]$v[3],[int]$v[4]);$bmp=New-Object Drawing.Bitmap($rec.Width,$rec.Height);$gr=[Drawing.Graphics]::FromImage($bmp);$gr.CopyFromScreen($rec.X,$rec.Y,0,0,$bmp.Size);$bmp.Save("$shots\"+$v[0]+'.png');$gr.Dispose();$bmp.Dispose()}}
