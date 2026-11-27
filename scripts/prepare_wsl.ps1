#Requires -RunAsAdministrator
param(
    [string]$EvidenceDirectory = (Join-Path (Split-Path $PSScriptRoot -Parent) 'docs/evidencias/2026-10-25/wsl')
)

# Executar somente apos autorizacao para preparar o WSL. Nao reinicia o Windows.
$ErrorActionPreference = 'Stop'
New-Item -ItemType Directory -Path $EvidenceDirectory -Force | Out-Null
$statusFile = Join-Path $EvidenceDirectory 'preparacao-status.json'
$state = [ordered]@{
    startedAt = (Get-Date -Format o)
    status = 'installing'
    distribution = 'Debian'
    command = 'wsl.exe --install --distribution Debian --no-launch --web-download'
    automaticRestart = $false
}
$state | ConvertTo-Json | Set-Content -LiteralPath $statusFile -Encoding utf8
try {
    $features = foreach ($featureName in @('VirtualMachinePlatform','Microsoft-Windows-Subsystem-Linux')) {
        Get-WindowsOptionalFeature -Online -FeatureName $featureName |
            Select-Object FeatureName,State,RestartRequired
    }
    $features | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $EvidenceDirectory 'recursos-antes.json') -Encoding utf8
    $process = Start-Process -FilePath "$env:SystemRoot\System32\wsl.exe" `
        -ArgumentList @('--install','--distribution','Debian','--no-launch','--web-download') `
        -RedirectStandardOutput (Join-Path $EvidenceDirectory 'instalacao-stdout.txt') `
        -RedirectStandardError (Join-Path $EvidenceDirectory 'instalacao-stderr.txt') `
        -WindowStyle Hidden -Wait -PassThru
    $state.exitCode = $process.ExitCode
    $state.status = if ($process.ExitCode -in @(0,3010)) { 'installer_finished_requires_verification' } else { 'installer_failed' }
    $features = foreach ($featureName in @('VirtualMachinePlatform','Microsoft-Windows-Subsystem-Linux')) {
        Get-WindowsOptionalFeature -Online -FeatureName $featureName |
            Select-Object FeatureName,State,RestartRequired
    }
    $features | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $EvidenceDirectory 'recursos-depois.json') -Encoding utf8
} catch {
    $state.status = 'error'
    $state.error = $_.Exception.Message
} finally {
    $state.finishedAt = Get-Date -Format o
    $state | ConvertTo-Json | Set-Content -LiteralPath $statusFile -Encoding utf8
}

# Nao usar Restart-Computer. Conferir logs e testar o celular antes de reiniciar.
