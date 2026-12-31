[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$OutputOvaPath,
    [string]$SourceOvaPath = "",
    [string]$SourceOvaUrl = "https://cloud-images.ubuntu.com/noble/current/noble-server-cloudimg-amd64.ova",
    [switch]$SkipOvaChecksum,
    [string]$BuildDir = "",
    [string]$BuildIp = "192.168.0.250",
    [string]$Gateway = "192.168.0.2",
    [int]$PrefixLength = 24,
    [string[]]$DnsServers = @("8.8.8.8", "1.1.1.1"),
    [switch]$SwitchToBridged,
    [string]$GuestUser = "test",
    [string]$GuestPassword = $env:VM_PASSWORD,
    [int]$Cpu = 4,
    [int]$RamMB = 4096,
    [switch]$Force
)
$ErrorActionPreference = 'Stop'
$OutputOvaPath = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputOvaPath)
if (!$Force -and (Test-Path -LiteralPath $OutputOvaPath -PathType Leaf)) {
    Write-Host "OVA already exists: $OutputOvaPath"
    return
}

function Find-Tool([string]$File) {
    foreach ($base in @($env:ProgramFiles, [Environment]::GetFolderPath('ProgramFilesX86'))) {
        foreach ($sub in 'VMware Workstation','VMware Workstation\OVFTool','VMware OVF Tool') {
            $path = Join-Path $base "VMware\$sub\$File"
            if (Test-Path -LiteralPath $path -PathType Leaf) { return $path }
        }
    }
    return (Get-Command $File -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
}
$ovf = Find-Tool 'ovftool.exe'
$vmrun = Find-Tool 'vmrun.exe'
$bootstrap = Join-Path $PSScriptRoot 'bootstrap-vm.ps1'
if (!(Test-Path -LiteralPath $bootstrap -PathType Leaf)) { throw "Missing $bootstrap" }
if (!$GuestPassword) { throw 'Missing GuestPassword or VM_PASSWORD' }

$outputDir = [IO.Path]::GetDirectoryName($OutputOvaPath)
[IO.Directory]::CreateDirectory($outputDir) | Out-Null
if (!$SourceOvaPath -or !(Test-Path -LiteralPath $SourceOvaPath -PathType Leaf)) {
    $SourceOvaPath = Join-Path $outputDir 'noble-server-cloudimg-amd64.ova'
}
$SourceOvaPath = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($SourceOvaPath)
if ($SourceOvaPath -eq $OutputOvaPath) { throw 'Source and output paths must differ' }
if (!(Test-Path -LiteralPath $SourceOvaPath -PathType Leaf)) {
    $part = "$SourceOvaPath.part"
    try {
        if (Get-Command curl.exe -CommandType Application -ErrorAction SilentlyContinue) {
            curl.exe -fsSL --retry 3 --retry-delay 3 -o $part $SourceOvaUrl
            if ($LASTEXITCODE -ne 0) { throw "OVA download failed (curl exit $LASTEXITCODE)" }
        } else {
            Invoke-WebRequest -UseBasicParsing -Uri $SourceOvaUrl -OutFile $part
        }

        if (!$SkipOvaChecksum) {
            $uri = [uri]$SourceOvaUrl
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
        [IO.File]::Move($part, $SourceOvaPath)
    } catch {
        Remove-Item -LiteralPath $part -Force -ErrorAction SilentlyContinue
        throw
    }
}

function Test-BuildVmRunning {
    $running = & $vmrun list
    if ($LASTEXITCODE) { throw 'Cannot check build VM state' }
    return $running -contains $vmx
}

function Stop-BuildVm {
    if (!(Test-BuildVmRunning)) { return }
    $soft = Start-Process -FilePath $vmrun -ArgumentList ('stop "{0}" soft' -f $vmx) -WindowStyle Hidden -PassThru
    $timer = [Diagnostics.Stopwatch]::StartNew()
    while ($timer.Elapsed.TotalSeconds -lt 30) {
        if (!(Test-BuildVmRunning)) { return }
        Start-Sleep -Seconds 1
    }
    if (!$soft.HasExited) { $soft.Kill() }
    & $vmrun stop $vmx hard
    if ($LASTEXITCODE -or (Test-BuildVmRunning)) { throw 'Failed to stop build VM' }
}

if (!$BuildDir) { $BuildDir = Join-Path $outputDir '_golden-build' }
$BuildDir = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($BuildDir)
# 사용자가 지정한 기존 디렉터리의 다른 파일은 삭제하지 않는다.
if (Test-Path -LiteralPath $BuildDir) {
    $item = Get-Item -LiteralPath $BuildDir -Force
    if (!$item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
        (Get-ChildItem -LiteralPath $BuildDir -Force | Select-Object -First 1)) {
        throw "BuildDir must be empty: $BuildDir"
    }
}
$part = "$OutputOvaPath.part"
$vmx = $null
[IO.Directory]::CreateDirectory($BuildDir) | Out-Null
try {
    & $ovf --name=enshora-base --overwrite $SourceOvaPath $BuildDir
    if ($LASTEXITCODE) { throw 'OVA import failed' }
    $files = @(Get-ChildItem -LiteralPath $BuildDir -Recurse -File -Filter '*.vmx')
    if ($files.Count -ne 1) { throw 'Expected exactly one imported VMX' }
    $vmx = $files[0].FullName
    $utf8 = [Text.UTF8Encoding]::new($false)
    if (!$SwitchToBridged) {
        $data = [IO.File]::ReadAllText($vmx) -replace '(?m)^[ \t]*ethernet0\.connectionType[ \t]*=.*\n?', ''
        [IO.File]::WriteAllText($vmx, $data + "`r`n" + 'ethernet0.connectionType = "nat"' + "`r`n", $utf8)
    }

    & $bootstrap -VmxPath $vmx -Role none -SkipNodeExporter -Cpu $Cpu -RamMB $RamMB `
        -Ip $BuildIp -Gateway $Gateway -PrefixLength $PrefixLength -DnsServers $DnsServers `
        -VmHostname enshora-base -GuestUser $GuestUser -GuestPassword $GuestPassword -SwitchToBridged:$SwitchToBridged

    # 복제 시 cloud-init이 네트워크와 계정 암호를 다시 적용하도록 초기화한다.
    $generalize = @'
sudo -n bash -se <<'CLEAN'
rm -f /etc/netplan/50-cloud-init.yaml /etc/cloud/cloud.cfg.d/99-disable-network-config.cfg
rm -f /etc/ssh/ssh_host_* /etc/ssh/sshd_config.d/00-root-login.conf /var/lib/dbus/machine-id
rm -rf /var/lib/cloud/instances/* /var/log/cloud-init*.log /tmp/vm-bootstrap
truncate -s 0 /etc/machine-id
cloud-init clean --logs --seed
usermod -p '!' "$SUDO_USER"
rm -f /etc/shadow-
apt-get clean && rm -rf /var/lib/apt/lists/* && sync
CLEAN
'@
    $encoded = [Convert]::ToBase64String($utf8.GetBytes($generalize.Replace("`r", "")))
    & $vmrun -gu $GuestUser -gp $GuestPassword runScriptInGuest $vmx /bin/bash "echo $encoded | base64 -d | bash"
    if ($LASTEXITCODE) { throw 'Guest generalization failed' }
    Stop-BuildVm

    $data = [IO.File]::ReadAllText($vmx) -replace '(?m)^[ \t]*guestinfo\..*\n?', ''
    [IO.File]::WriteAllText($vmx, $data, $utf8)
    Get-ChildItem -LiteralPath $BuildDir -Recurse -Force |
        Where-Object { $_.Name -match '\.(vmx\.bak|lck)$' } |
        Remove-Item -Force -Recurse

    # 임시 확장자 .part에서도 OVA 형식을 명시한다.
    & $ovf --targetType=OVA --compress=9 --overwrite $vmx $part
    if ($LASTEXITCODE -or !(Get-Item -LiteralPath $part).Length) { throw 'OVA export failed' }
    if ($Force -and [IO.File]::Exists($OutputOvaPath)) {
        [IO.File]::Replace($part, $OutputOvaPath, [NullString]::Value)
    } else {
        [IO.File]::Move($part, $OutputOvaPath)
    }
} finally {
    if ($vmx) { Stop-BuildVm }
    Remove-Item -LiteralPath $BuildDir -Recurse -Force
    Remove-Item -LiteralPath $part -Force -ErrorAction SilentlyContinue
}
Write-Host ("OVA: {0} ({1:N1} MB)" -f $OutputOvaPath, ((Get-Item -LiteralPath $OutputOvaPath).Length / 1MB))
