<#
.SYNOPSIS
    Ubuntu 24.04 Standard Cloud Image를 Cloud-Init(guestinfo)으로 초기화하고
    공통 설정과 선택한 역할을 적용합니다. -SkipCommon은 초기화된 VM에 역할만 추가합니다.

.EXAMPLE
    # 1) Cloud-Init 초기화 및 공통 설정 (IP + 호스트명 + SSH)
    $env:VM_PASSWORD = "<비밀번호>"
    .\infra\vm-bootstrap\bootstrap-vm.ps1 `
        -VmxPath "C:\Users\Playdata\Documents\Virtual Machines\test\test.vmx" `
        -Ip "192.168.0.175" `
        -VmHostname "test-01" `
        -SwitchToBridged

.EXAMPLE
    # 2) 공통 세팅과 FastAPI 설치 및 설정 실행
    $env:VM_PASSWORD = "<비밀번호>"
    .\infra\vm-bootstrap\bootstrap-vm.ps1 `
        -VmxPath "C:\Users\Playdata\Documents\Virtual Machines\fastapi-01\fastapi-01.vmx" `
        -Ip "192.168.0.167" `
        -VmHostname "fastapi-01" `
        -Role "fastapi" `
        -SwitchToBridged

.EXAMPLE
    # 3) 초기화된 VM에 역할 추가 (기존 Node Exporter 유지)
    $env:VM_PASSWORD = "<비밀번호>"
    .\infra\vm-bootstrap\bootstrap-vm.ps1 `
        -VmxPath "C:\Users\Playdata\Documents\Virtual Machines\fastapi-01\fastapi-01.vmx" `
        -Ip "192.168.0.167" `
        -VmHostname "fastapi-01" `
        -Role "nginx" -SkipCommon -SkipNodeExporter
#>

[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$VmxPath,

    [Parameter(Mandatory = $true)]
    [string]$Ip,

    [Parameter(Mandatory = $true)]
    [string]$VmHostname,

    [string]$Gateway = "192.168.0.1",

    [ValidateSet("none", "haproxy", "nginx", "fastapi", "db", "es", "kafka", "mongo", "minio", "debezium", "kafka-sink", "mediamtx", "hadoop-master", "hadoop-worker", "hadoop-gateway", "spark-gateway", "spark-history", "spark-worker", "hive-metastore", "spark-hive", "zookeeper", "node-exporter", "prometheus", "grafana", "ids-sensor")]
    [string]$Role = "none",

    [string]$GuestUser = "test",

    [string]$GuestPassword = $env:VM_PASSWORD,

    [switch]$SwitchToBridged,

    [switch]$AllowRootSsh,

    [string]$RootPassword = $env:ROOT_PASSWORD,

    [switch]$SkipNodeExporter,

    [int]$Cpu = 0,

    [int]$RamMB = 0,

    [hashtable]$RoleEnv = @{},

    [switch]$SkipCommon,

    [ValidateRange(8, 30)][int]$PrefixLength = 24,

    [string[]]$DnsServers = @("8.8.8.8", "1.1.1.1"),

    [switch]$AutoStart,

    [ValidateRange(0, 999)][int]$AutoStartOrder = 0
)

$ErrorActionPreference = "Stop"

$DnsServers = @(($DnsServers -split ',') | ForEach-Object { $_.Trim() })
if (!$DnsServers.Count) { throw "Missing DNS servers" }
foreach ($server in $DnsServers) {
    if ($server -notmatch '^(0|[1-9][0-9]{0,2})(\.(0|[1-9][0-9]{0,2})){3}\z' -or !($server -as [ipaddress])) {
        throw "Invalid DNS IPv4 address"
    }
}

if ($Ip -notmatch '^\d{1,3}(\.\d{1,3}){3}$') {
    throw "올바른 IPv4 주소가 아닙니다: $Ip"
}
if ($Gateway -notmatch '^\d{1,3}(\.\d{1,3}){3}$') {
    throw "올바른 게이트웨이 IPv4 주소가 아닙니다: $Gateway"
}
if ($VmHostname -notmatch '^[a-zA-Z0-9][a-zA-Z0-9-]{0,62}$') {
    throw "올바른 호스트명이 아닙니다(영문/숫자/하이픈만 허용): $VmHostname"
}
foreach ($k in $RoleEnv.Keys) {
    if ($k -notmatch '^[A-Z][A-Z0-9_]*$') {
        throw "올바른 환경변수 이름이 아닙니다: $k"
    }
}

if (-not (Test-Path -LiteralPath $VmxPath)) {
    throw "VMX 파일을 찾을 수 없습니다: $VmxPath"
}
# vmrun list의 절대 경로와 비교
$VmxPath = (Resolve-Path -LiteralPath $VmxPath).Path

if ([string]::IsNullOrEmpty($GuestPassword)) {
    $sec = Read-Host "게스트 리눅스 계정($GuestUser) 비밀번호 입력" -AsSecureString
    $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)
    try {
        $GuestPassword = [Runtime.InteropServices.Marshal]::PtrToStringAuto($bstr)
    } finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
    }
}

$vmrun = @(
    "C:\Program Files\VMware\VMware Workstation\vmrun.exe",
    "C:\Program Files (x86)\VMware\VMware Workstation\vmrun.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1

if (-not $vmrun) {
    $vmrun = (Get-Command vmrun.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1).Source
}
if (-not $vmrun) {
    throw "vmrun.exe를 찾을 수 없습니다. VMware Workstation 설치 경로를 확인해 주세요."
}

$scriptDir = $PSScriptRoot
$repoRoot = Split-Path (Split-Path $scriptDir -Parent) -Parent

function Invoke-Vmrun([string[]]$VmArgs) {
    $maxAttempts = 3
    for ($attempt = 1; $attempt -le $maxAttempts; $attempt++) {
        $out = & $vmrun @VmArgs 2>&1
        if ($LASTEXITCODE -eq 0) {
            return $out
        }
        $msg = ($out | Out-String)
        if ($attempt -lt $maxAttempts -and ($msg -match 'Invalid user name or password|VMware Tools is not running|cannot be completed')) {
            Start-Sleep -Seconds 3
            continue
        }
        throw "vmrun 실행 실패 (exit code: $LASTEXITCODE): $msg"
    }
}

function Test-VmRunning([string]$Path) {
    $running = Invoke-Vmrun @("list")
    return ($running -contains $Path)
}

# 1. 최초 부팅에 필요한 VMX 설정과 Cloud-Init 데이터 반영
if (-not $SkipCommon) {
    Write-Host "[1/4] VMX 설정을 반영합니다 (Bridged=$SwitchToBridged, Cpu=$Cpu, RamMB=$RamMB)..." -ForegroundColor Cyan
    if (Test-VmRunning $VmxPath) {
        Write-Host "  - VM 정상 종료(soft) 중..."
        & $vmrun stop $VmxPath soft | Out-Null
        for ($i = 0; $i -lt 10; $i++) {
            Start-Sleep -Seconds 2
            if (-not (Test-VmRunning $VmxPath)) { break }
        }
        if (Test-VmRunning $VmxPath) {
            throw "VM이 정상 종료되지 않았습니다. 데이터 손실 방지를 위해 강제 종료하지 않고 중단합니다. 수동 종료 후 다시 실행하세요."
        }
    }

    # 종료 완료 후 최신 VMX를 다시 읽고 백업 생성 (UTF-8 유지)
    Copy-Item -LiteralPath $VmxPath -Destination "${VmxPath}.bak" -Force
    $vmxText = Get-Content -LiteralPath $VmxPath -Raw -Encoding UTF8

    if ($SwitchToBridged) {
        if ($vmxText -match 'ethernet0\.connectionType\s*=') {
            $vmxText = $vmxText -replace 'ethernet0\.connectionType\s*=\s*"[^"]*"', 'ethernet0.connectionType = "bridged"'
        } else {
            $vmxText += "`r`nethernet0.connectionType = `"bridged`"`r`n"
        }
    }
    if ($Cpu -gt 0) {
        if ($vmxText -match 'numvcpus\s*=') {
            $vmxText = $vmxText -replace 'numvcpus\s*=\s*"[^"]*"', "numvcpus = `"$Cpu`""
        } else {
            $vmxText += "`r`nnumvcpus = `"$Cpu`"`r`n"
        }
    }
    if ($RamMB -gt 0) {
        if ($vmxText -match 'memsize\s*=') {
            $vmxText = $vmxText -replace 'memsize\s*=\s*"[^"]*"', "memsize = `"$RamMB`""
        } else {
            $vmxText += "`r`nmemsize = `"$RamMB`"`r`n"
        }
    }
    # Ubuntu Cloud 이미지 최초 부팅용 VMware guestinfo 설정
    $metaData = @"
instance-id: "$VmHostname"
local-hostname: "$VmHostname"
network:
  version: 2
  ethernets:
    primary:
      match:
        name: "en*"
      dhcp4: false
      addresses: ["$Ip/$PrefixLength"]
      routes:
        - to: default
          via: $Gateway
      nameservers:
        addresses: [$($DnsServers -join ', ')]
"@
    $yamlPassword = $GuestPassword.Replace("'", "''")
    $userData = @"
#cloud-config
users:
  - name: '$($GuestUser.Replace("'", "''"))'
    sudo: ALL=(ALL) NOPASSWD:ALL
    groups: sudo
    shell: /bin/bash
    lock_passwd: false
    plain_text_passwd: '$yamlPassword'
ssh_pwauth: true
chpasswd: { expire: false }
package_update: false
"@
    $meta64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($metaData.Replace("`r", "")))
    $user64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($userData.Replace("`r", "")))
    $vmxText = $vmxText -replace '(?m)^[ \t]*(?:guestinfo\.(?:metadata|userdata)[^=\r\n]*|msg\.autoAnswer[ \t]*)=.*(?:\n|$)', ''
    $vmxText = $vmxText.TrimEnd("`r", "`n") + @"

guestinfo.metadata.encoding = "base64"
guestinfo.metadata = "$meta64"
guestinfo.userdata.encoding = "base64"
guestinfo.userdata = "$user64"
msg.autoAnswer = "TRUE"

"@
    [System.IO.File]::WriteAllText($VmxPath, $vmxText, [System.Text.UTF8Encoding]::new($false))
}

if (-not $SkipCommon -or -not (Test-VmRunning $VmxPath)) {
    Write-Host "  - VM 부팅 중..."
    Invoke-Vmrun @("start", $VmxPath, "nogui") | Out-Null
    Write-Host "  - VMware Tools 준비 대기 중..."
    Invoke-Vmrun @("getGuestIPAddress", $VmxPath, "-wait") | Out-Null
} else {
    Write-Host "[1/4] VM 실행 상태 확인 완료" -ForegroundColor Cyan
}

$escapedGuestPw = $GuestPassword.Replace("'", "'""'""'")

if (-not $SkipCommon) {
    Write-Host "  - cloud-init 완료 대기 중..."
    # VMware Tools 실행 직후에는 게스트 계정 생성이 끝나지 않을 수 있음
    for ($attempt = 1; $attempt -le 5; $attempt++) {
        try {
            Invoke-Vmrun @("-gu", $GuestUser, "-gp", $GuestPassword, "runScriptInGuest", $VmxPath, "/bin/bash", "cloud-init status --wait") | Out-Null
            break
        } catch {
            if ($attempt -eq 5) { throw }
            Start-Sleep -Seconds 3
        }
    }
}

# 2. 게스트에 공통 스크립트 복사 및 실행
Invoke-Vmrun @("-gu", $GuestUser, "-gp", $GuestPassword, "runScriptInGuest", $VmxPath, "/bin/bash", "mkdir -p /tmp/vm-bootstrap") | Out-Null
if (-not $SkipCommon) {
    Write-Host "[2/4] 공통 세팅 스크립트(00-common.sh) 전송 및 실행..." -ForegroundColor Cyan
    Invoke-Vmrun @("-gu", $GuestUser, "-gp", $GuestPassword, "copyFileFromHostToGuest", $VmxPath, (Join-Path $scriptDir "00-common.sh"), "/tmp/vm-bootstrap/00-common.sh") | Out-Null

    $allowRootFlag = if ($AllowRootSsh) { "true" } else { "false" }
    $rootPasswordEnv = if ($AllowRootSsh -and $RootPassword) {
        $escapedRootPw = $RootPassword.Replace("'", "'""'""'")
        "export ROOT_PASSWORD='$escapedRootPw'"
    } else { "" }
    $skipPackages = ($RoleEnv['SKIP_COMMON_PACKAGES'] -eq 'true').ToString().ToLowerInvariant()
    $commonCmd = (@"
sed -i 's/\r$//' /tmp/vm-bootstrap/00-common.sh
chmod +x /tmp/vm-bootstrap/00-common.sh
export NET_PREFIX='$PrefixLength'
export DNS_SERVERS='$($DnsServers -join ",")'
export ALLOW_ROOT_SSH='$allowRootFlag'
export SKIP_COMMON_PACKAGES='$skipPackages'
$rootPasswordEnv
export NEEDRESTART_MODE=l
printf '%s\n' '$escapedGuestPw' | sudo -S -E bash /tmp/vm-bootstrap/00-common.sh '$Ip' '$VmHostname' '$Gateway' > /tmp/vm-bootstrap/common.log 2>&1
"@ -replace "`r", "")
    $commonRc = 0
    & $vmrun -gu $GuestUser -gp $GuestPassword runScriptInGuest $VmxPath /bin/bash $commonCmd | Out-Null
    $commonRc = $LASTEXITCODE

    $localCommonLog = Join-Path $env:TEMP "vm-bootstrap-common-${VmHostname}-${PID}.log"
    & $vmrun -gu $GuestUser -gp $GuestPassword copyFileFromGuestToHost $VmxPath "/tmp/vm-bootstrap/common.log" $localCommonLog | Out-Null
    Get-Content -LiteralPath $localCommonLog -Encoding UTF8
    Remove-Item -LiteralPath $localCommonLog -Force -ErrorAction SilentlyContinue
    if ($commonRc -ne 0) {
        throw "공통 세팅(00-common.sh) 실행 실패 (exit code: $commonRc)"
    }
}

# 3. 역할별 스크립트 실행 (선택)
if ($Role -ne "none") {
    $roleMap = @{
        "haproxy" = "01-haproxy.sh"
        "nginx"   = "02-nginx.sh"
        "fastapi" = "03-fastapi.sh"
        "db"      = "04-db.sh"
        "es"      = "05-es.sh"
        "kafka"   = "06-kafka.sh"
        "mongo"   = "07-mongo.sh"
        "minio"   = "08-minio.sh"
        "debezium"   = "09-debezium.sh"
        "kafka-sink" = "10-kafka-sink-plugins.sh"
        "mediamtx"       = "11-mediamtx.sh"
        "hadoop-master"  = "12-hadoop.sh"
        "hadoop-worker"  = "12-hadoop.sh"
        "hadoop-gateway" = "12-hadoop.sh"
        "spark-gateway"  = "13-spark.sh"
        "spark-history"  = "13-spark.sh"
        "spark-worker"   = "13-spark.sh"
        "hive-metastore" = "14-hive-metastore.sh"
        "spark-hive"     = "14-hive-metastore.sh"
        "zookeeper"      = "15-zookeeper.sh"
        "node-exporter"  = "16-node-exporter.sh"
        "prometheus"     = "17-prometheus.sh"
        "grafana"        = "18-grafana.sh"
        "ids-sensor"     = "19-ids-sensor.sh"
    }
    # 역할별 추가 환경변수 구성 (VM_IP 기본 주입, needrestart의 vgauth 재시작 방지)
    $envLines = @("export VM_IP='$Ip'", "export VM_HOSTNAME='$VmHostname'", "export NEEDRESTART_MODE=l")
    if ($Role -eq "hadoop-master") {
        $envLines += "export HADOOP_ROLE='master'"
    } elseif ($Role -eq "hadoop-worker") {
        $envLines += "export HADOOP_ROLE='worker'"
    } elseif ($Role -eq "hadoop-gateway") {
        $envLines += "export HADOOP_ROLE='gateway'"
    } elseif ($Role -eq "spark-gateway") {
        $envLines += "export SPARK_ROLE='gateway'"
    } elseif ($Role -eq "spark-history") {
        $envLines += "export SPARK_ROLE='history'"
    } elseif ($Role -eq "spark-worker") {
        $envLines += "export SPARK_ROLE='worker'"
    } elseif ($Role -eq "hive-metastore") {
        $envLines += "export HIVE_ROLE='server'"
    } elseif ($Role -eq "spark-hive") {
        $envLines += "export HIVE_ROLE='client'"
    }
    foreach ($k in $RoleEnv.Keys) {
        $val = [string]$RoleEnv[$k]
        $escaped = $val.Replace("'", "'""'""'")
        $envLines += "export $k='$escaped'"
    }

    $snapshots = switch ($Role) {
        "db"       { "backend\user\sql\001_schema.sql" }
        "haproxy"  { "infra\haproxy\haproxy.cfg" }
        "nginx"    { "infra\nginx\nginx.conf" }
        "mediamtx" { "infra\mediamtx\mediamtx.yml", "infra\mediamtx\mediamtx.service" }
        "prometheus" { "tests\load\monitoring\prometheus.local.yml", "tests\load\monitoring\enshora-benchmark-dashboard.json" }
        "ids-sensor" { "infra\security\snort\snort.lua", "infra\security\snort\rules\local.rules" }
        "grafana" {
            "infra\monitoring\grafana\dashboards\01-service-slo-red.json",
            "infra\monitoring\grafana\dashboards\02-data-mlops-pipeline.json",
            "infra\monitoring\grafana\dashboards\03-datastore.json",
            "infra\monitoring\grafana\dashboards\04-host-deep-dive-use.json",
            "infra\monitoring\grafana\dashboards\05-cluster-overview-all-hosts.json",
            "infra\monitoring\grafana\alerting\enshora-down-alerts.yml"
        }
    }
    foreach ($snapshot in $snapshots) {
        $file = Join-Path $repoRoot $snapshot
        if ($Role -ne "mediamtx" -and -not (Test-Path -LiteralPath $file -PathType Leaf)) { continue }
        $name = Split-Path $file -Leaf
        Invoke-Vmrun @("-gu", $GuestUser, "-gp", $GuestPassword, "copyFileFromHostToGuest", $VmxPath, $file, "/tmp/vm-bootstrap/$name") | Out-Null
        Invoke-Vmrun @("-gu", $GuestUser, "-gp", $GuestPassword, "runScriptInGuest", $VmxPath, "/bin/bash", "sed -i 's/\r$//' /tmp/vm-bootstrap/$name") | Out-Null
    }

    $roleFiles = @($roleMap[$Role])
    if (-not $SkipNodeExporter -and $Role -ne "node-exporter") {
        $roleFiles += $roleMap["node-exporter"]
    }
    foreach ($roleFile in $roleFiles) {
        $rolePath = Join-Path $scriptDir $roleFile
        Write-Host "[3/4] 역할 스크립트($roleFile) 전송 및 실행..." -ForegroundColor Cyan
        Invoke-Vmrun @("-gu", $GuestUser, "-gp", $GuestPassword, "copyFileFromHostToGuest", $VmxPath, $rolePath, "/tmp/vm-bootstrap/$roleFile") | Out-Null
        $envBlock = if ($roleFile -eq $roleMap["node-exporter"] -and $Role -ne "node-exporter") {
            "export NEEDRESTART_MODE=l"
        } else {
            $envLines -join "`n"
        }
        $roleCmd = (@"
sed -i 's/\r$//' /tmp/vm-bootstrap/$roleFile
chmod +x /tmp/vm-bootstrap/$roleFile
$envBlock
printf '%s\n' '$escapedGuestPw' | sudo -S -E bash /tmp/vm-bootstrap/$roleFile > /tmp/vm-bootstrap/role.log 2>&1
"@ -replace "`r", "")
        & $vmrun -gu $GuestUser -gp $GuestPassword runScriptInGuest $VmxPath /bin/bash $roleCmd | Out-Null
        $roleRc = $LASTEXITCODE

        $localRoleLog = Join-Path $env:TEMP "vm-bootstrap-role-${VmHostname}-${PID}.log"
        & $vmrun -gu $GuestUser -gp $GuestPassword copyFileFromGuestToHost $VmxPath "/tmp/vm-bootstrap/role.log" $localRoleLog | Out-Null
        Get-Content -LiteralPath $localRoleLog -Encoding UTF8
        Remove-Item -LiteralPath $localRoleLog -Force -ErrorAction SilentlyContinue
        if ($roleRc -ne 0) {
            throw "역할 스크립트($roleFile) 실행 실패 (exit code: $roleRc)"
        }
    }
} else {
    Write-Host "[3/4] 역할 설치 생략 (-Role none)" -ForegroundColor Gray
}

# 4. 게스트 임시 파일 정리 및 디스크 동기화(sync)
Write-Host "[4/4] 게스트 임시 파일 정리 및 디스크 동기화..." -ForegroundColor Cyan
Invoke-Vmrun @("-gu", $GuestUser, "-gp", $GuestPassword, "runScriptInGuest", $VmxPath, "/bin/bash", "rm -rf /tmp/vm-bootstrap && sync") | Out-Null

# 선택 사항: 호스트 부팅 시 VMware Workstation 자동 시작 등록
if ($AutoStart) {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = [Security.Principal.WindowsPrincipal]::new($identity)
    if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        Write-Warning "vmautostart.xml 및 VmwareAutostartService 설정에는 관리자 권한으로 실행한 PowerShell이 필요합니다. 자동 시작 등록을 건너뜁니다."
    } else {
        $xmlPath = "C:\ProgramData\VMware\VMware Workstation\vmautostart.xml"
        [IO.Directory]::CreateDirectory((Split-Path -Parent $xmlPath)) | Out-Null
        $hasBom = $false
        if (Test-Path -LiteralPath $xmlPath) {
            $bytes = [IO.File]::ReadAllBytes($xmlPath)
            $hasBom = $bytes[0] -eq 0xEF -and $bytes[1] -eq 0xBB -and $bytes[2] -eq 0xBF
            if (-not (Test-Path -LiteralPath "$xmlPath.bak")) {
                [IO.File]::Copy($xmlPath, "$xmlPath.bak")
            }
            [xml]$config = [IO.File]::ReadAllText($xmlPath)
        } else {
            [xml]$config = "<ConfigRoot><AutoStartOrder/></ConfigRoot>"
        }

        $order = $config.SelectSingleNode("/ConfigRoot/AutoStartOrder")
        if (-not $order) {
            throw "vmautostart.xml에 ConfigRoot/AutoStartOrder가 없습니다."
        }
        $paths = [Collections.Generic.List[string]]::new()
        foreach ($node in $order.SelectNodes("e/vmxpath")) {
            if ($node.InnerText -ine $VmxPath) {
                $paths.Add($node.InnerText)
            }
        }
        $position = $AutoStartOrder
        if ($position -eq 0 -or $position -gt ($paths.Count + 1)) {
            $position = $paths.Count + 1
        }
        $paths.Insert($position - 1, $VmxPath)

        # id는 0부터, startOrder는 1부터 다시 매깁니다.
        $order.RemoveAll()
        for ($i = 0; $i -lt $paths.Count; $i++) {
            $entry = $config.CreateElement("e")
            $entry.SetAttribute("id", [string]$i)
            $entry.InnerXml = "<vmxpath/><startOrder/>"
            $entry.SelectSingleNode("vmxpath").InnerText = $paths[$i]
            $entry.SelectSingleNode("startOrder").InnerText = [string]($i + 1)
            [void]$order.AppendChild($entry)
        }

        $settings = [System.Xml.XmlWriterSettings]::new()
        $settings.Indent = $true
        $settings.Encoding = [Text.UTF8Encoding]::new($hasBom)
        $writer = [System.Xml.XmlWriter]::Create($xmlPath, $settings)
        try {
            $config.Save($writer)
        } finally {
            $writer.Dispose()
        }
        $null = [xml][IO.File]::ReadAllText($xmlPath)

        if (Get-Service -Name VmwareAutostartService -ErrorAction SilentlyContinue) {
            Set-Service -Name VmwareAutostartService -StartupType Automatic
        }
        Write-Host "자동 시작 등록 완료: $VmxPath (순서: $position)" -ForegroundColor Green
    }
}

Write-Host ""
Write-Host "완료! SSH 접속 테스트: ssh ${GuestUser}@${Ip}" -ForegroundColor Green
