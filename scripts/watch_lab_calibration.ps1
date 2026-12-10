param(
    [Parameter(Mandatory)][int]$WorkerId,
    [Parameter(Mandatory)][string]$Journal,
    [Parameter(Mandatory)][string]$Log
)

$worker = Get-CimInstance Win32_Process -Filter "ProcessId=$WorkerId"
if (-not $worker -or $worker.CommandLine -notmatch 'run_lab_cost_trials\.py' -or
    -not $worker.CommandLine.Contains($Journal)) {
    throw 'The worker does not match the requested lab journal.'
}

$process = Get-Process -Id $WorkerId
$processStart = $process.StartTime
while ($null -ne $process -and $process.StartTime -eq $processStart) {
    $state = $null
    if (Test-Path -LiteralPath $Journal) {
        $state = Get-Content -LiteralPath $Journal -Raw | ConvertFrom-Json
    }
    $complete = @($state.trials | Where-Object { $_.restoration_verified -and $_.phases.Count -eq 3 }).Count
    [ordered]@{
        timestamp = [DateTimeOffset]::Now.ToString('o')
        pid = $WorkerId
        cpu_seconds = $process.CPU
        working_set_bytes = $process.WorkingSet64
        peak_working_set_bytes = $process.PeakWorkingSet64
        journal_bytes = if ($state) { (Get-Item -LiteralPath $Journal).Length } else { 0 }
        completed_trials = $complete
        restoration_pending = if ($state) { $state.restoration_pending } else { $null }
    } | ConvertTo-Json -Compress | Add-Content -LiteralPath $Log -Encoding utf8
    Start-Sleep -Seconds 10
    $process = Get-Process -Id $WorkerId -ErrorAction SilentlyContinue
}
