$ErrorActionPreference = "Stop"

$repositoryRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$demoRoot = Join-Path $env:TEMP ("rulecraft-demo-" + [guid]::NewGuid().ToString("N"))
$utf8WithoutBom = New-Object System.Text.UTF8Encoding $false
New-Item -ItemType Directory -Path $demoRoot | Out-Null

function Invoke-RuleCraftDemoCommand {
    param([Parameter(Mandatory = $true)][string[]]$Arguments)

    Write-Host "`n> rulecraft $($Arguments -join ' ')" -ForegroundColor Cyan
    & uv run --project $repositoryRoot rulecraft @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "RuleCraft demo command failed with exit code $LASTEXITCODE"
    }
}

Write-Host "Demo project: $demoRoot"
Invoke-RuleCraftDemoCommand -Arguments @("init", "--root", $demoRoot, "--yes")

$rulesDirectory = Join-Path $demoRoot ".ai\rules"
$rulePath = Join-Path $rulesDirectory "python.md"
$initialRule = @'
---
id: python
title: Python conventions
always_apply: false
globs:
  - "src/**/*.py"
---

Use type annotations and keep functions focused.
'@
[System.IO.File]::WriteAllText($rulePath, $initialRule, $utf8WithoutBom)

Invoke-RuleCraftDemoCommand -Arguments @("lint", "--root", $demoRoot)
Invoke-RuleCraftDemoCommand -Arguments @("status", "--root", $demoRoot, "--json")
Invoke-RuleCraftDemoCommand -Arguments @("sync", "--root", $demoRoot, "--mode", "copy")

$updatedRule = @'
---
id: python
title: Python conventions
always_apply: false
globs:
  - "src/**/*.py"
---

Use type annotations, focused functions, and explicit error handling.
'@
[System.IO.File]::WriteAllText($rulePath, $updatedRule, $utf8WithoutBom)

Invoke-RuleCraftDemoCommand -Arguments @("diff", "--root", $demoRoot, "--target", "claude")
Invoke-RuleCraftDemoCommand -Arguments @("sync", "--root", $demoRoot, "--mode", "copy")
Invoke-RuleCraftDemoCommand -Arguments @("status", "--root", $demoRoot)

Write-Host "Demo finished. The project is available at $demoRoot" -ForegroundColor Green
