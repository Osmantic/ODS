$ErrorActionPreference = 'Stop'

# ods.ps1 update must not try to pull images that are built on this machine.
# docker-compose.base.yml has services with build: and a local image tag
# (remote-provider-egress, remote-provider-ssh-tunnel). A plain
# `docker compose pull` asks the registry for those tags, gets "pull access
# denied" and exits 1, so the update stopped before recreating anything (#8562).
# Runs the real Invoke-Update against a temporary install directory, with
# Compose stubbed to behave that way.

$root = Split-Path -Parent $PSScriptRoot

function Get-FunctionText {
    param([string]$Path, [string[]]$Names)

    $tokens = $null
    $errors = $null
    $ast = [System.Management.Automation.Language.Parser]::ParseFile($Path, [ref]$tokens, [ref]$errors)
    if ($errors.Count -ne 0) { throw "PowerShell parse failed for ${Path}: $($errors[0].Message)" }
    foreach ($name in $Names) {
        $definition = $ast.Find({
            param($node)
            $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -eq $name
        }, $true)
        if (-not $definition) { throw "Function $name not found in $Path" }
        $definition.Extent.Text
    }
}

foreach ($text in (Get-FunctionText -Path (Join-Path $root 'installers/windows/ods.ps1') -Names @('Invoke-Update'))) {
    . ([scriptblock]::Create($text))
}

# Anything that would reach Docker fails the test instead.
function docker { throw 'docker must not run in this test' }
function Test-Install { }
function Ensure-LlamaCpuBudget { }
function Get-ComposeFlags { return @('-f', 'docker-compose.base.yml') }
function Test-ODSNetworkAccessEnabled { param($ComposeFlags) return $false }
function Set-ODSProxyAuthRequired { }
function Invoke-Status { $script:StatusShown = $true }
function Start-Sleep { param($Seconds) }
function Write-AI { param($Message) }
function Write-AISuccess { param($Message) }
function Write-AIWarn { param($Message) }
function Write-AIError { param($Message) Write-Host "ods.ps1 error: $Message" }
function Write-ODSComposeDiagnostics { param($InstallDir, $ComposeFlags, $Phase) }

# Behaves like Docker Compose v5.6.1 on a stack that has a service with
# build: and a local image tag: a pull without --ignore-buildable exits 1.
function Invoke-ODSDockerCompose {
    param($InstallDir, $ComposeFlags, $ComposeArgs)
    $script:Calls += , @($ComposeArgs)
    if ($ComposeArgs[0] -eq 'pull' -and $ComposeArgs -notcontains '--ignore-buildable') {
        return 1
    }
    return 0
}

function Assert-True {
    param($Value, [string]$Message)
    if (-not $Value) { throw $Message }
}

$sandbox = Join-Path ([System.IO.Path]::GetTempPath()) ("ods-update-buildable-" + [guid]::NewGuid())
try {
    New-Item -ItemType Directory -Path $sandbox | Out-Null
    $InstallDir = $sandbox
    $script:Calls = @()
    $script:StatusShown = $false

    Invoke-Update

    $pulls = @($script:Calls | Where-Object { $_[0] -eq 'pull' })
    Assert-True ($pulls.Count -eq 1) "update pulled $($pulls.Count) times; expected once"
    Assert-True ($pulls[0] -contains '--ignore-buildable') "update pulled with '$($pulls[0] -join ' ')'; locally built images must be skipped"
    $ups = @($script:Calls | Where-Object { $_[0] -eq 'up' })
    Assert-True ($ups.Count -eq 1) 'update never recreated the containers after the pull'
    Assert-True ((@($ups[0]) -join ' ') -eq 'up -d --force-recreate') "update recreated with '$(@($ups[0]) -join ' ')'"
    Assert-True ([array]::IndexOf($script:Calls, $pulls[0]) -lt [array]::IndexOf($script:Calls, $ups[0])) 'update recreated before pulling'
    Assert-True $script:StatusShown 'update did not finish with a status report'

    Write-Host '[PASS] Windows update skips locally built images when pulling, then recreates the stack'
} finally {
    Remove-Item -LiteralPath $sandbox -Recurse -Force -ErrorAction SilentlyContinue
}
