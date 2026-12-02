$ErrorActionPreference = "Continue"
$diag = "D:\projects\StyrkeAnalyse-FDM-reconciliation-evidence\2026-12-01_193150_b550adf\R4\candidate-a0727b0\diagnostics-2026-12-02"
$crlf = "D:\projects\StyrkeAnalyse-FDM-worktrees\verify-reconciliation-crlf-a0727b0"
$lf = "D:\projects\StyrkeAnalyse-FDM-worktrees\verify-reconciliation-lf-a0727b0"
$repo = $crlf
$log = Join-Path $diag "full-crlf-diagnostic.log"
Set-Location $repo
Remove-Item Env:FDM_ISOTROPIC_FEM_IMAGE -ErrorAction SilentlyContinue
$sw = [System.Diagnostics.Stopwatch]::StartNew()
uv run --frozen python (Join-Path $diag "diagnose_async_waits.py") -s -q *> $log
$code = $LASTEXITCODE
$sw.Stop()
Set-Content (Join-Path $diag "full-crlf-diagnostic-exit.txt") -Encoding ascii $code
Write-Output ("CRLF diagnostic full suite exit={0} duration={1:N2}s" -f $code, $sw.Elapsed.TotalSeconds)
Get-Content $log -Tail 80
