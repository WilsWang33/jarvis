# Dota Chess JARVIS - PowerShell 启动脚本
# 确保终端使用 UTF-8 编码，中文正常显示
#
# 实盘（截图+OCR）：  .\run.ps1              或  .\run.ps1 main.py
# 仅测 UI 假数据：   .\run.ps1 main.py --demo   （状态栏会写「演示模式」，不要用这个打真局）

[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONUTF8 = "1"

$script = if ($args.Count -gt 0) { $args[0] } else { "main.py" }
$rest   = if ($args.Count -gt 1) { $args[1..($args.Count-1)] } else { @() }

Write-Host ">> 启动: $script $rest" -ForegroundColor Cyan
.venv\Scripts\python.exe -X utf8 $script @rest
