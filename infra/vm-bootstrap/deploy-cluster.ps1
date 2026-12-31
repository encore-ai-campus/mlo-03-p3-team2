[CmdletBinding()]
param(
    [string]$InventoryPath,
    [string]$BaseOvaPath,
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
    [string[]]$DnsServers = @()
)
$ErrorActionPreference = "Stop"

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
if ($DryRun) {
    Write-Output "VMs=$($selected.Count) Gateway=$gateway Prefix=/$PrefixLength DNS=$($DnsServers -join ',') Bridged=$bridge Mode=CloudInit Health=$(!$SkipHealthCheck)"
    $plan | Format-Table -AutoSize | Out-String -Width 300
    return
}

if (!$BaseOvaPath -or !$VmRootDir) { throw "BaseOvaPath and VmRootDir are required" }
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
$config = @{
    Ova = (Resolve-Path -LiteralPath $BaseOvaPath).Path
    Root = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($VmRootDir)
    Bootstrap = Join-Path $PSScriptRoot 'bootstrap-vm.ps1'
    Ovf = Find-Tool 'ovftool.exe'
    Run = Find-Tool 'vmrun.exe'
    User = $defaults.guest_user
    Bridge = $bridge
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

$provision = {
    param($vm, $cfg, $part)
    $ErrorActionPreference = 'Stop'
    $name = $vm.name
    $log = Join-Path $cfg.Logs "$name.log"
    $auth = @('-gu', $cfg.User, '-gp', $env:VM_PASSWORD)
    $timer = [Diagnostics.Stopwatch]::StartNew()
    $publicFile = $null
    $health = 'Skipped'
    $stage = 'import'
    function Write-Stage([string]$Message) {
        Add-Content -LiteralPath $log -Value "$(Get-Date -Format s) $Message" -Encoding UTF8
    }
    function Invoke-Guest([string]$Command) {
        & $cfg.Run @auth runScriptInGuest $vmx /bin/bash ("set -e" + [char]10 + $Command) *> $null
        if ($LASTEXITCODE) { throw 'Guest command failed' }
    }
    function Invoke-VerifiedGuest([string]$Command) {
        # vmrun 버전에 따라 게스트 종료 코드가 전달되지 않아 성공 파일까지 확인한다.
        $marker = "/tmp/$([guid]::NewGuid())"
        $local = Join-Path $cfg.Logs "$name.health"
        Invoke-Guest "$Command; touch $marker"
        & $cfg.Run @auth copyFileFromGuestToHost $vmx $marker $local *> $null
        if ($LASTEXITCODE) { throw 'Guest step failed' }
        Invoke-Guest "rm -f $marker"
        Remove-Item -LiteralPath $local -Force
    }
    function Read-PublicFile([string]$Path, [switch]$Optional) {
        $tmp = "/tmp/$([guid]::NewGuid())"
        $local = Join-Path $cfg.Logs ([guid]::NewGuid().ToString())
        Invoke-Guest "umask 077 && mkdir $tmp"
        try {
            $copy = "sudo -n cat $Path > $tmp/file"
            if ($Optional) { $copy = "if sudo -n test -f $Path; then $copy; else touch $tmp/file; fi" }
            Invoke-VerifiedGuest $copy
            & $cfg.Run @auth copyFileFromGuestToHost $vmx "$tmp/file" $local *> $null
            if ($LASTEXITCODE) { throw 'Public file copy failed' }
            $bytes = [IO.File]::ReadAllBytes($local)
            if (!$bytes.Length -and !$Optional) { throw 'Empty public file' }
            return [Convert]::ToBase64String($bytes)
        } finally {
            Remove-Item -LiteralPath $local -Force -ErrorAction SilentlyContinue
            Invoke-Guest "rm -f $tmp/file && rmdir $tmp"
        }
    }
    function Install-Secret([string]$Source, [string]$Install) {
        $tmp = "/tmp/$([guid]::NewGuid())"
        Invoke-Guest "umask 077 && mkdir $tmp"
        try {
            & $cfg.Run @auth copyFileFromHostToGuest $vmx $Source "$tmp/file" *> $null
            if ($LASTEXITCODE) { throw 'Secret copy failed' }
            Invoke-Guest "cd $tmp && $Install"
        } finally {
            Invoke-Guest "rm -f $tmp/file && rmdir $tmp"
        }
    }
    try {
        $dir = Join-Path $cfg.Root $name
        $paths = @("$dir\$name\$name.vmx", "$dir\$name.vmx")
        $existing = @($paths | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf })
        if ($part -ne 'resume' -and !($cfg.SkipExisting -and $existing.Count)) {
            if ($existing.Count -and !$cfg.ForceOverwrite) {
                $stage = 'VMX exists, use -SkipExisting or -ForceOverwrite'
                throw $stage
            }
            Write-Stage 'Import OVA'
            [IO.Directory]::CreateDirectory($dir) | Out-Null
            $options = @("--name=$name")
            if ($cfg.ForceOverwrite) { $options += '--overwrite' }
            & $cfg.Ovf @options $cfg.Ova $dir *> $null
            if ($LASTEXITCODE) { throw 'OVA import failed' }
        }
        $existing = @($paths | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf })
        if ($existing.Count -ne 1) { throw 'Missing or ambiguous VMX' }
        $vmx = $existing[0]
        if (!$cfg.Bridge -and $part -ne 'resume') {
            $vmxRaw = Get-Content -LiteralPath $vmx -Raw -Encoding UTF8
            if ($vmxRaw -match 'ethernet0\.connectionType\s*=') {
                $vmxRaw = [regex]::Replace($vmxRaw, 'ethernet0\.connectionType\s*=\s*"[^"]*"', 'ethernet0.connectionType = "nat"')
            } else {
                $vmxRaw += "`nethernet0.connectionType = `"nat`"`n"
            }
            [System.IO.File]::WriteAllText($vmx, $vmxRaw, (New-Object System.Text.UTF8Encoding($false)))
        }
        if ($part -eq 'resume' -and $cfg.MasterKey) {
            $stage = 'Hadoop SSH'
            Write-Stage $stage
            if ($name -ne 'master-01') {
                $keys = '/home/hadoop/.ssh/authorized_keys'
                Invoke-Guest "sudo -n chown hadoop:hadoop $keys && sudo -n chmod 600 $keys"
                $addKey = @'
set -e
cd /home/hadoop/.ssh
key=$(echo MASTER_KEY | base64 -d)
grep -Fqx -- "$key" authorized_keys || echo "$key" >> authorized_keys
'@
                $encoded = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($addKey.Replace('MASTER_KEY', $cfg.MasterKey).Replace("`r", '')))
                Invoke-VerifiedGuest "echo $encoded | base64 -d | sudo -n -u hadoop bash"
            }
            if ($name -in 'master-01','gw-01') {
                $scan = @'
set -e
cd /home/hadoop/.ssh
umask 077
tmp=$(mktemp)
trap 'rm -f "$tmp" "$tmp.old"' EXIT
if test -f known_hosts; then cat known_hosts > "$tmp"; fi
for host in HOST_LIST; do
    ssh-keygen -R "$host" -f "$tmp" >/dev/null
    ssh-keyscan -H "$host" >> "$tmp"
done
chmod 600 "$tmp"
mv -f "$tmp" known_hosts
'@
                $scan = $scan.Replace('HOST_LIST', $cfg.HadoopHosts).Replace("`r", '')
                $encoded = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($scan))
                Invoke-VerifiedGuest "echo $encoded | base64 -d | sudo -n -u hadoop bash"
            }
        }
        for ($i = 0; $i -lt $vm.roles.Count; $i++) {
            if ($part -eq 'resume' -and !$i) { continue }
            if ($part -eq 'base' -and $i) { break }
            $step = $vm.roles[$i]
            $stage = $step.role
            Write-Stage "Bootstrap $stage"
            if ($stage -eq 'kafka-sink' -and $cfg.EsCa) {
                $ca = '/etc/kafka/config/http_ca.crt'
                Invoke-VerifiedGuest "echo $($cfg.EsCa) | base64 -d | sudo -n install -D -m 644 /dev/stdin $ca"
                if ($env:ES_TRUSTSTORE_PASSWORD) {
                    $step.env['ES_CA_CERT_PATH'] = $ca
                    $step.env['ES_TRUSTSTORE_PASSWORD'] = $env:ES_TRUSTSTORE_PASSWORD
                } else {
                    Write-Warning "ES CA installed at $ca. Set ES_TRUSTSTORE_PASSWORD to build the Kafka truststore."
                }
            }
            $params = @{
                VmxPath = $vmx
                Ip = $vm.ip
                VmHostname = $name
                GuestUser = $cfg.User
                GuestPassword = $env:VM_PASSWORD
                Gateway = $cfg.Gateway
                Role = $step.role
                RoleEnv = $step.env
                SkipNodeExporter = ($i -gt 0 -or $vm.skip_node_exporter)
            }
            if (!$i) {
                $params.PrefixLength = $cfg.PrefixLength
                $params.DnsServers = $cfg.DnsServers
                $params.SwitchToBridged = $cfg.Bridge
                $params.Cpu = $vm.cpu
                $params.RamMB = $vm.ram_mb
                $params.AllowRootSsh = $vm.allow_root_ssh
            } else {
                $params.SkipCommon = $true
            }
            # 원본 출력과 예외에는 인증 정보가 포함될 수 있어 단계명만 기록한다.
            & $cfg.Bootstrap @params *> $null
            if ($stage -eq 'hadoop-worker') {
                Invoke-Guest "sudo -n -iu hadoop bash -c 'source /etc/profile.d/hadoop.sh && (pgrep -f [p]roc_datanode >/dev/null || hdfs --daemon start datanode)'"
            }
        }
        if ($name -eq 'db-01') {
            $stage = 'Hive database'
            Write-Stage $stage
            $sql = "CREATE DATABASE IF NOT EXISTS metastore;"
            $pw = $env:HIVE_DB_PASSWORD.Replace('\','\\').Replace("'","''")
            foreach ($peer in 'master-01','gw-01') {
                $addr = $cfg.IPs[$peer]
                $sql += "CREATE USER IF NOT EXISTS 'hive'@'$addr' IDENTIFIED BY '$pw';"
                $sql += "GRANT ALL ON metastore.* TO 'hive'@'$addr';"
            }
            $encoded = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($sql))
            Invoke-Guest "echo $encoded | base64 -d | sudo -n mariadb"
        }
        if ($part -ne 'resume' -and $cfg.Secrets) {
            $stage = 'secret installation'
            Write-Stage $stage
            $accounts = @('test', 'root')
            if ($name -in 'gw-01','master-01','worker-01','worker-02','worker-03') { $accounts += 'hadoop' }
            foreach ($account in $accounts) {
                if ($account -eq 'root' -and !$vm.allow_root_ssh) { continue }
                $candidates = if ($account -eq 'hadoop') {
                    @("$name\authorized_keys.hadoop", 'authorized_keys.hadoop', "$name\authorized_keys.test", 'authorized_keys.test', 'authorized_keys')
                } else {
                    @("$name\authorized_keys.$account", "authorized_keys.$account", 'authorized_keys')
                }
                $keys = foreach ($file in $candidates) {
                    $path = Join-Path $cfg.Secrets $file
                    if (Test-Path -LiteralPath $path -PathType Leaf) { $path; break }
                }
                if (!$keys) { continue }
                $merge = 'umask 077; mkdir -p ~/.ssh && chmod 700 ~/.ssh && touch ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys && tr -d \\015 < file > clean && (cat ~/.ssh/authorized_keys; echo; cat clean) | awk NF | sort -u > merged && cat merged > ~/.ssh/authorized_keys && rm merged clean'
                if ($account -eq 'root') {
                    $merge = "sudo -n -H bash -c '$merge'"
                } elseif ($account -eq 'hadoop') {
                    $merge = "sudo -n bash -c 'umask 077; install -d -o hadoop -g hadoop -m 700 /home/hadoop/.ssh; touch /home/hadoop/.ssh/authorized_keys; chown hadoop:hadoop /home/hadoop/.ssh/authorized_keys; chmod 600 /home/hadoop/.ssh/authorized_keys; tr -d \\015 < file > clean; (cat /home/hadoop/.ssh/authorized_keys; echo; cat clean) | awk NF | sort -u > merged; cat merged > /home/hadoop/.ssh/authorized_keys; chown hadoop:hadoop /home/hadoop/.ssh/authorized_keys; chmod 600 /home/hadoop/.ssh/authorized_keys; rm -f merged clean'"
                }
                Install-Secret $keys $merge
            }
            $store = Join-Path $cfg.Secrets 'es\elasticsearch.keystore'
            if ($name -eq 'es-01' -and (Test-Path -LiteralPath $store -PathType Leaf)) {
                Install-Secret $store 'sudo -n install -o root -g elasticsearch -m 660 file /etc/elasticsearch/elasticsearch.keystore && sudo -n systemctl restart elasticsearch'
            }
        }
        if ($name -eq 'haproxy-01') {
            $stage = 'HAProxy TLS'
            $pem = '/etc/haproxy/certs/myserver.pem'
            $source = if ($cfg.Secrets) { Join-Path $cfg.Secrets 'haproxy\myserver.pem' }
            $hasPem = $source -and (Test-Path -LiteralPath $source -PathType Leaf)
            if ($hasPem) {
                Install-Secret $source "sudo -n install -m 600 file $pem"
                Invoke-Guest "echo $pem | sudo -n tee /etc/haproxy/certs/cert-list.txt >/dev/null"
            }
            if (!$cfg.Bridge -and !$hasPem) {
                Write-Stage 'NAT lab: create temporary self-signed TLS certificate if absent'
                Invoke-Guest "sudo -n bash -c 'if ! test -f /etc/haproxy/certs/cert-list.txt; then umask 077; openssl req -x509 -newkey rsa:2048 -nodes -days 7 -subj /CN=$name -keyout $pem -out /etc/haproxy/certs/$name.crt && cat /etc/haproxy/certs/$name.crt >> $pem && rm /etc/haproxy/certs/$name.crt && echo $pem > /etc/haproxy/certs/cert-list.txt; fi'"
            }
            $targets = @{
                '164' = 'haproxy-01'
                '165' = 'nginx-01'
                '166' = 'nginx-02'
                '167' = 'fastapi-01'
                '168' = 'fastapi-02'
                '173' = 'mediamtx-01'
            }
            $rules = foreach ($suffix in $targets.Keys) {
                $address = $cfg.IPs[$targets[$suffix]]
                if (!$address) { throw "Missing HAProxy target: $($targets[$suffix])" }
                "-e 's/ 192[.]168[.]0[.]${suffix}:/ ${address}:/;t'"
            }
            Invoke-Guest "sudo -n sed -i $($rules -join ' ') /etc/haproxy/haproxy.cfg"
            Invoke-Guest 'if test -f /etc/haproxy/certs/cert-list.txt; then sudo -n haproxy -c -f /etc/haproxy/haproxy.cfg && sudo -n systemctl restart haproxy; fi'
        }
        if ($name -eq 'master-01' -and $part -eq 'base' -and $cfg.ShareKey) {
            $stage = 'Hadoop public key'
            $publicFile = Read-PublicFile '/home/hadoop/.ssh/id_ed25519.pub'
        }
        if ($name -eq 'es-01' -and $cfg.ShareCa) {
            $stage = 'ES CA'
            $publicFile = Read-PublicFile '/etc/elasticsearch/certs/http_ca.crt' -Optional
        }
        if (!$cfg.SkipHealth -and $part -ne 'base') {
            $stage = 'health'
            $health = 'Fail'
            $checks = @(
                foreach ($unit in $vm.health_checks.systemd) { "systemctl is-active --quiet $unit" }
                foreach ($port in $vm.health_checks.ports) { "ss -tlnH 'sport = :$port' | grep -q ." }
            )
            foreach ($check in $checks) { Write-Stage $check }
            if ($checks.Count) {
                $test = $checks -join ' && '
                Invoke-VerifiedGuest "for i in {1..30}; do if $test; then break; fi; if [ `$i -eq 30 ]; then exit 1; fi; sleep 2; done"
            }
            foreach ($command in $vm.health_checks.commands) {
                Write-Stage 'Functional health check'
                $encoded = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($command))
                $test = "echo $encoded | base64 -d | sudo -n timeout 5 bash"
                Invoke-VerifiedGuest "for i in {1..10}; do if $test; then break; fi; if [ `$i -eq 10 ]; then exit 1; fi; sleep 3; done"
            }
            $health = 'Pass'
        }
        $status = 'OK'
        Write-Stage "$part OK"
    } catch {
        $status = "Failed ($stage)"
        Write-Stage $status
    }
    [pscustomobject]@{ Status = $status; Health = $health; Seconds = $timer.Elapsed.TotalSeconds; PublicFile = $publicFile }
}

$results = @{}
function Invoke-Batch($Machines, [string]$Part) {
    $queue = New-Object System.Collections.Queue
    foreach ($item in $Machines) { $queue.Enqueue($item) }
    $jobs = @{}
    try {
        while ($queue.Count -or $jobs.Count) {
            while ($queue.Count -and $jobs.Count -lt $MaxParallel) {
                $item = $queue.Dequeue()
                Write-Host "Phase $($item.phase) $($item.name) [$Part]"
                $job = Start-Job -Name $item.name -ScriptBlock $provision -ArgumentList $item,$config,$Part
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
