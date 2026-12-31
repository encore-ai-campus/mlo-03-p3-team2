[CmdletBinding()]
param(
    [string]$InventoryPath,
    [string]$BaseOvaPath = "",
    [string]$VmRootDir,
    [string[]]$VmNames = @(),
    [string]$HostFilter = "",
    [string]$EnvFile = "",
    [string]$SecretsDir = "",
    [hashtable]$IpMap = @{},
    [string]$GatewayOverride = "",
    [switch]$NoBridged,
    [ValidateRange(1, 128)][int]$MaxParallel = 2,
    [switch]$SkipExisting,
    [switch]$ForceOverwrite,
    [switch]$ContinueOnError,
    [switch]$SkipHealthCheck,
    [switch]$DryRun,
    [string]$Subnet = "",
    [int]$PrefixLength = 0,
    [string[]]$DnsServers = @(),
    [ValidatePattern('^https://')]
    [string]$BaseOvaUrl = "https://cloud-images.ubuntu.com/noble/current/noble-server-cloudimg-amd64.ova",
    [switch]$SkipOvaChecksum,
    [switch]$UseGoldenBase,
    [switch]$RebuildGoldenBase
)
$ErrorActionPreference = "Stop"

$workerScript = Join-Path $PSScriptRoot 'invoke-vm-job.ps1'
if (!(Test-Path -LiteralPath $workerScript -PathType Leaf)) { throw "Worker script not found: $workerScript" }

if (!$InventoryPath) { $InventoryPath = Join-Path $PSScriptRoot "inventory.json" }
if ($EnvFile) {
    foreach ($line in Get-Content -LiteralPath $EnvFile -Encoding UTF8) {
        if ($line -match '^\s*(#|$)') { continue }
        if ($line -notmatch '^\s*(?:export\s+)?([A-Za-z_]\w*)\s*=(.*)$') { throw "Invalid .env entry" }
        $key = $Matches[1]
        $value = $Matches[2].Trim()
        if ($value -match '^([''"])(.*)\1$') { $value = $Matches[2] }
        [Environment]::SetEnvironmentVariable($key, $value, 'Process')
    }
}

$inventory = Get-Content -LiteralPath $InventoryPath -Raw -Encoding UTF8 | ConvertFrom-Json
$defaults = $inventory.defaults
$gateway = if ($GatewayOverride) { $GatewayOverride } else { $defaults.gateway }
$bridge = $defaults.switch_to_bridged -and !$NoBridged
$ips = @{}
function Assert-IPv4([string]$Address) {
    if ($Address -notmatch '^(0|[1-9][0-9]{0,2})(\.(0|[1-9][0-9]{0,2})){3}\z' -or !($Address -as [ipaddress])) {
        throw "Invalid IPv4 address"
    }
}
if ($Subnet) {
    if ($Subnet -notmatch '^([0-9]+\.[0-9]+\.[0-9]+)(?:\.([0-9]+)/(8|9|[12][0-9]|30))?\z') {
        throw "Invalid subnet: expected a.b.c or a.b.c.d/8..30"
    }
    $base = $Matches[1]
    $last = if ($Matches[2]) { $Matches[2] } else { '0' }
    if (!$PrefixLength -and $Matches[3]) { $PrefixLength = $Matches[3] }
    Assert-IPv4 "$base.$last"
    if (!$GatewayOverride) {
        $gateway = if ($NoBridged) { "$base.2" } else { "$base.1" }
    }
}
if (!$PrefixLength) {
    $PrefixLength = if ($null -eq $defaults.prefix_length) { 24 } else { $defaults.prefix_length }
}
if ($PrefixLength -lt 8 -or $PrefixLength -gt 30) { throw "Invalid prefix length (8..30)" }
if (!$DnsServers.Count) {
    $DnsServers = if ($null -eq $defaults.dns_servers) { @("8.8.8.8", "1.1.1.1") } else { $defaults.dns_servers }
}
$DnsServers = @(($DnsServers -split ',') | ForEach-Object { $_.Trim() })
if (!$DnsServers.Count) { throw "Missing DNS servers" }
foreach ($server in $DnsServers) { Assert-IPv4 $server }
Assert-IPv4 $gateway
foreach ($vm in $inventory.vms) {
    if ($vm.name -notmatch '^[a-z0-9][a-z0-9-]{0,62}$' -or $ips.ContainsKey($vm.name)) { throw "Invalid or duplicate VM name" }
    if ($Subnet) { $vm.ip = "$base.$($vm.ip.Split('.')[-1])" }
    if ($IpMap.ContainsKey($vm.name)) { $vm.ip = [string]$IpMap[$vm.name] }
    Assert-IPv4 $vm.ip
    $ips[$vm.name] = $vm.ip
}
foreach ($name in @($VmNames) + @($IpMap.Keys)) {
    if (!$ips.ContainsKey($name)) { throw "Unknown VM: $name" }
}
$selected = @($inventory.vms | Where-Object {
    (!$VmNames.Count -or $_.name -in $VmNames) -and (!$HostFilter -or $_.host -eq $HostFilter)
} | Sort-Object phase,ip)
if (!$selected.Count) { throw "No matching VMs" }
if (($selected | Group-Object ip | Where-Object Count -gt 1)) { throw "Duplicate target IP" }

# 선택하지 않은 원격 호스트도 IP 재정의를 반영한다.
$nodes = $inventory.vms | Where-Object name -Match '^(master|worker|gw)-'
$tokens = @{
    MASTER_IP = $ips['master-01']
    DB_IP = $ips['db-01']
    KAFKA_IP = $ips['kafka-01']
    HADOOP_HOSTS = ($nodes | ForEach-Object { "$($_.name):$($_.ip)" }) -join ','
}
function Expand-Setting([string]$Value) {
    [regex]::Replace($Value, '\$\{([A-Z][A-Z0-9_]*)\}', {
        param($m)
        $key = $m.Groups[1].Value
        if ($tokens.ContainsKey($key)) { return $tokens[$key] }
        $secret = [Environment]::GetEnvironmentVariable($key)
        if (!$secret -and !$DryRun) { throw "Missing environment variable: $key" }
        return $secret
    })
}

$plan = foreach ($vm in $selected) {
    $tokens.VM_IP = $vm.ip
    if (!$vm.roles.Count) { throw "Missing roles: $($vm.name)" }
    foreach ($step in $vm.roles) {
        $settings = @{}
        foreach ($source in @($vm.env, $step.env)) {
            foreach ($prop in $source.PSObject.Properties) {
                $settings[$prop.Name] = Expand-Setting $prop.Value
            }
        }
        $step.env = $settings
    }
    foreach ($unit in $vm.health_checks.systemd) {
        if ($unit -notmatch '^[a-z0-9][a-z0-9@_.-]*$') { throw "Invalid systemd unit" }
    }
    foreach ($port in $vm.health_checks.ports) {
        if ($port -notmatch '^\d+$' -or [int]$port -lt 1 -or [int]$port -gt 65535) { throw "Invalid port" }
    }
    [pscustomobject]@{
        Phase = $vm.phase
        VM = $vm.name
        Host = $vm.host
        IP = $vm.ip
        CPU = $vm.cpu
        RAM_MB = $vm.ram_mb
        Roles = $vm.roles.role -join ' -> '
        Systemd = $vm.health_checks.systemd -join ','
        Ports = $vm.health_checks.ports -join ','
    }
}
if (!$BaseOvaPath -and $VmRootDir) {
    $ovaName = if ($UseGoldenBase) { 'enshora-base.ova' } else { 'noble-server-cloudimg-amd64.ova' }
    $BaseOvaPath = Join-Path (Join-Path $VmRootDir '_cache') $ovaName
}
$ovaExists = $BaseOvaPath -and (Test-Path -LiteralPath $BaseOvaPath -PathType Leaf)
if ($DryRun) {
    if ($UseGoldenBase) {
        if (!$BaseOvaPath) { $BaseOvaPath = '<VmRootDir>\_cache\enshora-base.ova' }
        Write-Output "OVA: $BaseOvaPath (golden-base; will build if missing)"
    } elseif ($ovaExists) {
        Write-Output "OVA: $BaseOvaPath (exists)"
    } else {
        if (!$BaseOvaPath) { $BaseOvaPath = '<VmRootDir>\_cache\noble-server-cloudimg-amd64.ova' }
        Write-Output "OVA: $BaseOvaPath (auto-download) from $BaseOvaUrl"
    }
    Write-Output "VMs=$($selected.Count) Gateway=$gateway Prefix=/$PrefixLength DNS=$($DnsServers -join ',') Bridged=$bridge Mode=CloudInit Health=$(!$SkipHealthCheck)"
    $plan | Format-Table -AutoSize | Out-String -Width 300
    return
}

if (!$VmRootDir) { throw "VmRootDir is required" }
if (!$env:VM_PASSWORD) { throw "Missing VM_PASSWORD" }
if ('db-01' -in $selected.name -and !$env:HIVE_DB_PASSWORD) { throw "Missing HIVE_DB_PASSWORD" }
if ($SecretsDir) { $SecretsDir = (Resolve-Path -LiteralPath $SecretsDir).Path }
function Find-Tool([string]$File) {
    foreach ($base in @($env:ProgramFiles, [Environment]::GetFolderPath('ProgramFilesX86'))) {
        foreach ($sub in 'VMware Workstation','VMware Workstation\OVFTool','VMware OVF Tool') {
            $path = Join-Path $base "VMware\$sub\$File"
            if (Test-Path -LiteralPath $path -PathType Leaf) { return $path }
        }
    }
    return (Get-Command $File -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
}
if ($UseGoldenBase) {
    if (!$ovaExists -or $RebuildGoldenBase) {
        $buildSubnet = if ($Subnet) { $base } else { $gateway -replace '\.\d+$', '' }
        $buildParams = @{
            OutputOvaPath = $BaseOvaPath
            SourceOvaUrl = $BaseOvaUrl
            SkipOvaChecksum = $SkipOvaChecksum
            BuildIp = "$buildSubnet.250"
            Gateway = $gateway
            PrefixLength = $PrefixLength
            DnsServers = $DnsServers
            SwitchToBridged = !$NoBridged
            GuestUser = $defaults.guest_user
            GuestPassword = $env:VM_PASSWORD
            Force = $RebuildGoldenBase
        }
        & (Join-Path $PSScriptRoot 'build-base-ova.ps1') @buildParams
    }
} elseif (!$ovaExists) {
    $BaseOvaPath = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($BaseOvaPath)
    [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($BaseOvaPath)) | Out-Null
    $part = "$BaseOvaPath.part"
    try {
        if (Get-Command curl.exe -CommandType Application -ErrorAction SilentlyContinue) {
            curl.exe -fsSL --retry 3 --retry-delay 3 -o $part $BaseOvaUrl
            if ($LASTEXITCODE -ne 0) { throw "OVA download failed (curl exit $LASTEXITCODE)" }
        } else {
            Invoke-WebRequest -UseBasicParsing -Uri $BaseOvaUrl -OutFile $part
        }

        if (!$SkipOvaChecksum) {
            $uri = [uri]$BaseOvaUrl
            $sumsUrl = [uri]::new($uri, 'SHA256SUMS')
            $fileName = [IO.Path]::GetFileName($uri.LocalPath)
            $response = Invoke-WebRequest -UseBasicParsing -Uri $sumsUrl
            $sums = [Text.Encoding]::UTF8.GetString($response.RawContentStream.ToArray())
            $pattern = '(?m)^([a-fA-F0-9]{64})[ \t]+\*?' + [regex]::Escape($fileName) + '\r?$'
            if ($sums -cnotmatch $pattern) { throw "No SHA256 checksum for $fileName in $sumsUrl" }
            $expected = $Matches[1]
            if ((Get-FileHash -Algorithm SHA256 -LiteralPath $part).Hash -ne $expected) {
                throw "SHA256 mismatch for $fileName"
            }
        }
        [IO.File]::Move($part, $BaseOvaPath)
    } catch {
        Remove-Item -LiteralPath $part -Force -ErrorAction SilentlyContinue
        throw
    }
}
$config = @{
    Ova = (Resolve-Path -LiteralPath $BaseOvaPath).Path
    Root = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($VmRootDir)
    Bootstrap = Join-Path $PSScriptRoot 'bootstrap-vm.ps1'
    Ovf = Find-Tool 'ovftool.exe'
    Run = Find-Tool 'vmrun.exe'
    User = $defaults.guest_user
    Bridge = $bridge
    SkipCommonPackages = [bool]$UseGoldenBase
    Gateway = $gateway
    PrefixLength = $PrefixLength
    DnsServers = $DnsServers
    SkipExisting = [bool]$SkipExisting
    ForceOverwrite = [bool]$ForceOverwrite
    SkipHealth = [bool]$SkipHealthCheck
    Secrets = $SecretsDir
    IPs = $ips
}
$config.Logs = Join-Path $config.Root 'logs'
[IO.Directory]::CreateDirectory($config.Logs) | Out-Null

$results = @{}
function Invoke-Batch($Machines, [string]$Part) {
    $jobCfg = $config
    $queue = New-Object System.Collections.Queue
    foreach ($item in $Machines) { $queue.Enqueue($item) }
    $jobs = @{}
    try {
        while ($queue.Count -or $jobs.Count) {
            while ($queue.Count -and $jobs.Count -lt $MaxParallel) {
                $vm = $queue.Dequeue()
                Write-Host "Phase $($vm.phase) $($vm.name) [$Part]"
                $job = Start-Job -FilePath $workerScript -ArgumentList @($vm, $jobCfg, $part) -Name $vm.name
                $jobs[$job.Id] = $job
            }
            $done = Wait-Job -Job @($jobs.Values) -Any
            $row = Receive-Job -Job $done -ErrorAction SilentlyContinue
            if (!$row.Status) {
                $row = [pscustomobject]@{ Status = 'Failed (job)'; Health = 'Skipped'; Seconds = 0 }
            }
            if ($Part -eq 'resume') { $row.Seconds += $results[$done.Name].Seconds }
            $results[$done.Name] = $row
            Write-Host "$($done.Name) $($row.Status)"
            $jobs.Remove($done.Id)
            Remove-Job -Job $done
        }
    } finally {
        foreach ($job in $jobs.Values) { Remove-Job -Job $job -Force }
    }
}

foreach ($phase in ($selected.phase | Sort-Object -Unique)) {
    $batch = @($selected | Where-Object phase -eq $phase)
    # HDFS 쓰기 전에 NameNode와 DataNode를 먼저 시작한다. 병렬도 1에서도 동일하다.
    $master = $batch | Where-Object name -eq 'master-01'
    $hadoop = @($batch | Where-Object name -In $nodes.name)
    $config.ShareKey = $master -and $hadoop.Count -gt 1
    $config.ShareCa = 'es-01' -in $batch.name -and 'kafka-01' -in $batch.name
    if ($master) { Invoke-Batch $master 'base' }
    $other = @($batch | Where-Object name -NotIn $nodes.name)
    if ($config.ShareCa) {
        Invoke-Batch ($other | Where-Object name -ne 'kafka-01') 'full'
        $config.EsCa = $results['es-01'].PublicFile
        Invoke-Batch ($other | Where-Object name -eq 'kafka-01') 'full'
    } else {
        Invoke-Batch $other 'full'
    }
    $peers = @($hadoop | Where-Object name -ne 'master-01')
    if ($config.ShareKey) {
        Invoke-Batch $peers 'base'
        $ready = @($hadoop | Where-Object { $results[$_.name].Status -eq 'OK' })
        $config.MasterKey = $results['master-01'].PublicFile
        $config.HadoopHosts = ($ready | ForEach-Object { "$($_.name) $($_.ip)" }) -join ' '
        Invoke-Batch ($ready | Where-Object name -like 'worker-*') 'resume'
        Invoke-Batch ($ready | Where-Object name -eq 'master-01') 'resume'
        Invoke-Batch ($ready | Where-Object name -eq 'gw-01') 'resume'
    } else {
        if ($master -and $results['master-01'].Status -eq 'OK') { Invoke-Batch $master 'resume' }
        Invoke-Batch $peers 'full'
    }
    if (!$ContinueOnError -and ($results.Values | Where-Object Status -ne 'OK')) { break }
}

$summary = foreach ($item in $plan) {
    $result = $results[$item.VM]
    if (!$result) {
        $result = [pscustomobject]@{ Status = 'Skipped (previous phase failed)'; Health = 'Skipped'; Seconds = 0 }
    }
    [pscustomobject]@{
        VM = $item.VM
        IP = $item.IP
        Roles = $item.Roles
        Health = $result.Health
        Duration = [TimeSpan]::FromSeconds($result.Seconds).ToString('hh\:mm\:ss')
        Status = $result.Status
    }
}
$summary | Format-Table -AutoSize | Out-String -Width 240
Write-Host "Logs: $($config.Logs)"
if ($summary | Where-Object Status -ne 'OK') { exit 1 }
