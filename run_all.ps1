$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Py = Join-Path $Root ".venv\Scripts\python.exe"
$Pytest = Join-Path $Root ".venv\Scripts\pytest.exe"

Write-Host "=== [1/5] Policy Engine & LocalAgentBox Verification (pytest) ===" -ForegroundColor Cyan
& $Pytest -v (Join-Path $Root "repro\test_policy_engine.py")

Write-Host "`n=== [2/5] RQ1: Completeness & Dataset Analysis ===" -ForegroundColor Cyan
& $Py (Join-Path $Root "repro\rq1_completeness_analysis.py")

Write-Host "`n=== [3/5] RQ2: Live Security Evaluation (11 Scenarios) ===" -ForegroundColor Cyan
& $Py (Join-Path $Root "repro\rq2_security_experiments.py")

Write-Host "`n=== [4/5] RQ3: Efficiency Benchmarks (Startup + 1000x4 Runtime Ops) ===" -ForegroundColor Cyan
& $Py (Join-Path $Root "repro\rq3_efficiency_benchmarks.py")

Write-Host "`n=== [5/5] Generating Comparison Charts ===" -ForegroundColor Cyan
& $Py (Join-Path $Root "repro\generate_charts.py")

Write-Host "`nAll AgentBound reproduction experiments completed! See REPRODUCTION_REPORT.md and results\" -ForegroundColor Green
