$ErrorActionPreference = "Continue"
$diag = "D:\projects\StyrkeAnalyse-FDM-reconciliation-evidence\2026-12-01_193150_b550adf\R4\candidate-a0727b0\diagnostics-2026-12-02"
$repo = "D:\projects\StyrkeAnalyse-FDM-worktrees\verify-reconciliation-crlf-a0727b0"
$summary = Join-Path $diag "instrumented-crlf-summary.txt"
Set-Content $summary -Encoding utf8 "Instrumented CRLF full-suite diagnostics"
Set-Location $repo
Remove-Item Env:FDM_ISOTROPIC_FEM_IMAGE -ErrorAction SilentlyContinue
for ($i = 1; $i -le 20; $i++) {
    $stem = "crlf-instrumented-{0:D2}" -f $i
    $log = Join-Path $diag ($stem + ".log")
    $exitPath = Join-Path $diag ($stem + "-exit.txt")
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    uv run --frozen python (Join-Path $diag "diagnose_async_waits_verbose.py") -q --durations=5 *> $log
    $code = $LASTEXITCODE
    $sw.Stop()
    Set-Content $exitPath -Encoding ascii $code
    $result = (Get-Content $log | Where-Object { $_ -match ' passed| failed| passed,' } | Select-Object -Last 1)
    $markers = (Select-String -Path $log -Pattern '\[DIAG\] wait exceeded|\[DIAG\] HTTP 5|\[DIAG\] JobStore\.(get|put) (ERROR|SLOW)' | ForEach-Object { $_.Line }) -join '; '
    $entry = "CRLF instrumented {0}/20: exit={1}, wall={2:N2}s, result={3}, diagnostics={4}" -f $i, $code, $sw.Elapsed.TotalSeconds, $result, $markers
    Add-Content $summary $entry -Encoding utf8
    Write-Output $entry
}
Write-Output "INSTRUMENTED CRLF RUNS FINISHED"
Get-Content $summary
