$ErrorActionPreference = "Continue"
$diag = "D:\projects\StyrkeAnalyse-FDM-reconciliation-evidence\2026-12-01_193150_b550adf\R4\candidate-a0727b0\diagnostics-2026-12-02"
$summary = Join-Path $diag "repeat-full-summary.txt"
Set-Content $summary -Encoding utf8 "Full-suite repeated EOL diagnostics"
$cases = @(
    @{ Name = "CRLF"; Repo = "D:\projects\StyrkeAnalyse-FDM-worktrees\verify-reconciliation-crlf-a0727b0"; Count = 10 },
    @{ Name = "LF"; Repo = "D:\projects\StyrkeAnalyse-FDM-worktrees\verify-reconciliation-lf-a0727b0"; Count = 10 }
)
foreach ($case in $cases) {
    Set-Location $case.Repo
    Remove-Item Env:FDM_ISOTROPIC_FEM_IMAGE -ErrorAction SilentlyContinue
    for ($i = 1; $i -le $case.Count; $i++) {
        $stem = "{0}-full-{1:D2}" -f $case.Name.ToLower(), $i
        $log = Join-Path $diag ($stem + ".log")
        $exitPath = Join-Path $diag ($stem + "-exit.txt")
        $sw = [System.Diagnostics.Stopwatch]::StartNew()
        uv run --frozen pytest -q --durations=10 *> $log
        $code = $LASTEXITCODE
        $sw.Stop()
        Set-Content $exitPath -Encoding ascii $code
        $summaryLine = (Get-Content $log | Where-Object { $_ -match ' passed| failed| passed,' } | Select-Object -Last 1)
        $failedTests = (Select-String -Path $log -Pattern '^FAILED ' | ForEach-Object { $_.Line }) -join '; '
        $entry = "{0} {1}/{2}: exit={3}, wall={4:N2}s, result={5}, failures={6}" -f $case.Name, $i, $case.Count, $code, $sw.Elapsed.TotalSeconds, $summaryLine, $failedTests
        Add-Content $summary $entry -Encoding utf8
        Write-Output $entry
    }
}
Write-Output "REPEATED FULL SUITES FINISHED"
Get-Content $summary
