param(
    [string[]]$Modes = @("native", "semi_native", "sandboxed")
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$EnvFile = Join-Path $Root ".env.llm"
$KeyFile = Join-Path $Root "repro\vm_key"

if (-not (Test-Path $EnvFile)) {
    Write-Error "未找到 $EnvFile，请先配置 API Key。"
}

# Parse .env.llm locally without echoing the key
$vars = @{}
foreach ($line in Get-Content -Encoding UTF8 $EnvFile) {
    $t = $line.Trim()
    if (-not $t -or $t.StartsWith("#")) { continue }
    $parts = $t.Split("=", 2)
    if ($parts.Length -eq 2) {
        $vars[$parts[0].Trim()] = $parts[1].Trim()
    }
}

$apiKey  = $vars["LLM_API_KEY"]
$baseUrl = $vars["LLM_BASE_URL"]
$model   = $vars["LLM_MODEL"]

if (-not $apiKey -or $apiKey -match "YOUR_API_KEY") {
    Write-Host "请先用记事本打开 $EnvFile 并填入你的 LLM_API_KEY！" -ForegroundColor Red
    exit 1
}

Write-Host "正在使用模型 [$model] ($baseUrl) 连接 Ubuntu 虚拟机运行原版 Docker + LLM Demo..." -ForegroundColor Cyan
$modeArgs = ($Modes -join " ")
$envPayload = "export LLM_API_KEY='$apiKey' LLM_BASE_URL='$baseUrl' LLM_MODEL='$model'"
$remoteCmd = "$envPayload && /mnt/work/agentbound_work/.venv/bin/python /mnt/work/agentbound_work/run_llm_demo.py $modeArgs"

& ssh.exe -i $KeyFile -o StrictHostKeyChecking=no ubuntu@192.168.13.128 $remoteCmd
