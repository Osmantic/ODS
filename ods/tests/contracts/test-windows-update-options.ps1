param([string]$SourcePath)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

if (-not $SourcePath) {
    $SourcePath = Join-Path (Split-Path (Split-Path $PSScriptRoot -Parent) -Parent) 'installers/windows/ods.ps1'
}

$tokens = $null
$parseErrors = $null
$ast = [Management.Automation.Language.Parser]::ParseFile($SourcePath, [ref]$tokens, [ref]$parseErrors)
if ($parseErrors.Count) { throw $parseErrors[0] }

$paramBlock = $ast.ParamBlock
if (-not $paramBlock) { throw 'ods.ps1 no longer declares a param block' }

$switch = $ast.EndBlock.Statements | Where-Object {
    $_ -is [Management.Automation.Language.SwitchStatementAst] -and
    $_.Condition.Extent.Text -match '\$Command'
} | Select-Object -Last 1
if (-not $switch) { throw 'ods.ps1 no longer dispatches on $Command' }

$fixture = Join-Path ([IO.Path]::GetTempPath()) ('ods-update-options-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $fixture | Out-Null
try {
    # Run the real param block and dispatch in a child process. Only
    # Invoke-Update is stubbed, so an accepted option cannot pull or recreate.
    $harness = Join-Path $fixture 'ods-update-options.ps1'
    $stubs = @'
function Write-AIError { param($Message) Write-Host "ERROR: $Message" }
function Write-AI { param($Message) Write-Host $Message }
function Write-AIWarn { param($Message) }
function Show-Help { }
function Invoke-Update { Write-Host 'UPDATE-RAN' }
'@
    $content = "[CmdletBinding()]`n" + $paramBlock.Extent.Text + "`n" + $stubs + "`n" + $switch.Extent.Text
    [IO.File]::WriteAllText($harness, $content, (New-Object System.Text.UTF8Encoding($false)))

    $hostExe = (Get-Process -Id $PID).Path
    function Invoke-Harness([string[]]$CliArguments) {
        $output = & $hostExe -NoProfile -NonInteractive -File $harness @CliArguments 2>&1 | Out-String
        return [pscustomobject]@{ ExitCode = $LASTEXITCODE; Output = $output }
    }

    # Plain update keeps working.
    $plain = Invoke-Harness @('update')
    if ($plain.ExitCode -ne 0 -or $plain.Output -notmatch 'UPDATE-RAN') {
        throw "ods.ps1 update no longer runs without options (exit $($plain.ExitCode)): $($plain.Output)"
    }

    # Native Windows has no update preview. Every extra word is an option the
    # command does not have, and must be refused before any Docker call.
    foreach ($option in @('--dry-run', '-n', '--dryrun', 'preview')) {
        $result = Invoke-Harness @('update', $option)
        if ($result.ExitCode -ne 2) {
            throw "ods.ps1 update $option exited $($result.ExitCode), expected 2: $($result.Output)"
        }
        if ($result.Output -match 'UPDATE-RAN') {
            throw "ods.ps1 update $option ran a real update"
        }
        if ($result.Output -notmatch [regex]::Escape("Unknown option for update: $option")) {
            throw "ods.ps1 update $option did not name the rejected option: $($result.Output)"
        }
        if ($result.Output -notmatch 'ods update --dry-run') {
            throw "ods.ps1 update $option did not point to the WSL preview: $($result.Output)"
        }
    }
    Write-Host 'PASS Windows update refuses options before pulling and keeps the plain update'
} finally {
    Remove-Item -LiteralPath $fixture -Recurse -Force
}
