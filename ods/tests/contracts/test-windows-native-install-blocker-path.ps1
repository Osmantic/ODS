# Contract: the Portal setup blocker for an existing native Windows install
# names the directory it matched, so the user knows what to stop (#8494).
$ErrorActionPreference = 'Stop'
$source = Join-Path $PSScriptRoot '../../installers/windows/lib/wsl-portal-setup.ps1'
$tokens = $null; $errors = $null
$ast = [Management.Automation.Language.Parser]::ParseFile($source, [ref]$tokens, [ref]$errors)
if ($errors.Count -gt 0) { throw "wsl-portal-setup.ps1 does not parse: $($errors[0].Message)" }
foreach ($name in @('Test-ODSNativeWindowsInstall', 'ConvertTo-ODSPortalLiteral', 'Get-ODSNativeInstallBlockerMessage')) {
    $definition = $ast.Find({ param($n) $n -is [Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -eq $name }, $true)
    if (-not $definition) { throw "wsl-portal-setup.ps1 no longer defines $name" }
    . ([scriptblock]::Create($definition.Extent.Text))
}

function Check([bool]$Condition, [string]$Message) {
    if (-not $Condition) { throw $Message }
    Write-Host "PASS $Message"
}

function New-NativeInstall([string]$Root) {
    New-Item -ItemType Directory -Path $Root -Force | Out-Null
    Set-Content -LiteralPath (Join-Path $Root '.env') -Value 'WEBUI_SECRET=x'
    Set-Content -LiteralPath (Join-Path $Root 'ods.ps1') -Value '# fixture'
}

$fixture = Join-Path ([IO.Path]::GetTempPath()) ('ods-native-blocker-' + [guid]::NewGuid().ToString('N'))
$saved = @{ USERPROFILE = $env:USERPROFILE; ODS_HOME = $env:ODS_HOME }
try {
    $env:USERPROFILE = Join-Path $fixture 'profile'
    New-Item -ItemType Directory -Path $env:USERPROFILE -Force | Out-Null
    Remove-Item Env:ODS_HOME -ErrorAction SilentlyContinue
    Check ($null -eq (Test-ODSNativeWindowsInstall)) 'no native install returns $null'

    $profileInstall = Join-Path $env:USERPROFILE 'ods'
    New-NativeInstall $profileInstall
    Check ((Test-ODSNativeWindowsInstall) -eq $profileInstall) 'a %USERPROFILE%\ods install returns its path'

    $customInstall = Join-Path $fixture 'custom ods'
    New-NativeInstall $customInstall
    $env:ODS_HOME = $customInstall
    Check ((Test-ODSNativeWindowsInstall) -eq $customInstall) 'an ODS_HOME install is reported first, with its path'
} finally {
    foreach ($name in $saved.Keys) {
        if ($null -ne $saved[$name]) { Set-Item "Env:$name" $saved[$name] } else { Remove-Item "Env:$name" -ErrorAction SilentlyContinue }
    }
    Remove-Item -LiteralPath $fixture -Recurse -Force -ErrorAction SilentlyContinue
}

$text = [IO.File]::ReadAllText($source)
Check ($text -match [regex]::Escape('throw (Get-ODSNativeInstallBlockerMessage $nativeRoot)')) 'setup throws the shared blocker message'

foreach ($root in @('C:\Users\Ana\ods', 'C:\Program Files\custom ods', "C:\Users\O'Neil\ods")) {
    $message = Get-ODSNativeInstallBlockerMessage $root
    Check ($message.Contains("installation was found at $root ")) "the blocker message names $root"
    if ($message -notmatch 'Stop it \((& .+? stop)\) and migrate') { throw "the blocker message for $root has no stop command" }
    $command = $Matches[1]
    $parseTokens = $null; $parseErrors = $null
    $commandAst = [Management.Automation.Language.Parser]::ParseInput($command, [ref]$parseTokens, [ref]$parseErrors)
    Check ($parseErrors.Count -eq 0) "the stop command for $root parses: $command"
    $call = $commandAst.Find({ param($n) $n -is [Management.Automation.Language.CommandAst] }, $true)
    Check ($call.CommandElements[0].Value -eq (Join-Path $root 'ods.ps1')) "the stop command for $root targets its ods.ps1"
}
exit 0
