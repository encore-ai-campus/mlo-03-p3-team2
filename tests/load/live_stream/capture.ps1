$dir='C:\enshora-loadtest'; $log="$dir\capture.log"
try {
  Add-Type -Namespace W -Name U -MemberDefinition '[DllImport("user32.dll")] public static extern bool SetProcessDPIAware();'
  [void][W.U]::SetProcessDPIAware()
  Add-Type -AssemblyName System.Windows.Forms,System.Drawing
  $mine=$null
  if(-not (Get-Process Taskmgr -EA SilentlyContinue)){ $mine=Start-Process taskmgr.exe -PassThru; Start-Sleep 6 }
  $r=[Windows.Forms.Screen]::PrimaryScreen.Bounds
  $bmp=New-Object Drawing.Bitmap $r.Width,$r.Height
  $g=[Drawing.Graphics]::FromImage($bmp); $g.CopyFromScreen($r.Location,[Drawing.Point]::Empty,$r.Size)
  $bmp.Save("$dir\capture.png",[Drawing.Imaging.ImageFormat]::Png); $g.Dispose(); $bmp.Dispose()
  if($mine){ Stop-Process -Id $mine.Id -Force -EA SilentlyContinue }
  "OK $(Get-Date -f o) session=$((Get-Process -Id $PID).SessionId) $($r.Width)x$($r.Height) started_taskmgr=$([bool]$mine)" | Set-Content $log -Encoding UTF8
} catch { "ERR $_" | Set-Content $log -Encoding UTF8 }
