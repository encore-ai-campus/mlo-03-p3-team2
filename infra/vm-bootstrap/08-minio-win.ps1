<#
.SYNOPSIS
    Windows 호스트 PC용 네이티브 MinIO(minio.exe) 설치 및 작업 스케줄러 자동 실행 등록 스크립트.
    Git Bash 없이 순수 PowerShell만으로 동작합니다.

.EXAMPLE
    # 2노드 분산 클러스터 (161, 162 노트북 각각 관리자 PowerShell에서 실행)
    powershell -ExecutionPolicy Bypass -File .\infra\vm-bootstrap\08-minio-win.ps1 `
        -RootUser "admin" `
        -RootPassword "<MinIO_관리자_비밀번호>" `
        -DataDirs @("C:\enshora\minio\data-01", "C:\enshora\minio\data-02") `
        -Volumes "http://192.168.0.16{1...2}:9000/C:/enshora/minio/data-0{1...2}"
#>

[CmdletBinding()]
param(
    [string]$RootUser = $env:MINIO_ROOT_USER,

    [string]$RootPassword = $env:MINIO_ROOT_PASSWORD,

    [string]$InstallDir = $(if ($env:MINIO_INSTALL_DIR) { $env:MINIO_INSTALL_DIR } else { "C:\enshora\minio" }),

    [string[]]$DataDirs = @(),

    [string]$Volumes = $env:MINIO_VOLUMES,

    [string]$Opts = $(if ($env:MINIO_OPTS) { $env:MINIO_OPTS } else { "--address :9000 --console-address :9001" }),

    [string]$TaskName = $(if ($env:MINIO_TASK_NAME) { $env:MINIO_TASK_NAME } else { "Enshora-MinIO" }),

    [string]$Version = $(if ($env:MINIO_VERSION) { $env:MINIO_VERSION } else { "latest" }),

    [switch]$Reinstall,

    [switch]$SkipFirewall,

    [switch]$SkipDefenderExclusion,

    [switch]$NoStart
)

$ErrorActionPreference = "Stop"

if ($DataDirs.Count -eq 0) {
    if ($env:MINIO_DATA_DIRS) {
        $DataDirs = $env:MINIO_DATA_DIRS -split "," | ForEach-Object { $_.Trim() } | Where-Object { $_ }
    } elseif ($env:MINIO_DATA_DIR) {
        $DataDirs = @($env:MINIO_DATA_DIR)
    } else {
        $DataDirs = @(Join-Path $InstallDir "data-01")
    }
}

if ([string]::IsNullOrWhiteSpace($Volumes)) {
    $Volumes = $DataDirs[0]
}

$minioExe = Join-Path $InstallDir "minio.exe"
$startCmd = Join-Path $InstallDir "start-minio.cmd"
$logDir   = Join-Path $InstallDir "logs"
$logFile  = Join-Path $logDir "minio.log"
$toolsDir = Join-Path $InstallDir "tools"

if (-not (Test-Path -LiteralPath $startCmd) -and ([string]::IsNullOrEmpty($RootUser) -or [string]::IsNullOrEmpty($RootPassword))) {
    throw "RootUser와 RootPassword를 지정해 주세요. (예: -RootUser admin -RootPassword <비밀번호>)"
}

$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator
)

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  [역할: minio-win] Windows 네이티브 MinIO 설치 (PowerShell)" -ForegroundColor Cyan
Write-Host "  INSTALL=$InstallDir | DATA=$($DataDirs -join ', ')" -ForegroundColor Cyan
Write-Host "  VOLUMES=$Volumes" -ForegroundColor Cyan
Write-Host "  관리자 권한=$isAdmin" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan

# 1. Go 확인(미설치 시 공식 포터블 Go 자동 다운로드) 및 minio.exe 빌드/설치
Write-Host "[1/5] Go 및 minio.exe($Version) 설치 확인..." -ForegroundColor Cyan
New-Item -ItemType Directory -Force -Path $InstallDir, $logDir | Out-Null

# 관리자 권한이면 설치/데이터 폴더($InstallDir)를 Defender 실시간 검사 예외에 등록해 빌드 및 I/O 속도 개선
if ($isAdmin -and -not $SkipDefenderExclusion) {
    try {
        Add-MpPreference -ExclusionPath $InstallDir -ErrorAction Stop
        Write-Host "  - Windows Defender 실시간 검사 예외 등록 완료: $InstallDir"
    } catch {
        Write-Warning "Windows Defender 예외 등록을 건너뜁니다: $($_.Exception.Message)"
    }
}

if (-not (Test-Path -LiteralPath $minioExe) -or $Reinstall) {
    $goExe = $null
    $goCmd = Get-Command go -ErrorAction SilentlyContinue
    if ($goCmd) {
        $goExe = $goCmd.Source
    } elseif (Test-Path "C:\Program Files\Go\bin\go.exe") {
        $goExe = "C:\Program Files\Go\bin\go.exe"
    } elseif (Test-Path (Join-Path $toolsDir "go\bin\go.exe")) {
        $goExe = Join-Path $toolsDir "go\bin\go.exe"
    } else {
        Write-Host "  - Go가 없어 공식 포터블 Go(.zip)를 다운로드합니다..."
        New-Item -ItemType Directory -Force -Path $toolsDir | Out-Null
        $verText = (Invoke-WebRequest -Uri "https://go.dev/VERSION?m=text" -UseBasicParsing).Content
        $goVer = ($verText -split "`r?`n")[0].Trim()
        $goZip = Join-Path $toolsDir "$goVer.windows-amd64.zip"
        $goUrl = "https://go.dev/dl/$goVer.windows-amd64.zip"

        $prevProgress = $ProgressPreference
        $ProgressPreference = "SilentlyContinue"
        try {
            Invoke-WebRequest -Uri $goUrl -OutFile $goZip -UseBasicParsing
            $goRoot = Join-Path $toolsDir "go"
            if (Test-Path -LiteralPath $goRoot) {
                Remove-Item -LiteralPath $goRoot -Recurse -Force
            }
            Expand-Archive -LiteralPath $goZip -DestinationPath $toolsDir -Force
        } finally {
            $ProgressPreference = $prevProgress
            Remove-Item -LiteralPath $goZip -Force -ErrorAction SilentlyContinue
        }
        $goExe = Join-Path $toolsDir "go\bin\go.exe"
    }

    if (-not (Test-Path -LiteralPath $goExe)) {
        throw "Go 실행 파일을 찾을 수 없습니다: $goExe"
    }

    $goBinDir = Split-Path -Parent $goExe
    $env:PATH = "$goBinDir;$env:PATH"
    $env:GOPATH = Join-Path $toolsDir "gopath"
    $env:GOCACHE = Join-Path $toolsDir "gocache"
    New-Item -ItemType Directory -Force -Path $env:GOPATH, $env:GOCACHE | Out-Null

    Write-Host "  - go install github.com/minio/minio@$Version 빌드 중..."
    & $goExe install -v "github.com/minio/minio@$Version"
    if ($LASTEXITCODE -ne 0) {
        throw "go install 실패 (exit code: $LASTEXITCODE)"
    }

    $goPath = (& $goExe env GOPATH).Trim()
    $builtBin = Join-Path $goPath "bin\minio.exe"
    if (-not (Test-Path -LiteralPath $builtBin)) {
        throw "빌드된 minio.exe를 찾을 수 없습니다: $builtBin"
    }
    Copy-Item -LiteralPath $builtBin -Destination $minioExe -Force
} else {
    Write-Host "  - 기존 $minioExe 확인 완료 (재빌드 생략)"
}

# 2. 데이터 디렉터리 생성
Write-Host "[2/5] 데이터 디렉터리 확인..." -ForegroundColor Cyan
foreach ($dir in $DataDirs) {
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
    Write-Host "  - 준비 완료: $dir"
}

# 3. 실행 배치 스크립트 생성
Write-Host "[3/5] 실행 스크립트 생성 ($startCmd)..." -ForegroundColor Cyan
if (-not [string]::IsNullOrEmpty($RootUser) -and -not [string]::IsNullOrEmpty($RootPassword)) {
    $cmdContent = @(
        "@echo off"
        "setlocal"
        "set `"MINIO_ROOT_USER=$RootUser`""
        "set `"MINIO_ROOT_PASSWORD=$RootPassword`""
        "set `"MINIO_VOLUMES=$Volumes`""
        "set `"MINIO_OPTS=$Opts`""
        "`"$minioExe`" server %MINIO_OPTS% %MINIO_VOLUMES% >> `"$logFile`" 2>&1"
    ) -join "`r`n"
    [System.IO.File]::WriteAllText($startCmd, $cmdContent + "`r`n", [System.Text.UTF8Encoding]::new($false))

    if ($isAdmin) {
        & icacls.exe $startCmd /inheritance:r /grant:r "SYSTEM:(F)" "Administrators:(F)" | Out-Null
    }
} else {
    Write-Host "  - RootUser / RootPassword 미지정 — 기존 $startCmd 를 유지합니다."
}

# 4. Windows 방화벽 인바운드 규칙 등록 (TCP 9000 / 9001)
Write-Host "[4/5] Windows 방화벽 포트(9000, 9001) 설정..." -ForegroundColor Cyan
if (-not $SkipFirewall) {
    if ($isAdmin) {
        foreach ($port in @(9000, 9001)) {
            $ruleName = "Enshora-MinIO-$port"
            & netsh.exe advfirewall firewall delete rule name="$ruleName" | Out-Null
            & netsh.exe advfirewall firewall add rule name="$ruleName" dir=in action=allow protocol=TCP localport="$port" | Out-Null
            if ($LASTEXITCODE -ne 0) {
                throw "방화벽 규칙 추가 실패 (포트 $port)"
            }
        }
        Write-Host "  - 인바운드 허용 완료: TCP 9000 (API), TCP 9001 (Console)"
    } else {
        Write-Warning "관리자 권한이 없어 방화벽 등록을 건너뜁니다. 관리자 PowerShell에서 TCP 9000, 9001을 허용해 주세요."
    }
} else {
    Write-Host "  - -SkipFirewall 지정 — 방화벽 설정을 건너뜁니다."
}

# 5. 작업 스케줄러 등록(부팅 시 SYSTEM 자동 실행) 및 시작
Write-Host "[5/5] 작업 스케줄러($TaskName) 등록 및 실행..." -ForegroundColor Cyan
if ($isAdmin) {
    $action = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c `"$startCmd`""
    $trigger = New-ScheduledTaskTrigger -AtStartup
    $principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
    $settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) `
        -DontStopIfGoingOnBatteries -AllowStartIfOnBatteries `
        -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) `
        -MultipleInstances IgnoreNew -StartWhenAvailable
    Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger `
        -Principal $principal -Settings $settings -Force | Out-Null

    $registered = (Get-ScheduledTask -TaskName $TaskName).Settings
    if ($registered.ExecutionTimeLimit -ne "PT0S" -or $registered.StopIfGoingOnBatteries -or $registered.DisallowStartIfOnBatteries) {
        throw "작업($TaskName) 설정 검증 실패: 실행 시간 제한이 없고 배터리 사용 중에도 시작 및 실행이 가능해야 합니다."
    }
    Write-Host "  - 작업 스케줄러 등록 완료 (부팅 시 SYSTEM 계정으로 자동 실행)"

    if (-not $NoStart) {
        function Get-MinIOProcess {
            Get-Process -Name "minio" -ErrorAction SilentlyContinue |
                Where-Object { $_.Path -eq $minioExe }
        }

        # 정상 종료를 10초간 기다린 뒤 동일 경로의 프로세스만 강제 종료합니다.
        Stop-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
        $network = [System.Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties()
        $timer = [System.Diagnostics.Stopwatch]::StartNew()
        $forced = $false
        while ($true) {
            $processes = Get-MinIOProcess
            $busyPorts = $network.GetActiveTcpListeners().Port | Where-Object { $_ -in 9000, 9001 }
            if (-not $processes -and -not $busyPorts) { break }
            if ($timer.Elapsed.TotalSeconds -ge 15) {
                throw "MinIO 재시작 중단: 15초 내에 프로세스 종료 또는 TCP 포트(9000, 9001) 해제가 완료되지 않았습니다."
            }
            if ($processes -and -not $forced -and $timer.Elapsed.TotalSeconds -ge 10) {
                Write-Warning "정상 종료 대기 시간 초과 — 동일 경로의 MinIO 프로세스를 강제 종료합니다."
                $processes | Stop-Process -Force -ErrorAction SilentlyContinue
                $forced = $true
            }
            Start-Sleep -Milliseconds 250
        }

        Start-ScheduledTask -TaskName $TaskName
        $timer.Restart()
        while ((Get-ScheduledTask -TaskName $TaskName).State -ne "Running" -or -not (Get-MinIOProcess)) {
            if ($timer.Elapsed.TotalSeconds -ge 10) {
                throw "MinIO 시작 확인 실패: 10초 내에 작업($TaskName)과 프로세스($minioExe)의 실행을 확인하지 못했습니다. 로그: $logFile"
            }
            Start-Sleep -Milliseconds 250
        }
        Write-Host "  - MinIO 작업($TaskName) 및 프로세스 실행 확인 완료"
    }
} else {
    Write-Warning "관리자 권한이 없어 작업 스케줄러 등록을 건너뜁니다. 관리자 PowerShell로 다시 실행하거나 수동 실행하세요: cmd.exe /c `"$startCmd`""
}

Write-Host ""
Write-Host "Windows MinIO 설치 완료!" -ForegroundColor Green
Write-Host "  - 바이너리  : $minioExe"
Write-Host "  - 실행파일  : $startCmd"
Write-Host "  - 로그파일  : $logFile"
Write-Host "  - 볼륨      : $Volumes"
Write-Host "  - 포트      : API :9000 / Console :9001"
