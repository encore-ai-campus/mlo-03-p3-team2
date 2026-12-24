param([int]$Seconds=60,[string]$Ip='192.168.0.163')
Add-Type -AssemblyName Microsoft.VisualBasic
Add-Type -Namespace W -Name K -MemberDefinition '[DllImport("kernel32.dll")] public static extern bool GetSystemTimes(out long i,out long k,out long u);'
$nic=[Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces() | ? { $_.GetIPProperties().UnicastAddresses.Address.IPAddressToString -contains $Ip } | select -First 1
if(-not $nic){ throw "NIC not found: $Ip" }
$cores=[Environment]::ProcessorCount
$ci=New-Object Microsoft.VisualBasic.Devices.ComputerInfo
$sw=[Diagnostics.Stopwatch]::StartNew()
function Snap {
  $i=0L;$k=0L;$u=0L; [void][W.K]::GetSystemTimes([ref]$i,[ref]$k,[ref]$u)
  $s=$nic.GetIPStatistics(); $p=@{}
  foreach($x in Get-Process chrome,vmware-vmx,Taskmgr -EA SilentlyContinue){ try{ $p["$($x.ProcessName)|$($x.Id)"]=$x.TotalProcessorTime.TotalMilliseconds }catch{} }
  @{ms=$sw.Elapsed.TotalMilliseconds;idle=$i;total=$k+$u;tx=$s.BytesSent;rx=$s.BytesReceived;p=$p}
}
function Pct($a,$b,$name){ $d=0; foreach($key in $b.p.Keys){ if($key.StartsWith("$name|") -and $a.p.ContainsKey($key)){ $d+=$b.p[$key]-$a.p[$key] } }; [math]::Round(100*$d/(($b.ms-$a.ms)*$cores),1) }
'time,cpu_pct,chrome_cpu_pct,vm_cpu_pct,taskmgr_cpu_pct,mem_used_mb,tx_mbps,rx_mbps'
$a=Snap
for($n=1;$n -le $Seconds;$n++){
  $w=[int]($n*1000-$sw.ElapsedMilliseconds); if($w -gt 0){ Start-Sleep -Milliseconds $w }
  $b=Snap; $dt=($b.ms-$a.ms)/1000
  $cpu=[math]::Round(100*(1-($b.idle-$a.idle)/[math]::Max(1,$b.total-$a.total)),1)
  $mem=[int](($ci.TotalPhysicalMemory-$ci.AvailablePhysicalMemory)/1MB)
  (Get-Date).ToString('o')+",$cpu,$(Pct $a $b 'chrome'),$(Pct $a $b 'vmware-vmx'),$(Pct $a $b 'Taskmgr'),$mem,$([math]::Round(($b.tx-$a.tx)*8/1e6/$dt,3)),$([math]::Round(($b.rx-$a.rx)*8/1e6/$dt,3))"
  $a=$b
}
