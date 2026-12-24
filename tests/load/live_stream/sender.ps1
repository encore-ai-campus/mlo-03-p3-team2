# 로그인된 화면에서 송출용 Chrome을 띄우고, 제한 시간이 지나면 종료한다.
# S5의 테스트 서버와 MediaMTX는 HTTPS가 아니므로 해당 주소에서만 카메라를 허용한다.
param(
  [int]$MaxMinutes = 45,
  [string]$InsecureOrigin = 'http://192.168.0.20:5174,http://192.168.0.190:8889',
  [switch]$Stop
)
$dir = 'C:\enshora-loadtest'
function Stop-Sender {
  Get-CimInstance Win32_Process -Filter "Name='chrome.exe'" |
    Where-Object { $_.CommandLine -like '*enshora-loadtest\profile*' } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
}
Stop-Sender
if ($Stop) { return }
$arguments = @(
  "--user-data-dir=$dir\profile", '--remote-debugging-port=9222', '--no-first-run',
  '--no-default-browser-check', '--use-fake-ui-for-media-stream',
  '--use-fake-device-for-media-stream', "--use-file-for-fake-video-capture=$dir\sample-720p30.y4m",
  '--disable-backgrounding-occluded-windows', '--disable-renderer-backgrounding',
  '--disable-background-timer-throttling', "--unsafely-treat-insecure-origin-as-secure=$InsecureOrigin",
  '--window-position=840,0', '--window-size=1080,1000',
  'about:blank'
)
Start-Process "$env:ProgramFiles\Google\Chrome\Application\chrome.exe" -ArgumentList $arguments
Start-Sleep -Seconds ($MaxMinutes * 60)
Stop-Sender
