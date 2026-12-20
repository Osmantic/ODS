# Pure-function contracts for the Windows Portal prerequisites.
# No WSL, Docker, registry, downloads or prompts are touched.
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '../../installers/windows/lib/wsl-portal-prereqs.ps1')
$script:checks = 0
function Check([bool]$Condition, [string]$Message) {
    if (-not $Condition) { throw $Message }
    $script:checks++
    Write-Host "PASS $Message"
}

foreach ($name in @('maria', 'joao-silva', 'dev_1', 'a')) { Check (Test-ODSPortalLinuxUsername $name) "accepts Linux username $name" }
foreach ($name in @('', 'Maria', '1abc', 'root', 'ods', 'docker', 'with space', 'joão', ('a' * 33), 'x;rm')) { Check (-not (Test-ODSPortalLinuxUsername $name)) "rejects Linux username '$name'" }

Check ((Get-ODSPortalDistroLauncherName 'Ubuntu-24.04') -eq 'ubuntu2404.exe') 'maps Ubuntu-24.04 to its launcher'
Check ((Get-ODSPortalDistroLauncherName 'Ubuntu') -eq 'ubuntu.exe') 'maps Ubuntu to its launcher'
Check ($null -eq (Get-ODSPortalDistroLauncherName 'Debian')) 'no launcher guess for other distros'

foreach ($case in @(
    @('Ubuntu-24.04', 'Ubuntu-24.04'),
    @('Ubuntu Dev', '"Ubuntu Dev"'),
    @('', '""'),
    @('a"b', '"a\"b"'),
    @('C:\with space\', '"C:\with space\\"'))) {
    Check ((ConvertTo-ODSPortalProcessArgument $case[0]) -ceq $case[1]) 'process arguments preserve spaces, quotes and trailing backslashes'
}

$capturedConfig = & {
    function Invoke-ODSPortalWslInput([string]$Distro, [string[]]$Command, [string]$Text) {
        [pscustomobject]@{ Distro = $Distro; Command = $Command; Text = $Text }
    }
    Set-ODSPortalWslConf 'Ubuntu Dev' @('user', 'default', 'maria', 'boot', 'systemd', 'true')
}
Check ($capturedConfig.Distro -ceq 'Ubuntu Dev' -and ($capturedConfig.Command -join '|') -ceq '/bin/sh|-s|--|/etc/wsl.conf|user|default|maria|boot|systemd|true') 'first-account configuration uses the fixed shell writer before Python exists'
Check ($capturedConfig.Text -match '^#!/bin/sh' -and $capturedConfig.Text -notmatch 'python3') 'shell writer is loaded from the installer bundle'
foreach ($settings in @(@('boot', 'systemd'), @('user', 'default', "maria`nroot"), @('boot', 'command', 'anything'))) {
    $rejected = $false
    try { Set-ODSPortalWslConf 'Ubuntu Dev' $settings } catch { $rejected = $true }
    Check $rejected 'configuration rejects unsupported or malformed settings before calling WSL'
}

# The resume script must re-run the same entry point with the same options,
# and hostile-looking values must stay literal strings.
$options = [ordered]@{ Distro='Ubuntu-24.04'; Voice=[switch]$true; NoLangfuse=$true; DryRun=$true; InstallDir="/home/o'brien/ods `$(x)"; Tier=''; Rag=$false }
$script = New-ODSPortalResumeScript "C:\Users\Ana Maria\AppData\Local\Temp\ods-install-1\ODS-main\install.ps1" $options
$errors = $null
$tokens = $null
$ast = [System.Management.Automation.Language.Parser]::ParseInput($script, [ref]$tokens, [ref]$errors)
Check ($errors.Count -eq 0) 'resume script parses'
$call = $ast.FindAll({ param($n) $n -is [System.Management.Automation.Language.CommandAst] -and $n.InvocationOperator -eq 'Ampersand' }, $true) | Select-Object -Last 1
Check ($call.CommandElements[0].Value -eq "C:\Users\Ana Maria\AppData\Local\Temp\ods-install-1\ODS-main\install.ps1") 'resume invokes the original entry script'
$text = $call.Extent.Text
Check ($text -match '-Distro ''Ubuntu-24.04''' -and $text -match '-Voice' -and $text -match '-NoLangfuse') 'resume keeps switches and values'
Check ($text -notmatch 'DryRun' -and $text -notmatch '-Rag' -and $text -notmatch '-Tier') 'resume drops dry-run, false switches and empty values'
$installDir = $call.CommandElements | Where-Object { $_ -is [System.Management.Automation.Language.StringConstantExpressionAst] -and $_.Value -like '/home/*' }
Check ($installDir.Value -eq "/home/o'brien/ods `$(x)" -and $installDir.StringConstantType -eq 'SingleQuoted') 'resume values are single-quoted literals'

# Capacity gate: disk first, then virtualization only when WSL is not ready.
function Get-ODSPortalFreeSystemGB { return $script:free }
function Test-ODSPortalVirtualization { $script:virtChecked = $true; return $script:virt }
# Setup loads this from wsl-portal-spark.ps1; these cases are an x64 PC.
function Test-ODSSparkWindowsArm64 { return $false }
foreach ($case in @(
    @{ free=39; virt=$true; ready=$false; ok=$false; name='39 GB free is refused before installing WSL' },
    @{ free=20; virt=$true; ready=$true; ok=$true; name='low space only warns when WSL is already installed (rerun)' },
    @{ free=40; virt=$true; ready=$true; ok=$true; name='40 GB free passes' },
    @{ free=80; virt=$false; ready=$false; ok=$false; name='disabled virtualization is refused before WSL setup' },
    @{ free=80; virt=$false; ready=$true; ok=$true; name='working WSL does not depend on the firmware flag' })) {
    $script:free = $case.free; $script:virt = $case.virt; $script:virtChecked = $false
    $passed = $true
    try { Assert-ODSPortalHostCapacity $case.ready } catch { $passed = $false }
    Check ($passed -eq $case.ok) $case.name
}
# The virtualization stop names the firmware setting the PC actually has. An
# Arm PC has no Intel VT-x or AMD SVM setting.
$x64Virtualization = 'Hardware virtualization is turned off, and WSL2 cannot run without it. Restart into your BIOS/UEFI settings, enable Intel VT-x (Intel Virtualization Technology) or AMD SVM, save, start Windows and rerun this command. Your PC maker''s support site names the exact menu.'
foreach ($arm64 in @($false, $true)) {
    $script:free = 80; $script:virt = $false
    $script:arm64Asked = $false
    $failure = & {
        function Test-ODSSparkWindowsArm64 { $script:arm64Asked = $true; return $arm64 }
        try { Assert-ODSPortalHostCapacity $false; '' } catch { $_.Exception.Message }
    }
    if ($arm64) {
        Check ($failure -match 'firmware \(UEFI\) settings' -and $failure -match 'Turn on virtualization' -and
            $failure -notmatch 'Intel|AMD|VT-x|SVM' -and $script:arm64Asked) 'on Windows on Arm the virtualization stop names the UEFI firmware setting, not Intel or AMD'
    } else {
        Check ($failure -ceq $x64Virtualization) 'on x64 the virtualization stop is unchanged'
    }
}
$script:virt = $true; $script:arm64Asked = $false
& {
    function Test-ODSSparkWindowsArm64 { $script:arm64Asked = $true; return $true }
    Assert-ODSPortalHostCapacity $false
}
Check (-not $script:arm64Asked) 'the architecture is read only when setup stops for virtualization'

# The Windows drive under the distribution's virtual disk comes from its WSL
# registration (BasePath); anything without a drive letter stays unknown.
function Get-ODSPortalWslRegistrations { return $script:registrations }
foreach ($case in @(
    @{ base='C:\Users\Ana Maria\AppData\Local\Packages\CanonicalGroupLimited.Ubuntu24.04LTS_79rhkp1fndgsc\LocalState'; drive='C:'; name='a Store install reports its profile drive' },
    @{ base='\\?\d:\WSL\Ubuntu-24.04'; drive='D:'; name='a moved distribution with a \\?\ path reports its own drive' },
    @{ base='\\server\share\wsl'; drive=''; name='a network path names no drive' },
    @{ base='\\?\UNC\server\share\wsl'; drive=''; name='a long network path names no drive' },
    @{ base=''; drive=''; name='a registration without BasePath names no drive' })) {
    # A subkey that is not a distribution (no DistributionName) is skipped.
    $script:registrations = @(
        [pscustomobject]@{ Version=2 },
        [pscustomobject]@{ DistributionName='docker-desktop'; BasePath='E:\Docker\wsl' },
        [pscustomobject]@{ DistributionName='Ubuntu-24.04'; BasePath=$case.base })
    Check ((Get-ODSPortalDistroDrive 'ubuntu-24.04') -ceq $case.drive) $case.name
}
$script:registrations = @([pscustomobject]@{ DistributionName='Ubuntu'; BasePath='C:\wsl' })
Check ((Get-ODSPortalDistroDrive 'Ubuntu-24.04') -ceq '') 'an unregistered distribution names no drive'
$script:registrations = @()
Check ((Get-ODSPortalDistroDrive 'Ubuntu-24.04') -ceq '') 'no WSL registrations name no drive'
$script:registrations = @(
    [pscustomobject]@{ DistributionName='Ubuntu-24.04'; BasePath='C:\wsl' },
    [pscustomobject]@{ DistributionName='Ubuntu-24.04'; BasePath='D:\wsl' })
Check ((Get-ODSPortalDistroDrive 'Ubuntu-24.04') -ceq '') 'an ambiguous registration names no drive'

# Docker inside the distro: a bounded wait that stops at the first answer
# or at the deadline, never beyond it.
$script:answers = [Collections.Generic.Queue[int]]::new()
$realWslProbe = ${function:Invoke-ODSPortalWslProbe}
function Invoke-ODSPortalWslProbe([string[]]$Arguments) { return [pscustomobject]@{ Code = $script:answers.Dequeue(); Output = ''; Error = '' } }
function Start-Sleep([int]$Seconds) { $script:slept += $Seconds }
$script:slept = 0; $script:answers.Enqueue(1); $script:answers.Enqueue(1); $script:answers.Enqueue(0)
Check ((Wait-ODSPortalDistroDocker 'Ubuntu-24.04' 600) -and $script:slept -eq 10) 'waits until docker answers inside the distro'
$script:answers.Clear(); $script:slept = 0; $script:answers.Enqueue(1)
Check (-not (Wait-ODSPortalDistroDocker 'Ubuntu-24.04' 0) -and $script:slept -eq 0) 'a zero-second wait checks once and gives up'
Remove-Item Function:\Start-Sleep
${function:Invoke-ODSPortalWslProbe} = $realWslProbe

# Direct --exec does not load a login shell's sbin PATH. Exercise the real
# account helper with transports that cannot resolve either bare admin command.
$accountPassword = 'fixture password: "quoted"'
foreach ($mode in @('create', 'existing', 'create-fails', 'password-fails')) {
    $accountResult = & {
        param($Mode, $Password)
        $calls = [Collections.Generic.List[object]]::new()
        function Invoke-ODSPortalWsl([string[]]$Arguments) {
            $program = if ($Arguments[0] -eq '--terminate') { '--terminate' } else { $Arguments[5] }
            $calls.Add([pscustomobject]@{ Program = $program; Arguments = $Arguments; Text = $null })
            $code = 0
            if ($program -eq 'id') { $code = [int]($Mode -ne 'existing') }
            elseif ($program -eq 'useradd') { $code = 127 }
            elseif ($program -eq '/usr/sbin/useradd') { $code = [int]($Mode -eq 'create-fails') }
            elseif ($program -ne '--terminate') { throw "Unexpected mock command: $program" }
            return [pscustomobject]@{ Code = $code; Output = ''; Error = 'fixture command failed' }
        }
        function Invoke-ODSPortalWslInput([string]$Distro, [string[]]$Command, [string]$Text) {
            $calls.Add([pscustomobject]@{ Program = $Command[0]; Distro = $Distro; Arguments = $Command; Text = $Text })
            $code = 0
            if ($Command[0] -eq 'chpasswd') { $code = 127 }
            elseif ($Command[0] -eq '/usr/sbin/chpasswd') { $code = [int]($Mode -eq 'password-fails') }
            elseif ($Command[0] -ne '/bin/sh') { throw "Unexpected mock stdin command: $($Command[0])" }
            return [pscustomobject]@{ Code = $code; Output = '' }
        }
        $failure = ''
        try { New-ODSPortalLinuxAccount 'Ubuntu Dev' ([pscustomobject]@{ Name = 'maria'; Password = $Password }) }
        catch { $failure = $_.Exception.Message }
        [pscustomobject]@{ Calls = $calls.ToArray(); Failure = $failure }
    } $mode $accountPassword

    $expected = switch ($mode) {
        'create' { 'id|/usr/sbin/useradd|/usr/sbin/chpasswd|/bin/sh|--terminate' }
        'existing' { 'id|/usr/sbin/chpasswd|/bin/sh|--terminate' }
        'create-fails' { 'id|/usr/sbin/useradd' }
        'password-fails' { 'id|/usr/sbin/useradd|/usr/sbin/chpasswd' }
    }
    Check (($accountResult.Calls.Program -join '|') -ceq $expected) "$mode uses fixed admin paths and stops before later steps on failure"
    Check (($accountResult.Calls[0].Arguments -join '|') -ceq '--distribution|Ubuntu Dev|--user|root|--exec|id|-u|maria') "$mode checks the exact account as root in the selected distro"
    if ($mode -ne 'existing') {
        Check (($accountResult.Calls[1].Arguments -join '|') -ceq '--distribution|Ubuntu Dev|--user|root|--exec|/usr/sbin/useradd|--create-home|--shell|/bin/bash|--groups|sudo|--|maria') "$mode preserves separate useradd arguments without a UID override"
    }
    if ($mode -ne 'create-fails') {
        $passwordCall = $accountResult.Calls | Where-Object { $_.Program -eq '/usr/sbin/chpasswd' }
        Check ($passwordCall.Distro -ceq 'Ubuntu Dev' -and ($passwordCall.Arguments -join '|') -ceq '/usr/sbin/chpasswd' -and $passwordCall.Text -ceq ('maria:' + $accountPassword)) "$mode sends the password only through the fixed stdin command"
    }
    Check (-not (($accountResult.Calls | ForEach-Object { $_.Arguments -join '|' }) -join ' ').Contains($accountPassword)) "$mode never puts the password in command arguments"
    if ($mode -in @('create', 'existing')) {
        Check ($accountResult.Failure -ceq '' -and ($accountResult.Calls[-1].Arguments -join '|') -ceq '--terminate|Ubuntu Dev') "$mode restarts only the selected distro after configuration succeeds"
    } else {
        Check ($accountResult.Failure -match $(if ($mode -eq 'create-fails') { 'Could not create the Ubuntu user maria' } else { 'Could not set the Ubuntu password for maria' })) "$mode reports the failing account step"
    }
}

# A failed restart after writing the default user must stop setup: otherwise
# Ubuntu keeps opening as root and the user is sent to the wrong fix.
$failedRestart = & {
    function Invoke-ODSPortalWsl([string[]]$Arguments) { return [pscustomobject]@{ Code = $(if ($Arguments -contains '--terminate') { 1 } else { 0 }); Output = ''; Error = 'terminate failed' } }
    function Invoke-ODSPortalWslInput([string]$Distro, [string[]]$Command, [string]$Text) { return [pscustomobject]@{ Code = 0; Output = '' } }
    try { New-ODSPortalLinuxAccount 'Ubuntu-24.04' ([pscustomobject]@{ Name = 'maria'; Password = 'x' }); '' } catch { $_.Exception.Message }
}
Check ($failedRestart -match 'Could not restart Ubuntu-24.04' -and $failedRestart -match 'terminate failed') 'a failed distro restart after setting the default user stops setup'

# Password bytes reach the distro exactly: UTF-8, LF only, no console code page.
# Runnable only where a fake wsl.exe script can execute.
if ($IsLinux) {
    $fake = Join-Path ([IO.Path]::GetTempPath()) ('ods-fake-wsl-' + [guid]::NewGuid().ToString('N'))
    $null = New-Item -ItemType Directory -Path $fake
    try {
        Set-Content -LiteralPath (Join-Path $fake 'wsl.exe') -Value "#!/bin/sh`nprintf '%s\n' `"`$*`" > `"`$(dirname `"`$0`")/args`"`ncat > `"`$(dirname `"`$0`")/stdin`"`nexit 0" -NoNewline
        chmod +x (Join-Path $fake 'wsl.exe')
        $previousPath = $env:PATH
        $env:PATH = $fake + [IO.Path]::PathSeparator + $env:PATH
        try { $result = Invoke-ODSPortalWslInput 'Ubuntu-24.04' @('/usr/sbin/chpasswd') 'maria:Senha çã:1 "x"' } finally { $env:PATH = $previousPath }
        $bytes = [IO.File]::ReadAllBytes((Join-Path $fake 'stdin'))
        Check ($result.Code -eq 0) 'stdin helper reports the command exit code'
        Check ([Text.Encoding]::UTF8.GetString($bytes) -ceq "maria:Senha çã:1 `"x`"`n") 'password is sent as UTF-8 with a single LF'
        Check (-not ($bytes -contains 13)) 'password stdin contains no carriage return'
        Check ((Get-Content -LiteralPath (Join-Path $fake 'args') -Raw).Trim() -eq '--distribution Ubuntu-24.04 --user root --exec /usr/sbin/chpasswd') 'password never appears in arguments'

        # Turning on systemd for an existing Ubuntu keeps its other wsl.conf settings.
        $env:PATH = $fake + [IO.Path]::PathSeparator + $env:PATH
        try { $null = Set-ODSPortalWslConf 'Ubuntu-24.04' @('boot', 'systemd', 'true') } finally { $env:PATH = $previousPath }
        Check ((Get-Content -LiteralPath (Join-Path $fake 'args') -Raw).Trim() -eq '--distribution Ubuntu-24.04 --user root --exec /bin/sh -s -- /etc/wsl.conf boot systemd true') 'wsl.conf writer runs as root without Python'
        $conf = Join-Path $fake 'wsl.conf'
        Set-Content -LiteralPath $conf -Value "[user]`ndefault=maria`n`n[network]`nhostname=pc`n" -NoNewline
        $writer = Get-Content -LiteralPath (Join-Path $fake 'stdin') -Raw
        $writer | /bin/sh -s -- $conf boot systemd true
        Check ($LASTEXITCODE -eq 0) 'wsl.conf writer succeeds on an existing file'
        $written = Get-Content -LiteralPath $conf -Raw
        Check ($written -match '(?m)^default=maria$' -and $written -match '(?m)^hostname=pc$' -and $written -match '(?ms)^\[boot\]\s+systemd = true') 'wsl.conf writer adds systemd and keeps existing settings'
    } finally { Remove-Item -LiteralPath $fake -Recurse -Force }
}

# Discovery uses real files in isolated installation layouts. Registry reads
# are fixtures; no Docker executable, winget, daemon or WSL is invoked.
& {
    $fixture = Join-Path ([IO.Path]::GetTempPath()) ('ods-desktop-discovery-' + [guid]::NewGuid().ToString('N'))
    $savedEnvironment = @{}
    foreach ($name in @('LOCALAPPDATA', 'ProgramFiles', 'ProgramW6432')) {
        $savedEnvironment[$name] = [Environment]::GetEnvironmentVariable($name)
    }
    $registrations = @{}
    function Get-ItemProperty([string]$LiteralPath, [string]$ErrorAction) { return $registrations[$LiteralPath] }
    try {
        foreach ($case in @('user', 'machine', 'machine64', 'registry-user', 'registry-machine', 'registry-wow', 'quoted-registry', 'stale-registry', 'empty-registry', 'partial-registry', 'none', 'cli-only', 'partial', 'split-installation', 'directory-exe', 'relative-registry', 'drive-relative-registry', 'root-relative-registry', 'remote-registry')) {
            $caseRoot = Join-Path $fixture $case
            $env:LOCALAPPDATA = Join-Path $caseRoot 'User [QA]'
            $env:ProgramFiles = Join-Path $caseRoot 'Program Files'
            $env:ProgramW6432 = Join-Path $caseRoot 'Program Files 64'
            $registrations.Clear()
            $expected = Join-Path $env:LOCALAPPDATA 'Programs/DockerDesktop'
            if ($case -eq 'machine') { $expected = Join-Path $env:ProgramFiles 'Docker/Docker' }
            if ($case -eq 'machine64') { $expected = Join-Path $env:ProgramW6432 'Docker/Docker' }
            $userKey = 'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\Docker Desktop'
            $machineKey = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\Docker Desktop'
            $wowKey = 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\Docker Desktop'
            if ($case -like 'registry-*') {
                $expected = Join-Path $caseRoot 'Custom [Docker] Location'
                $key = switch ($case) { 'registry-user' { $userKey }; 'registry-machine' { $machineKey }; 'registry-wow' { $wowKey } }
                $registrations[$key] = [pscustomobject]@{ InstallLocation = $expected }
            }
            if ($case -eq 'quoted-registry') {
                # Some uninstall registrations quote the location or keep padding.
                $expected = Join-Path $caseRoot 'Quoted [Docker] Location'
                $registrations[$userKey] = [pscustomobject]@{ InstallLocation = ' "' + $expected + '" ' }
            }
            if ($case -eq 'stale-registry') { $registrations[$userKey] = [pscustomobject]@{ InstallLocation = (Join-Path $caseRoot 'removed') } }
            if ($case -eq 'empty-registry') { $registrations[$userKey] = [pscustomobject]@{ DisplayName = 'Docker Desktop' } }
            if ($case -eq 'partial-registry') {
                $incomplete = Join-Path $caseRoot 'incomplete'
                $null = [IO.Directory]::CreateDirectory($incomplete)
                [IO.File]::WriteAllText((Join-Path $incomplete 'Docker Desktop.exe'), 'fixture - never executed')
                $registrations[$userKey] = [pscustomobject]@{ InstallLocation = $incomplete }
            }
            if ($case -eq 'relative-registry') { $registrations[$userKey] = [pscustomobject]@{ InstallLocation = 'relative-docker' } }
            if ($case -eq 'drive-relative-registry') { $registrations[$userKey] = [pscustomobject]@{ InstallLocation = 'C:relative-docker' } }
            if ($case -eq 'root-relative-registry') { $registrations[$userKey] = [pscustomobject]@{ InstallLocation = '\relative-docker' } }
            if ($case -eq 'remote-registry') { $registrations[$userKey] = [pscustomobject]@{ InstallLocation = '\\uncontacted-server\Docker' } }
            $invalidRegistration = $case -in @('relative-registry', 'drive-relative-registry', 'root-relative-registry', 'remote-registry')
            $absent = $case -in @('none', 'cli-only', 'directory-exe') -or $invalidRegistration
            if ($case -ne 'none' -and -not $invalidRegistration) {
                $null = [IO.Directory]::CreateDirectory((Join-Path $expected 'resources/bin'))
                if ($case -eq 'directory-exe') {
                    $null = [IO.Directory]::CreateDirectory((Join-Path $expected 'Docker Desktop.exe'))
                } elseif ($case -ne 'cli-only') {
                    [IO.File]::WriteAllText((Join-Path $expected 'Docker Desktop.exe'), 'fixture - never executed')
                }
                if ($case -notin @('partial', 'split-installation')) { [IO.File]::WriteAllText((Join-Path $expected 'resources/bin/docker.exe'), 'fixture - never executed') }
                if ($case -eq 'split-installation') {
                    $otherCli = Join-Path $env:ProgramFiles 'Docker/Docker/resources/bin'
                    $null = [IO.Directory]::CreateDirectory($otherCli)
                    [IO.File]::WriteAllText((Join-Path $otherCli 'docker.exe'), 'fixture - never executed')
                }
            }
            $failure = ''
            $desktop = $null
            try { $desktop = Get-ODSPortalDockerDesktop } catch { $failure = $_.Exception.Message }
            if ($case -in @('partial', 'split-installation')) {
                Check ($failure -match 'incomplete.*Docker CLI') 'partial Desktop is reported without a misleading new-install offer'
            } elseif ($absent) {
                Check ($failure -eq '' -and -not $desktop.Installed) "$case is not a complete local Docker Desktop installation"
            } else {
                Check ($failure -eq '' -and $desktop.Installed) "$case Docker Desktop layout is discovered"
                Check ($desktop.Exe -ceq (Join-Path $expected 'Docker Desktop.exe') -and $desktop.Cli -ceq (Join-Path $expected 'resources/bin/docker.exe')) "$case GUI and CLI come from the same literal directory"
            }
        }
    } finally {
        foreach ($name in $savedEnvironment.Keys) { [Environment]::SetEnvironmentVariable($name, $savedEnvironment[$name]) }
        if (Test-Path -LiteralPath $fixture) {
            $resolvedFixture = (Resolve-Path -LiteralPath $fixture).ProviderPath
            if (-not [IO.Path]::GetFullPath($resolvedFixture).Equals([IO.Path]::GetFullPath($fixture), [StringComparison]::OrdinalIgnoreCase)) { throw 'Unexpected discovery fixture path' }
            Remove-Item -LiteralPath $resolvedFixture -Recurse -Force
        }
    }
}

& {
    $desktopPresent = $false
    $wingetCode = 0
    function Get-ODSPortalDockerDesktop { [pscustomobject]@{ Installed = $desktopPresent; Exe = 'fixture-desktop'; Cli = 'fixture-cli' } }
    function Get-Command {
        [pscustomobject]@{ Source = { $global:LASTEXITCODE = $wingetCode; Write-Output 'localized winget output' } }
    }
    foreach ($case in @(
        @{ code=0; present=$true; ok=$true; existing=$false },
        @{ code=-1978335189; present=$true; ok=$true; existing=$true },
        @{ code=-1978335189; present=$false; ok=$false; existing=$false },
        @{ code=0; present=$false; ok=$false; existing=$false },
        @{ code=-1978335135; present=$true; ok=$true; existing=$true },
        @{ code=-1978334963; present=$true; ok=$true; existing=$true },
        @{ code=-1978334962; present=$true; ok=$true; existing=$true },
        @{ code=-1978334962; present=$false; ok=$false; existing=$false },
        @{ code=-1978334967; present=$true; ok=$true; existing=$false },
        @{ code=-1978334967; present=$false; ok=$false; existing=$false },
        @{ code=-1978334966; present=$true; ok=$false; existing=$false },
        @{ code=1603; present=$true; ok=$false; existing=$false },
        @{ code=1603; present=$false; ok=$false; existing=$false })) {
        $desktopPresent = $case.present; $wingetCode = $case.code
        $failure = ''; $result = $null
        try { $result = Install-ODSPortalDockerDesktop } catch { $failure = $_.Exception.Message }
        Check (($failure -eq '') -eq $case.ok) "winget exit $wingetCode / Desktop $desktopPresent has the correct outcome"
        if ($case.ok) {
            Check ($result.AlreadyInstalled -eq $case.existing -and $result.Desktop.Installed) 'only a verified no-update result reuses the existing Desktop'
        } elseif ($wingetCode -in @(-1978335189, -1978335135, -1978334963, -1978334962)) {
            Check ($failure -match 'already installed' -and $failure -match 'locate') 'unresolved registered Desktop gets a discovery diagnostic'
        }
    }
    # The final nonzero native exit above is test data, not this suite's result.
    $global:LASTEXITCODE = 0
}

# A Docker that accepts and never answers (#8493): every probe stops at its
# time limit, so the waits reach their deadline. Real processes, no Docker.
$probeDir = Join-Path ([IO.Path]::GetTempPath()) ('ods-docker-probe-' + [guid]::NewGuid().ToString('N'))
$null = New-Item -ItemType Directory -Path $probeDir
$onWindows = [IO.Path]::DirectorySeparatorChar -eq '\'
function New-FakeDocker([string]$Name, [string]$WindowsBody, [string]$UnixBody) {
    if ($onWindows) {
        $path = Join-Path $probeDir "$Name.cmd"
        [IO.File]::WriteAllText($path, "@echo off`r`n$WindowsBody`r`n")
    } else {
        $path = Join-Path $probeDir $Name
        [IO.File]::WriteAllText($path, "#!/bin/sh`n$UnixBody`n")
        & chmod +x $path
    }
    return $path
}
$hung = New-FakeDocker 'hung' 'ping -n 120 127.0.0.1 >nul' 'sleep 120'
$stopped = New-FakeDocker 'stopped' "echo error during connect 1>&2`r`nexit /b 1" "echo 'error during connect' >&2`nexit 1"
$ready = New-FakeDocker 'ready' 'echo 29.1.0' 'echo 29.1.0'
$env:ODS_DOCKER_PROBE_TIMEOUT_SECONDS = '2'
Check ((Get-ODSPortalDockerProbeSeconds) -eq 2) 'ODS_DOCKER_PROBE_TIMEOUT_SECONDS sets the probe time limit'
$timer = [Diagnostics.Stopwatch]::StartNew()
$result = Invoke-ODSPortalDockerCli $hung @('version', '--format', '{{.Server.Version}}')
Check ($result.Code -eq 124 -and $result.Output -match 'did not answer within 2 seconds' -and $timer.Elapsed.TotalSeconds -lt 30) 'a Docker CLI that never answers is stopped at the time limit'
Check (-not (Test-ODSPortalDockerEngine ([pscustomobject]@{ Cli = $hung }))) 'an engine that never answers is not ready'
$result = Invoke-ODSPortalDockerCli $stopped @('version')
Check ($result.Code -eq 1 -and $result.Output -match 'error during connect') 'a stopped engine keeps its exit code and error'
$result = Invoke-ODSPortalDockerCli $ready @('version')
Check ($result.Code -eq 0 -and $result.Output -eq '29.1.0' -and (Test-ODSPortalDockerEngine ([pscustomobject]@{ Cli = $ready }))) 'a running engine is ready'
function Start-Sleep([int]$Seconds) { }
$script:ODSPortalDockerWaitSeconds = 1
$timer.Restart(); $failure = ''
try { Wait-ODSPortalDockerEngine ([pscustomobject]@{ Cli = $hung }) } catch { $failure = $_.Exception.Message }
Check ($failure -match 'still not ready' -and $timer.Elapsed.TotalSeconds -lt 30) 'the engine wait reaches its deadline when Docker never answers'
& {
    # wsl.exe that never returns from docker inside the distro.
    function Get-Command { return [pscustomobject]@{ Source = $hung } }
    $timer.Restart()
    $probe = Invoke-ODSPortalWslProbe -Arguments @('--distribution', 'Ubuntu-24.04', '--exec', 'docker', 'info')
    Check ($probe.Code -eq 124 -and $probe.Error -match 'did not answer' -and $timer.Elapsed.TotalSeconds -lt 30) 'a docker probe inside the distro is stopped at the time limit'
    $timer.Restart()
    Check (-not (Wait-ODSPortalDistroDocker 'Ubuntu-24.04' 1) -and $timer.Elapsed.TotalSeconds -lt 30) 'the distro wait reaches its deadline when Docker never answers'
}
Remove-Item Function:\Start-Sleep
$script:ODSPortalDockerWaitSeconds = 600
Remove-Item Env:ODS_DOCKER_PROBE_TIMEOUT_SECONDS
Remove-Item -LiteralPath $probeDir -Recurse -Force

Write-Host "Passed $script:checks Windows Portal prerequisite contracts."
