$ErrorActionPreference = 'Continue'
$expected = 'db4be8f6a03bb6f90cc53d72dedbe3ea46925129'
$trees = @(
    @{ Name = 'CRLF'; Path = 'D:\projects\StyrkeAnalyse-FDM-worktrees\verify-r4fix-crlf-447b530'; ExpectedEol = 'w/crlf' },
    @{ Name = 'LF'; Path = 'D:\projects\StyrkeAnalyse-FDM-r4fix-lf-447b530'; ExpectedEol = 'w/lf' }
)
$base = 'D:\projects\StyrkeAnalyse-FDM-reconciliation-evidence\R4-fix-staging-2026-12-02'
$image = 'styrkeanalyse-fdm:reconciliation-a0727b0-isotropic-fem'
$summary = Join-Path $base 'raw-full-suite-matrix-db4be8f.txt'
$started = Get-Date
$failures = 0
foreach ($name in @('PYTEST_ADDOPTS', 'PYTEST_PLUGINS', 'PYTHONPATH', 'PYTEST_DISABLE_PLUGIN_AUTOLOAD')) {
    Remove-Item "Env:$name" -ErrorAction SilentlyContinue
}
$env:FDM_ISOTROPIC_FEM_IMAGE = $image
Set-Content -LiteralPath $summary -Value ("Commit: $expected`nStart: $($started.ToString('yyyy-MM-dd HH:mm:ss zzz'))`nCommand: uv run --frozen pytest -q`nM4 image: $image`n")
foreach ($tree in $trees) {
    $actual = (git -C $tree.Path rev-parse HEAD).Trim()
    if ($actual -ne $expected) {
        Add-Content -LiteralPath $summary -Value ("BLOCKED: $($tree.Name) HEAD $actual, expected $expected")
        $failures++
        continue
    }
    $dirty = git -C $tree.Path status --porcelain=v1
    if ($dirty) {
        Add-Content -LiteralPath $summary -Value ("BLOCKED: $($tree.Name) worktree is dirty")
        $failures++
        continue
    }
    $eol = git -C $tree.Path ls-files --eol src/fdm_strength/run_jobs.py tests/test_run_system.py | Out-String
    if ($eol -notmatch [regex]::Escape($tree.ExpectedEol)) {
        Add-Content -LiteralPath $summary -Value ("BLOCKED: $($tree.Name) EOL check failed: $eol")
        $failures++
        continue
    }
    $runDir = Join-Path $base $tree.Name.ToLower()
    New-Item -ItemType Directory -Force -Path $runDir | Out-Null
    Push-Location $tree.Path
    for ($i = 1; $i -le 10; $i++) {
        $log = Join-Path $runDir ('full-{0:D2}.log' -f $i)
        $watch = [System.Diagnostics.Stopwatch]::StartNew()
        uv run --frozen pytest -q *> $log
        $code = $LASTEXITCODE
        $watch.Stop()
        Set-Content -LiteralPath ($log -replace '\.log$', '.exit') -Value $code -NoNewline
        $match = Select-String -LiteralPath $log -Pattern '\d+ passed.*' | Select-Object -Last 1
        $result = if ($match) { $match.Line.Trim() } else { 'no pytest summary line' }
        $line = '{0} {1:D2}/10 exit={2} elapsed={3:N1}s result={4}' -f $tree.Name, $i, $code, $watch.Elapsed.TotalSeconds, $result
        Add-Content -LiteralPath $summary -Value $line
        Write-Output $line
        if ($code -ne 0) { $failures++ }
    }
    Pop-Location
}
Remove-Item Env:FDM_ISOTROPIC_FEM_IMAGE -ErrorAction SilentlyContinue
Add-Content -LiteralPath $summary -Value ("End: $((Get-Date).ToString('yyyy-MM-dd HH:mm:ss zzz'))`nFailure count: $failures")
Get-Content -LiteralPath $summary
if ($failures -ne 0) { exit 1 }
exit 0