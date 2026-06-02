param(
    [string]$WebotsExe = "D:\Program File\Webots\msys64\mingw64\bin\webots.exe",
    [string]$WorldFile = "worlds\hw4_robot_test_scene.wbt",
    [string]$RuntimeLog = "test_data\runtime_log.csv",
    [string]$OutputCsv = "test_data\resource_usage_run.csv",
    [int]$Port = 1249,
    [int]$SampleIntervalSeconds = 1,
    [int]$TimeoutSeconds = 100
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Get-TrackedProcesses {
    param(
        [datetime]$StartTime
    )

    foreach ($process in Get-Process -ErrorAction SilentlyContinue) {
        try {
            $processStartTime = $process.StartTime
            $path = $process.Path
        } catch {
            continue
        }

        if ($processStartTime -lt $StartTime.AddSeconds(-2)) {
            continue
        }

        $isWebots = $path -like "D:\Program File\Webots\*"
        $isControllerPython = ($process.ProcessName -eq "python") -and ($path -like "*Python*")
        if ($isWebots -or $isControllerPython) {
            [PSCustomObject]@{
                Process = $process
                Path = $path
            }
        }
    }
}

function Stop-TrackedWebots {
    param(
        [datetime]$StartTime
    )

    foreach ($item in Get-TrackedProcesses -StartTime $StartTime) {
        if ($item.Path -like "D:\Program File\Webots\*") {
            Stop-Process -Id $item.Process.Id -ErrorAction SilentlyContinue
        }
    }
}

if (-not (Test-Path $WebotsExe)) {
    throw "Webots executable not found: $WebotsExe"
}

if (-not (Test-Path $WorldFile)) {
    throw "World file not found: $WorldFile"
}

$outputDir = Split-Path -Parent $OutputCsv
if ($outputDir) {
    New-Item -ItemType Directory -Force -Path $outputDir | Out-Null
}

$logicalCpuCount = [Environment]::ProcessorCount
$startTime = Get-Date
$webotsProcess = Start-Process -FilePath $WebotsExe -ArgumentList @(
    "--mode=fast",
    "--batch",
    "--no-rendering",
    "--minimize",
    "--stdout",
    "--stderr",
    "--port=$Port",
    $WorldFile
) -PassThru -WindowStyle Hidden

$samples = @()
$previousProcessStats = @{}
$goalReached = $false
$deadline = $startTime.AddSeconds($TimeoutSeconds)

try {
    while ((Get-Date) -lt $deadline) {
        Start-Sleep -Seconds $SampleIntervalSeconds
        $sampleTime = Get-Date

        foreach ($item in Get-TrackedProcesses -StartTime $startTime) {
            $process = $item.Process
            $key = "$($process.ProcessName)-$($process.Id)"
            $cpuPercent = 0.0

            if ($previousProcessStats.ContainsKey($key)) {
                $deltaCpu = $process.CPU - $previousProcessStats[$key].CPU
                $deltaTime = ($sampleTime - $previousProcessStats[$key].Time).TotalSeconds
                if ($deltaTime -gt 0) {
                    $cpuPercent = [math]::Round(($deltaCpu / $deltaTime / $logicalCpuCount) * 100, 2)
                }
            }

            $previousProcessStats[$key] = [PSCustomObject]@{
                CPU = $process.CPU
                Time = $sampleTime
            }

            $samples += [PSCustomObject]@{
                elapsed_s = [math]::Round(($sampleTime - $startTime).TotalSeconds, 2)
                process = $process.ProcessName
                pid = $process.Id
                cpu_percent = $cpuPercent
                working_set_mb = [math]::Round($process.WorkingSet64 / 1MB, 2)
                path = $item.Path
            }
        }

        if (Test-Path $RuntimeLog) {
            $runtimeLogItem = Get-Item $RuntimeLog
            if ($runtimeLogItem.LastWriteTime -gt $startTime) {
                $tail = Get-Content $RuntimeLog -Tail 20
                if ($tail -match "goal_reached") {
                    $goalReached = $true
                    break
                }
            }
        }
    }
} finally {
    if (-not $webotsProcess.HasExited) {
        Stop-Process -Id $webotsProcess.Id -ErrorAction SilentlyContinue
    }
    Stop-TrackedWebots -StartTime $startTime
    Start-Sleep -Milliseconds 800
}

$samples | Export-Csv -NoTypeInformation -Encoding UTF8 $OutputCsv

$groupedByProcess = $samples | Group-Object process | ForEach-Object {
    [PSCustomObject]@{
        process = $_.Name
        samples = $_.Count
        avg_cpu_percent = [math]::Round((($_.Group | Measure-Object cpu_percent -Average).Average), 2)
        max_cpu_percent = [math]::Round((($_.Group | Measure-Object cpu_percent -Maximum).Maximum), 2)
        avg_mem_mb = [math]::Round((($_.Group | Measure-Object working_set_mb -Average).Average), 2)
        max_mem_mb = [math]::Round((($_.Group | Measure-Object working_set_mb -Maximum).Maximum), 2)
    }
}

$groupedByTime = $samples | Group-Object elapsed_s | ForEach-Object {
    [PSCustomObject]@{
        elapsed_s = [double]$_.Name
        total_cpu_percent = [math]::Round((($_.Group | Measure-Object cpu_percent -Sum).Sum), 2)
        total_mem_mb = [math]::Round((($_.Group | Measure-Object working_set_mb -Sum).Sum), 2)
    }
}

$goalRow = $null
if (Test-Path $RuntimeLog) {
    $goalRow = Import-Csv $RuntimeLog | Where-Object { $_.state -eq "goal_reached" } | Select-Object -First 1
}

[PSCustomObject]@{
    goalSeen = $goalReached
    goal_time_s = $goalRow.time_s
    goal_step = $goalRow.step
    samples = $samples.Count
    avg_total_cpu_percent = [math]::Round((($groupedByTime | Measure-Object total_cpu_percent -Average).Average), 2)
    max_total_cpu_percent = [math]::Round((($groupedByTime | Measure-Object total_cpu_percent -Maximum).Maximum), 2)
    avg_total_mem_mb = [math]::Round((($groupedByTime | Measure-Object total_mem_mb -Average).Average), 2)
    max_total_mem_mb = [math]::Round((($groupedByTime | Measure-Object total_mem_mb -Maximum).Maximum), 2)
    csv = $OutputCsv
} | Format-List

$groupedByProcess | Sort-Object process | Format-Table -AutoSize
