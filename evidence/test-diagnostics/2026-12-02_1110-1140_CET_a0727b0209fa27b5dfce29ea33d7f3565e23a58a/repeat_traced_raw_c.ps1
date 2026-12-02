$ErrorActionPreference = "Continue"
$diag = "D:\projects\StyrkeAnalyse-FDM-reconciliation-evidence\2026-12-01_193150_b550adf\R4\candidate-a0727b0\diagnostics-2026-12-02"
$crlf = "D:\projects\StyrkeAnalyse-FDM-worktrees\verify-reconciliation-crlf-a0727b0"
$lf = "D:\projects\StyrkeAnalyse-FDM-worktrees\verify-reconciliation-lf-a0727b0"
$tempRoot = Join-Path $env:TEMP "pytest-of-marcu\r4-traced-preserved"
New-Item -ItemType Directory -Force -Path $tempRoot | Out-Null
$summary = Join-Path $diag "traced-raw-c-temp-summary.txt"
Set-Content $summary -Encoding utf8 "Raw full-suite runs with observational worker/job-store tracing, C: temp"
for ($i = 1; $i -le 20; $i++) {
    if ($i % 2 -eq 1) { $name = "CRLF"; $repo = $crlf } else { $name = "LF"; $repo = $lf }
    $stem = "{0}-traced-raw-{1:D2}" -f $name.ToLower(), [int][Math]::Ceiling($i / 2)
    $log = Join-Path $diag ($stem + ".log")
    $exitPath = Join-Path $diag ($stem + "-exit.txt")
    $baseTemp = Join-Path $tempRoot $stem
    if (Test-Path $baseTemp) { Remove-Item -LiteralPath $baseTemp -Recurse -Force }
    New-Item -ItemType Directory -Force -Path $baseTemp | Out-Null
    Set-Location $repo
    Remove-Item Env:FDM_ISOTROPIC_FEM_IMAGE -ErrorAction SilentlyContinue
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    uv run --frozen python (Join-Path $diag "trace_raw_jobs.py") -q --durations=10 --basetemp $baseTemp *> $log
    $code = $LASTEXITCODE
    $sw.Stop()
    Set-Content $exitPath -Encoding ascii $code
    $result = (Get-Content $log | Where-Object { $_ -match ' passed| failed| passed,' } | Select-Object -Last 1)
    $failedTests = (Select-String -Path $log -Pattern '^FAILED ' | ForEach-Object { $_.Line }) -join '; '
    $markers = (Select-String -Path $log -Pattern '\[TRACE\] (JobStore\.(get|put) error|JobStore\.put slow|_update_job error|_update_job slow|worker .*escaped|runner HTTP 5)' | ForEach-Object { $_.Line }) -join '; '
    $jobStates = foreach ($jobFile in (Get-ChildItem -LiteralPath $baseTemp -Recurse -File -Filter *.json | Where-Object { $_.Directory.Name -eq "jobs" })) {
        try { $job = Get-Content -LiteralPath $jobFile.FullName -Raw | ConvertFrom-Json; if ($job.status -in @("queued", "running")) { "PENDING:$($job.status):$($job.id):$($jobFile.FullName)" } }
        catch { "UNREADABLE:$($jobFile.FullName)" }
    }
    $states = ($jobStates -join ", ")
    $entry = "{0} traced raw {1}/10: exit={2}, wall={3:N2}s, result={4}, failures={5}, pending={6}, trace={7}" -f $name, [int][Math]::Ceiling($i / 2), $code, $sw.Elapsed.TotalSeconds, $result, $failedTests, $states, $markers
    Add-Content $summary $entry -Encoding utf8
    Write-Output $entry
}
Write-Output "TRACED RAW C TEMP RUNS FINISHED"
Get-Content $summary
