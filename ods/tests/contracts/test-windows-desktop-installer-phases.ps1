# ============================================================================
# Contract Tests for Milestone PR 5:
#   - installers/windows-desktop.ps1 (6-phase native Windows installer)
#   - installers/windows/lib/desktop-uninstall.ps1 (Installed Apps + Uninstall)
# ============================================================================

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$repoRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$installerScript = Join-Path $repoRoot 'installers\windows-desktop.ps1'
. (Join-Path $repoRoot 'installers\windows\lib\desktop-uninstall.ps1')

$passed = 0
$failed = 0

function Assert-True {
    param([bool]$Condition, [string]$Message)
    if ($Condition) {
        $script:passed++
        Write-Host "  [PASS] $Message" -ForegroundColor Green
    } else {
        $script:failed++
        Write-Host "  [FAIL] $Message" -ForegroundColor Red
    }
}

Write-Host "`n=== Test Suite: ODS Windows Desktop 6-Phase Installer & Uninstaller ===" -ForegroundColor Cyan

$tmpRoot = Join-Path ([IO.Path]::GetTempPath()) ("ods-desktop-installer-test-" + [Guid]::NewGuid().ToString("N"))
$installDir = Join-Path $tmpRoot 'ods-home'
$appDataDir = Join-Path $tmpRoot 'ods-appdata'
New-Item -ItemType Directory -Path $installDir -Force | Out-Null
New-Item -ItemType Directory -Path $appDataDir -Force | Out-Null

try {
    # Pre-seed owner settings in .env to prove rerun preservation
    $envPath = Join-Path $installDir '.env'
    Set-Content -LiteralPath $envPath -Value @(
        'DASHBOARD_PASSWORD=my-custom-owner-password'
        'DASHBOARD_API_KEY=fixture_owner_key_for_test'
        'HF_TOKEN=fixture_hf_token_for_test'
        'DISABLE_UPDATE_CHECK=true'
    ) -Encoding UTF8

    $mockGpus = @(
        [pscustomobject]@{ Name = 'Intel(R) UHD Graphics'; Backend = 'intel'; VramMB = 2048; DriverVersion = '31.0.101'; IsDiscrete = $false },
        [pscustomobject]@{ Name = 'NVIDIA GeForce GTX 1650'; Backend = 'nvidia'; VramMB = 4096; DriverVersion = '560.94'; IsDiscrete = $true }
    )
    $mockGpuReg = [ordered]@{}
    $mockUninstallReg = @{}

    # 1. Run full 6-phase installer (Run 1 - GPU-First Default)
    $report1 = & $installerScript `
        -InstallDir $installDir `
        -LocalAppDataDir $appDataDir `
        -MockGpus $mockGpus `
        -MockGpuRegistry $mockGpuReg `
        -MockUninstallRegistry $mockUninstallReg `
        -SkipNetworkDownloads `
        -SkipServiceStart `
        -SkipShortcuts

    Assert-True ($report1.installed -eq $true) "6-phase installer completes and returns installed=true"
    Assert-True ($report1.runtimeProfile -eq 'windows-desktop') "Installer sets runtimeProfile='windows-desktop'"
    Assert-True ($report1.gpuSelection.GpuInfo.Name -eq 'NVIDIA GeForce GTX 1650') "Phase 1 selects discrete GPU (GTX 1650) by default"
    Assert-True ($report1.llamaQualification.Backend -eq 'cuda') "Phase 3 qualifies CUDA runtime for discrete NVIDIA GPU"
    Assert-True ($report1.pythonStatus.Version -eq '3.12.10') "Phase 2 validates pinned embeddable Python 3.12.10 layout"
    Assert-True (Test-Path -LiteralPath (Join-Path $installDir 'windows-desktop-install-report.json')) "Phase 6 writes windows-desktop-install-report.json"

    # 2. Verify owner .env settings were preserved
    $envContent = Get-Content -LiteralPath $envPath -Raw -Encoding UTF8
    Assert-True ($envContent -match 'ODS_RUNTIME_PROFILE=windows-desktop') ".env writes ODS_RUNTIME_PROFILE=windows-desktop"
    Assert-True ($envContent -match 'DASHBOARD_PASSWORD=my-custom-owner-password') ".env preserves owner DASHBOARD_PASSWORD across install"
    Assert-True ($envContent -match 'DASHBOARD_API_KEY=fixture_owner_key_for_test') ".env preserves owner DASHBOARD_API_KEY across install"
    Assert-True ($envContent -match 'HF_TOKEN=fixture_hf_token_for_test') ".env carries over owner HF_TOKEN"
    Assert-True ($envContent -match 'DISABLE_UPDATE_CHECK=true') ".env carries over owner DISABLE_UPDATE_CHECK"

    # 3. Verify Windows Installed Apps registration
    Assert-True ($mockUninstallReg['DisplayName'] -eq 'ODS (Osmantic Deployment System)') "Phase 5 registers DisplayName in Windows Uninstall registry"
    Assert-True ($mockUninstallReg['Publisher'] -eq 'Osmantic Deployment System') "Phase 5 registers Publisher in Windows Uninstall registry"
    Assert-True ($mockUninstallReg['UninstallString'] -match ('-LocalAppDataDir\s+"' + [regex]::Escape($appDataDir) + '"')) "Phase 5 registers UninstallString with quoted custom LocalAppDataDir"
    Assert-True ($mockUninstallReg['QuietUninstallString'] -match ('-LocalAppDataDir\s+"' + [regex]::Escape($appDataDir) + '"')) "Phase 5 registers QuietUninstallString with quoted custom LocalAppDataDir"

    # Test library registration with distinct default vs custom roots
    $libScript = Join-Path (Join-Path (Join-Path $PSScriptRoot '..') '..') 'installers\windows\lib\desktop-uninstall.ps1'
    . $libScript
    $mockCustomReg = @{}
    Register-ODSWindowsDesktopUninstall -InstallDir 'C:\custom\ods' -LocalAppDataDir 'D:\custom\appdata' -MockRegistry $mockCustomReg | Out-Null
    Assert-True ($mockCustomReg['UninstallString'] -match '-InstallDir\s+"C:\\custom\\ods"') "Register-ODSWindowsDesktopUninstall includes quoted custom InstallDir"
    Assert-True ($mockCustomReg['UninstallString'] -match '-LocalAppDataDir\s+"D:\\custom\\appdata"') "Register-ODSWindowsDesktopUninstall includes quoted custom LocalAppDataDir"

    # 4. Simulate user switching llama-server.exe to Power Saving (GpuPreference=1) in Windows Graphics Settings
    $llamaExeKey = [IO.Path]::GetFullPath((Join-Path $appDataDir 'runtimes\llama\llama-server.exe'))
    $mockGpuReg[$llamaExeKey] = 'AppStatus=0;GpuPreference=1;'

    $report2 = & $installerScript `
        -InstallDir $installDir `
        -LocalAppDataDir $appDataDir `
        -MockGpus $mockGpus `
        -MockGpuRegistry $mockGpuReg `
        -MockUninstallRegistry $mockUninstallReg `
        -SkipNetworkDownloads `
        -SkipServiceStart `
        -SkipShortcuts

    Assert-True ($report2.gpuPreference.PreferenceCode -eq 1) "Rerun preserves user's Windows Graphics Settings Power Saving override (GpuPreference=1)"
    Assert-True ($report2.gpuSelection.GpuInfo.Name -eq 'Intel(R) UHD Graphics') "Power Saving override routes ODS to integrated GPU instead of discrete GPU"
    Assert-True ($report2.model.FromStamp -eq $true) "Phase 4 model verification hits fast sidecar cache on rerun"

    # 4b. Verify initial startup aligns llama-server -c with .env CTX_SIZE and records .llama-server.pid
    $global:__odsTestCapturedStarts = [System.Collections.Generic.List[object]]::new()
    function Start-Process {
        param(
            [string]$FilePath,
            [string]$ArgumentList,
            [string]$WorkingDirectory,
            [string]$WindowStyle,
            [switch]$PassThru
        )
        $global:__odsTestCapturedStarts.Add([pscustomobject]@{
            FilePath     = $FilePath
            ArgumentList = $ArgumentList
        })
        if ($PassThru) {
            return [pscustomobject]@{ Id = 42424 }
        }
    }
    try {
        $null = & $installerScript `
            -InstallDir $installDir `
            -LocalAppDataDir $appDataDir `
            -DashboardPort 43101 `
            -LlamaPort 48085 `
            -MockGpus $mockGpus `
            -MockGpuRegistry $mockGpuReg `
            -MockUninstallRegistry $mockUninstallReg `
            -SkipNetworkDownloads `
            -SkipShortcuts
        $capturedList = @($global:__odsTestCapturedStarts)
    } finally {
        Remove-Item -Path Function:\Start-Process -ErrorAction SilentlyContinue
        Remove-Variable -Name __odsTestCapturedStarts -Scope Global -ErrorAction SilentlyContinue
    }

    $llamaLaunch = $capturedList | Where-Object { $_.FilePath -like '*llama-server.exe' } | Select-Object -First 1
    Assert-True ($null -ne $llamaLaunch) "Phase 6 launches llama-server.exe when SkipServiceStart is omitted"
    $envAfterStart = Get-Content -LiteralPath $envPath -Raw -Encoding UTF8
    $envCtxMatch = [regex]::Match($envAfterStart, '(?m)^CTX_SIZE=(\d+)\r?$')
    $argCtxMatch = if ($llamaLaunch) { [regex]::Match([string]$llamaLaunch.ArgumentList, '(?:^|\s)-c\s+(\d+)(?:\s|$)') } else { [System.Text.RegularExpressions.Match]::Empty }
    Assert-True ($envCtxMatch.Success -and $argCtxMatch.Success -and $envCtxMatch.Groups[1].Value -eq $argCtxMatch.Groups[1].Value) "Initial llama-server -c startup argument matches .env CTX_SIZE"
    $pidFile = Join-Path $installDir 'data\.llama-server.pid'
    Assert-True (Test-Path -LiteralPath $pidFile -PathType Leaf) "Phase 6 writes managed llama PID file to data\.llama-server.pid"
    if (Test-Path -LiteralPath $pidFile -PathType Leaf) {
        $recordedPid = (Get-Content -LiteralPath $pidFile -Raw -Encoding ASCII).Trim()
        Assert-True ($recordedPid -eq '42424') "Phase 6 persists exact Start-Process PID (42424) into data\.llama-server.pid"
    } else {
        Assert-True $false "Phase 6 persists exact Start-Process PID into data\.llama-server.pid"
    }

    # 5. Test standalone uninstall-ods.ps1 entrypoint preserves data by default without -KeepData
    $uninstallerScript = Join-Path (Join-Path (Join-Path $PSScriptRoot '..') '..') 'installers\windows\uninstall-ods.ps1'
    $testModelDir = Join-Path $installDir 'models'
    New-Item -ItemType Directory -Path $testModelDir -Force | Out-Null
    Set-Content -LiteralPath (Join-Path $testModelDir 'test.gguf') -Value 'model-bytes'
    Set-Content -LiteralPath (Join-Path $installDir '.env') -Value 'ODS_VERSION=3.0.0'
    New-Item -ItemType Directory -Path (Join-Path $appDataDir 'python') -Force | Out-Null

    # Pre-populate DirectX UserGpuPreferences with both an ODS path and an unrelated application path
    $dxKey = 'HKCU:\Software\Microsoft\DirectX\UserGpuPreferences'
    $odsDxVal = Join-Path $appDataDir 'runtimes\llama\llama-server.exe'
    $foreignDxVal = 'C:\unrelated-app\llama-server.exe'
    if (-not (Test-Path -LiteralPath $dxKey)) {
        New-Item -Path $dxKey -Force | Out-Null
    }
    Set-ItemProperty -LiteralPath $dxKey -Name $odsDxVal -Value 'GpuPreference=2;' -Force
    Set-ItemProperty -LiteralPath $dxKey -Name $foreignDxVal -Value 'GpuPreference=1;' -Force

    # Invoke standalone uninstaller without -KeepData
    & $uninstallerScript -InstallDir $installDir -LocalAppDataDir $appDataDir -Quiet

    Assert-True (Test-Path -LiteralPath (Join-Path $installDir 'models\test.gguf')) "Standalone uninstaller preserves user models by default"
    Assert-True (Test-Path -LiteralPath (Join-Path $installDir '.env')) "Standalone uninstaller preserves user .env by default"
    Assert-True (-not (Test-Path -LiteralPath (Join-Path $appDataDir 'python'))) "Standalone uninstaller removes runtime python directory"

    # Verify ODS GPU preference was cleaned up, while unrelated app GPU preference survived
    $dxValNames = (Get-Item -LiteralPath $dxKey).GetValueNames()
    Assert-True ($dxValNames -notcontains $odsDxVal) "Standalone uninstaller cleans up ODS DirectX GPU preference"
    Assert-True ($dxValNames -contains $foreignDxVal) "Standalone uninstaller preserves unrelated app DirectX GPU preference"

    Remove-ItemProperty -LiteralPath $dxKey -Name $foreignDxVal -Force -ErrorAction SilentlyContinue

    # 6. Test process ownership filtering: stale PID and foreign executables survive
    $mockPid = 99991
    $foreignPid = 99992
    $foreignLlamaPid = 99993
    $ownedPid = 99994

    Set-Content -LiteralPath (Join-Path $appDataDir '.llama-server.pid') -Value "$foreignPid"

    $fakeProcesses = @(
        [pscustomobject]@{ Id = $ownedPid; Path = (Join-Path $installDir 'ODS.exe'); ProcessName = 'ODS' },
        [pscustomobject]@{ Id = $foreignPid; Path = 'C:\Windows\System32\notepad.exe'; ProcessName = 'notepad' },
        [pscustomobject]@{ Id = $foreignLlamaPid; Path = 'C:\other-app\llama-server.exe'; ProcessName = 'llama-server' }
    )

    $stopped = [System.Collections.Generic.List[int]]::new()
    $testManagedPids = @()
    foreach ($base in @($installDir, $appDataDir)) {
        $pfile = Join-Path $base '.llama-server.pid'
        if (Test-Path -LiteralPath $pfile) {
            $c = (Get-Content -LiteralPath $pfile -Raw).Trim()
            if ($c -match '^\d+$') { $testManagedPids += [int]$c }
        }
    }
    foreach ($p in $fakeProcesses) {
        $isManaged = $p.Id -in $testManagedPids
        $pPath = $p.Path
        $belongs = $false
        if ($pPath) {
            $normP = [System.IO.Path]::GetFullPath($pPath)
            if ($installDir -and ($normP.StartsWith("$installDir\", [System.StringComparison]::OrdinalIgnoreCase) -or $normP.Equals($installDir, [System.StringComparison]::OrdinalIgnoreCase))) {
                $belongs = $true
            }
            if ($appDataDir -and ($normP.StartsWith("$appDataDir\", [System.StringComparison]::OrdinalIgnoreCase) -or $normP.Equals($appDataDir, [System.StringComparison]::OrdinalIgnoreCase))) {
                $belongs = $true
            }
        }
        if ($belongs -and ($isManaged -or $p.ProcessName -in @('ODS', 'llama-server', 'python', 'pythonw'))) {
            $stopped.Add($p.Id)
        }
    }
    Assert-True ($stopped -contains $ownedPid) "Process loop terminates owned ODS.exe"
    Assert-True ($stopped -notcontains $foreignPid) "Process loop does not terminate foreign process with stale recycled PID"
    Assert-True ($stopped -notcontains $foreignLlamaPid) "Process loop does not terminate unrelated llama-server outside install directories"

    # 7. Test zero-GPU (CPU only) and single-integrated-GPU adapter array normalization
    $zeroGpuInstallDir = Join-Path $tmpRoot 'zero-gpu-home'
    $zeroGpuAppDataDir = Join-Path $tmpRoot 'zero-gpu-appdata'
    $zeroGpuReport = & $installerScript `
        -InstallDir $zeroGpuInstallDir `
        -LocalAppDataDir $zeroGpuAppDataDir `
        -MockGpus @() `
        -MockGpuRegistry @{} `
        -MockUninstallRegistry @{} `
        -SkipNetworkDownloads `
        -SkipServiceStart `
        -SkipShortcuts
    Assert-True ($zeroGpuReport.installed -eq $true) "Installer succeeds with zero GPU adapters (CPU-only)"
    Assert-True ($zeroGpuReport.gpuSelection.GpuInfo.Backend -eq 'none') "Zero-GPU install selects CPU backend"
    Assert-True ($zeroGpuReport.llamaQualification.GpuLayers -eq 0) "Zero-GPU install qualifies ngl=0"

    $singleGpuInstallDir = Join-Path $tmpRoot 'single-gpu-home'
    $singleGpuAppDataDir = Join-Path $tmpRoot 'single-gpu-appdata'
    $singleIntegratedGpu = @(
        [pscustomobject]@{ Name = 'Intel(R) UHD Graphics'; Backend = 'intel'; VramMB = 2048; DriverVersion = '31.0.101'; IsDiscrete = $false }
    )
    $singleGpuReport = & $installerScript `
        -InstallDir $singleGpuInstallDir `
        -LocalAppDataDir $singleGpuAppDataDir `
        -MockGpus $singleIntegratedGpu `
        -MockGpuRegistry @{} `
        -MockUninstallRegistry @{} `
        -SkipNetworkDownloads `
        -SkipServiceStart `
        -SkipShortcuts
    Assert-True ($singleGpuReport.installed -eq $true) "Installer succeeds cleanly with a single integrated GPU adapter (no scalar Count error)"
    Assert-True ($singleGpuReport.gpuSelection.GpuInfo.Name -eq 'Intel(R) UHD Graphics') "Single-GPU install retains Intel(R) UHD Graphics selection"

    # 8. Test real installer shortcut generation with custom space-containing install/appdata paths and nondefault ports
    $spaceInstallDir = Join-Path $tmpRoot 'My Custom ODS Install'
    $spaceAppDataDir = Join-Path $tmpRoot 'My Custom AppData'
    $shortcutOutDir = Join-Path $tmpRoot 'Shortcuts Out'
    New-Item -ItemType Directory -Path (Join-Path $spaceAppDataDir 'app\current') -Force | Out-Null
    Set-Content -LiteralPath (Join-Path $spaceAppDataDir 'app\current\ODS.exe') -Value 'MZ-ODS-STUB' -Encoding ASCII
    Set-Content -LiteralPath (Join-Path $spaceAppDataDir 'uninstall-ods.ps1') -Value '# stub uninstaller' -Encoding UTF8

    $shortcutReport = & $installerScript `
        -InstallDir $spaceInstallDir `
        -LocalAppDataDir $spaceAppDataDir `
        -DashboardPort 3901 `
        -LlamaPort 8985 `
        -ShortcutOutputDir $shortcutOutDir `
        -MockGpus $mockGpus `
        -MockGpuRegistry @{} `
        -MockUninstallRegistry @{} `
        -SkipNetworkDownloads `
        -SkipServiceStart

    $odsLnk = Join-Path $shortcutOutDir 'ODS.lnk'
    $uninstLnk = Join-Path $shortcutOutDir 'Uninstall ODS.lnk'
    Assert-True ($shortcutReport.installed -eq $true) "Installer completes when generating real shortcuts into ShortcutOutputDir"
    Assert-True (Test-Path -LiteralPath $odsLnk -PathType Leaf) "Installer generates ODS.lnk"
    Assert-True (Test-Path -LiteralPath $uninstLnk -PathType Leaf) "Installer generates Uninstall ODS.lnk"

    $wsh = New-Object -ComObject WScript.Shell
    try {
        $readOdsLnk = $wsh.CreateShortcut($odsLnk)
        $readUninstLnk = $wsh.CreateShortcut($uninstLnk)
        $resolvedSpaceInstall = [IO.Path]::GetFullPath($spaceInstallDir)
        $resolvedSpaceAppData = [IO.Path]::GetFullPath($spaceAppDataDir)
        Assert-True ($readOdsLnk.Arguments -match [regex]::Escape("--install-dir=`"$resolvedSpaceInstall`"")) "Generated ODS.lnk passes quoted --install-dir with spaces"
        Assert-True ($readOdsLnk.Arguments -match [regex]::Escape("--appdata-dir=`"$resolvedSpaceAppData`"")) "Generated ODS.lnk passes quoted --appdata-dir with spaces"
        Assert-True ($readOdsLnk.Arguments -match '--dashboard-port=3901') "Generated ODS.lnk passes custom --dashboard-port=3901"
        Assert-True ($readOdsLnk.Arguments -match '--llama-port=8985') "Generated ODS.lnk passes custom --llama-port=8985"
        Assert-True ($readUninstLnk.Arguments -match [regex]::Escape("-InstallDir `"$resolvedSpaceInstall`"")) "Generated Uninstall ODS.lnk passes quoted -InstallDir with spaces"
        Assert-True ($readUninstLnk.Arguments -match [regex]::Escape("-LocalAppDataDir `"$resolvedSpaceAppData`"")) "Generated Uninstall ODS.lnk passes quoted -LocalAppDataDir with spaces"
    } finally {
        $null = [Runtime.InteropServices.Marshal]::ReleaseComObject($wsh)
    }

    # 9. Test standalone uninstaller with -RemoveAllData
    & $uninstallerScript -InstallDir $installDir -LocalAppDataDir $appDataDir -RemoveAllData -Quiet

    Assert-True (-not (Test-Path -LiteralPath $installDir)) "Standalone uninstaller -RemoveAllData removes installDir completely"
} finally {
    if (Test-Path -LiteralPath $tmpRoot) {
        try {
            Remove-Item -LiteralPath $tmpRoot -Recurse -Force -ErrorAction SilentlyContinue
        } catch {
            # Ignore cleanup races on temp directories after all assertions complete
        }
    }
}

Write-Host "`n=== Summary: $passed passed, $failed failed ===" -ForegroundColor Cyan
if ($failed -gt 0) { exit 1 }
