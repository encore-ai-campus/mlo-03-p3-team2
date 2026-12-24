# 송출 PC에 예약 작업 두 개를 등록한다. -Remove를 주면 테스트용 작업만 삭제한다.
param([switch]$Remove)
$ErrorActionPreference = 'Stop'
$principal = New-ScheduledTaskPrincipal -UserId (whoami) -LogonType Interactive -RunLevel Highest
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
  -MultipleInstances Parallel -ExecutionTimeLimit (New-TimeSpan -Hours 1)
foreach ($name in 'capture', 'sender') {
  $task = "enshora-loadtest-$name"
  if ($Remove) { Unregister-ScheduledTask $task -Confirm:$false; continue }
  $action = New-ScheduledTaskAction -Execute powershell.exe -Argument (
    "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File C:\enshora-loadtest\$name.ps1")
  Register-ScheduledTask $task -Action $action -Principal $principal -Settings $settings -Force |
    Select-Object -ExpandProperty TaskName
}
