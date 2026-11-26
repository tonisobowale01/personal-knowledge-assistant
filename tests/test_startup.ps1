$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$tokens = $null
$parseErrors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile((Join-Path $root 'Start-Ash.ps1'), [ref]$tokens, [ref]$parseErrors)
if ($parseErrors.Count) { throw 'Startup script has syntax errors.' }
foreach ($name in @('Test-AshService', 'Start-LocalService')) {
    $function = $ast.Find({ param($node) $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -eq $name }, $true)
    if (-not $function) { throw "Missing startup function: $name" }
    . ([scriptblock]::Create($function.Extent.Text))
}
$html = Get-Content -LiteralPath (Join-Path $root 'frontend/index.html') -Raw -Encoding UTF8
if (-not (Test-AshService 'frontend' @{Content=$html})) { throw 'Current Ash frontend is not recognized.' }
if (Test-AshService 'frontend' @{Content='<title>Unrelated service</title>'}) { throw 'Unrelated frontend was accepted.' }
if (-not (Test-AshService 'backend' @{Content='{"courses":[]}'})) { throw 'Backend contract was not recognized.' }
if (Test-AshService 'backend' @{Content='{"other":[]}'} ) { throw 'Unrelated backend was accepted.' }
function Invoke-WebRequest { param($Uri, [switch]$UseBasicParsing, $TimeoutSec) return @{Content=$html;StatusCode=200} }
function Start-Process { throw 'A healthy service must not be restarted.' }
function Get-NetTCPConnection { throw 'A healthy service should return before checking busy ports.' }
Start-LocalService 'frontend' 'http://test/' 3000 @()
$html = '<title>Unrelated service</title>'
function Get-NetTCPConnection { return @{OwningProcess=123} }
$rejected = $false
try { Start-LocalService 'frontend' 'http://test/' 3000 @() }
catch { if ($_.Exception.Message -like '*busy*') { $rejected=$true } else { throw } }
if (-not $rejected) { throw 'An unrelated service on the frontend port was not rejected.' }
Write-Host 'Startup checks passed: current frontend, backend contract, healthy reuse, unrelated-port protection. No services started or stopped.'
